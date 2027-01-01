"""CDDA evaluation binding: readers over pasted text crops, ladder over synthetic histories."""
from datetime import date, timedelta
from pathlib import Path
import tempfile
import time
import unittest

import numpy as np
import pytest
from PIL import Image

from harness.evaluation.cdda import CddaBinding
from harness.evaluation.cdda import readers as rd
from harness.evaluation.cdda.atlas import Atlas
from harness.evaluation.cdda.clock import parse_clock_label
from harness.evaluation.core.binding import FrameReading, Vital

FIXTURES = Path(__file__).parent / 'fixtures' / 'evaluation' / 'cdda'
# Fixtures are crops of text regions; each is pasted back at its original pixel position.
POSITIONS = {'death_dialog': (324, 64), 'main_menu': (0, 368)}
BINDING = CddaBinding()
DAY = 86400


@pytest.mark.parametrize('label, expected', [
    (' 8:18:37am ', (None, 8 * 3600 + 18 * 60 + 37)),
    ('23:59', (None, DAY - 60)),
    ('12:00 AM', (None, 0)),
    ('12:00 PM', (None, 12 * 3600)),
    ('1:05 PM', (None, 13 * 3600 + 5 * 60)),
    ('Spring, day 61 8:31:36 AM', (('day', 'spring'), 61 * DAY + 8 * 3600 + 31 * 60 + 36)),
    ('2026-01-01T08:00:05+02:00', (('iso', timedelta(hours=2)), date(2026, 1, 1).toordinal() * DAY + 8 * 3600 + 5)),
    ('2026-02-30T08:00', None),
    ('day 1 08:00AM', None),
    ('08:60', None),
    ('08:00:60', None),
    ('24:00', None),
    ('0:30 AM', None),
    ('13:00 PM', None),
    ('Dawn', None),
])
def test_parse_clock_label(label, expected):
    assert parse_clock_label(label) == expected


def synth(*names, edit=None) -> Path:
    """A 960x640 frame holding the named crops, optionally edited as an RGB array."""
    canvas = Image.new('RGB', (960, 640))
    for name in names:
        canvas.paste(Image.open(FIXTURES / f'{name}.png'), POSITIONS.get(name, (616, 0)))
    if edit is not None:
        array = np.array(canvas)
        edit(array)
        canvas = Image.fromarray(array)
    handle = tempfile.NamedTemporaryFile(suffix='.png', delete=False)
    handle.close()
    canvas.save(handle.name)
    return Path(handle.name)


def read(*names, edit=None) -> FrameReading:
    path = synth(*names, edit=edit)
    try:
        return BINDING.read_frame(path)
    finally:
        path.unlink()


GLYPHS = {char: np.unpackbits(np.frombuffer(key, dtype=np.uint8).reshape(16, 1), axis=1).astype(bool)
          for key, char in Atlas.load().glyphs.items()}


def put_text(array, row: int, col: int, text: str, colour=(150, 150, 150), x0: int = 0) -> None:
    """Draw text on the 8x16 cell grid using the atlas glyph masks."""
    for n, char in enumerate(text):
        if char != ' ':
            cell = array[row * 16:row * 16 + 16, x0 + (col + n) * 8:x0 + (col + n + 1) * 8]
            cell[GLYPHS[char]] = colour


def vital(frame: FrameReading, name: str, scope: str = 'whole') -> Vital | None:
    return next((v for v in frame.vitals if v.name == name and v.scope == scope), None)


def reading(frame: FrameReading, name: str):
    return next(r for r in frame.readings if r.reader == name)


def at(season: int, day: int, hour: int = 8, minute: int = 0, second: int = 0) -> int:
    return ((season * rd.SEASON_DAYS + day - 1) * DAY) + hour * 3600 + minute * 60 + second


def frame(mode='in_play', t=None, **needs) -> FrameReading:
    return FrameReading(mode, t, None, tuple(Vital(n, 'whole', v, False) for n, v in needs.items()), None, None, mode == 'dead', ())


class AtlasTests(unittest.TestCase):
    def test_covers_printable_ascii_and_frame_learned_glyphs(self):
        atlas = Atlas.load()
        self.assertEqual(set(atlas.characters()), {chr(c) for c in range(33, 127)})

    def test_blank_is_not_a_glyph(self):
        self.assertNotIn(bytes(16), Atlas.load().glyphs)


class ClockTests(unittest.TestCase):
    def test_reads_date_and_time(self):
        frame_ = read('sidebar_calm')
        self.assertEqual(frame_.game_time, at(0, 61, 8, 5, 16))
        self.assertEqual(reading(frame_, 'game_time').confidence, 0.99)

    def test_two_digit_hour_has_no_space_before_meridiem(self):
        self.assertEqual(read('sidebar_two_digit_hour').game_time, at(0, 61, 10, 5, 14))

    def test_winter_start(self):
        self.assertEqual(read('sidebar_winter_day1').game_time, at(3, 1, 8))

    def test_parse_rolls_over_days_and_seasons(self):
        p = rd.parse_clock
        self.assertEqual(p('Spring, day 61', '11:59:59 PM') + 1, p('Spring, day 62', '12:00:00 AM'))
        self.assertEqual(p('Spring, day 91', '11:59:59PM') + 1, p('Summer, day 1', '12:00:00AM'))
        self.assertEqual(p('Autumn, day 91', '11:59:59 PM') + 1, p('Winter, day 1', '12:00:00 AM'))
        self.assertEqual(p('Spring, day 1', '12:00:00 PM'), 12 * 3600)
        self.assertEqual(p('Spring, day 1', '12:30:00 AM'), 1800)

    def test_year_turn_is_not_hidden_inside_one_frame(self):
        winter_end, spring_start = rd.parse_clock('Winter, day 91', '11:59:59 PM'), rd.parse_clock('Spring, day 1', '12:00:00 AM')
        self.assertEqual(winter_end + 1 - rd.YEAR_SECONDS, spring_start)

    def test_year_field_is_honoured(self):
        self.assertEqual(rd.parse_clock('Year 2, Spring, day 1', '12:00:00 AM'), rd.YEAR_SECONDS)

    def test_parsing_does_not_depend_on_plausibility(self):
        # A frame is parsed alone: the same text gives the same seconds wherever it falls in a run.
        self.assertEqual(rd.parse_clock('Summer, day 3', '1:02:03 AM'), at(1, 3, 1, 2, 3))

    def test_malformed_text_is_rejected(self):
        for date, clock in (('Spring, day 0', '8:00:00 AM'), ('Spring, day 61', '13:00:00 AM'), ('Fall, day 1', '8:00:00 AM'),
                            ('Spring, day 61', '8:61:00 AM'), ('Spring, day 6', '8:00:00'), ('', '')):
            self.assertIsNone(rd.parse_clock(date, clock), (date, clock))

    def test_unknown_glyph_in_a_required_field_abstains(self):
        def smudge(array):
            array[16 * 16 + 4:16 * 16 + 12, 616 + 11 * 8 + 1:616 + 11 * 8 + 7] = (150, 150, 150)  # a block where a digit sits
        frame_ = read('sidebar_calm', edit=smudge)
        self.assertIsNone(frame_.game_time)
        self.assertEqual(reading(frame_, 'game_time').abstain, 'unknown_glyph')
        self.assertIsNone(reading(frame_, 'game_time').value)
        self.assertEqual(frame_.mode, 'in_play')  # other readers are unaffected

    def test_value_is_read_without_its_label_at_lower_confidence(self):
        def hide_labels(array):
            array[16 * 16:18 * 16, 616:616 + 5 * 8] = 0
        frame_ = read('sidebar_calm', edit=hide_labels)
        self.assertEqual(frame_.game_time, at(0, 61, 8, 5, 16))
        self.assertEqual(reading(frame_, 'game_time').confidence, 0.85)
        self.assertEqual(frame_.mode, 'prompt')


class ModeTests(unittest.TestCase):
    def test_in_play_prompt_menu_death_loading_unknown(self):
        self.assertEqual(read('sidebar_calm').mode, 'in_play')
        self.assertEqual(read('main_menu').mode, 'menu')
        dead = read('sidebar_calm', 'death_dialog')
        self.assertEqual((dead.mode, dead.death, dead.identity), ('dead', True, 'Russell Dobbs'))
        self.assertEqual(read().mode, 'unknown')

    def test_popup_border_over_the_map_is_a_prompt(self):
        def border(array):
            array[300, 100:400] = (150, 150, 150)
            array[360, 100:400] = (150, 150, 150)
        self.assertEqual(read('sidebar_calm', edit=border).mode, 'prompt')

    def test_native_debug_report_is_a_prompt_without_sidebar_or_border(self):
        def debug_report(array):
            red = (255, 150, 150)
            put_text(array, 2, 1, 'An error has occurred!  Written below is the error report:', red)
            put_text(array, 3, 1, '-' * 59, red)
            put_text(array, 4, 1, 'DEBUG : cannot fill this container', red)
            put_text(array, 6, 1, 'REPORTING FUNCTION : int item::fill_with', red)
            put_text(array, 11, 1, '-' * 59, red)
            put_text(array, 13, 1, 'Press space bar to continue the game.', red)

        frame_ = read(edit=debug_report)
        self.assertEqual(frame_.mode, 'prompt')
        result = reading(frame_, 'mode')
        self.assertEqual(result.value, 'prompt')
        self.assertIsNone(result.abstain)

        def missing_debug_marker(array):
            debug_report(array)
            array[4 * 16:5 * 16] = 0

        self.assertEqual(read(edit=missing_debug_marker).mode, 'unknown')

    def box(self, array, x0, y0, x1, y1, colour=(150, 150, 150)):
        array[y0:y1, x0:x1] = 0
        array[y0, x0:x1] = array[y1 - 1, x0:x1] = colour
        array[y0:y1, x0] = array[y0:y1, x1 - 1] = colour

    def test_dialog_over_the_main_menu_is_still_a_menu(self):
        def really_quit(array):
            self.box(array, 280, 200, 680, 300)
            put_text(array, 13, 37, 'Really quit?  [Y]es  [N]o')
        self.assertEqual(read('main_menu', edit=really_quit).mode, 'menu')

    def test_menu_with_the_version_line_and_part_of_the_bar_covered_is_a_menu(self):
        def cover(array):
            array[368:400, :] = 0                 # version line gone
            array[512:528, 176:480] = 0           # '[New Game] ... [Tutorial Game]' gone
            self.box(array, 100, 100, 500, 300)
        self.assertEqual(read('main_menu', edit=cover).mode, 'menu')

    def test_small_window_over_the_map_is_a_prompt(self):
        def actions(array):
            self.box(array, 406, 210, 554, 432, (128, 128, 128))
        self.assertEqual(read('sidebar_calm', edit=actions).mode, 'prompt')

    def test_double_width_border_is_a_prompt(self):
        def thick(array):
            self.box(array, 100, 200, 300, 400)
            self.box(array, 101, 201, 299, 399)
        self.assertEqual(read('sidebar_calm', edit=thick).mode, 'prompt')

    def test_a_dialog_over_a_menu_does_not_hide_a_loaded_game(self):
        # The same box over the in-game sidebar remains a prompt: only menu markers win.
        def really_quit(array):
            self.box(array, 280, 200, 680, 300)
        self.assertEqual(read('sidebar_calm', edit=really_quit).mode, 'prompt')

    def test_full_height_panel_screen_is_game_ui(self):
        # The overmap and look-around screens replace the sidebar with a full-height panel.
        def panel(array):
            array[:, 738] = (255, 255, 255)
            put_text(array, 1, 93, 'evac shelter C-41')
        self.assertEqual(read(edit=panel).mode, 'ui')

    def test_large_window_is_game_ui(self):
        # An inventory-sized window (wider than 50 cells, side border taller than 15 rows) over the sidebar.
        def inventory(array):
            self.box(array, 120, 60, 840, 560)   # shorter than the side-panel divider
        self.assertEqual(read('sidebar_calm', edit=inventory).mode, 'ui')

    def test_mid_width_tall_window_with_all_anchors_is_game_ui(self):
        # The wield window sits over the map with the sidebar intact.
        def wield(array):
            self.box(array, 100, 200, 560, 600)
        self.assertEqual(read('sidebar_calm', edit=wield).mode, 'ui')

    def test_full_width_screen_is_game_ui(self):
        # Crafting spans the whole frame; its tab box splits its top border into a run that reaches the edge.
        def crafting(array):
            self.box(array, 0, 40, 960, 640)
            array[40, 20:100] = 0
            self.box(array, 20, 8, 100, 41)
        self.assertEqual(read('sidebar_calm', edit=crafting).mode, 'ui')

    def test_dialog_over_a_game_screen_is_a_prompt(self):
        def query_over_crafting(array):
            self.box(array, 0, 40, 960, 640)
            self.box(array, 160, 280, 800, 360)   # "Proceed? [Y]es [N]o"
        self.assertEqual(read('sidebar_calm', edit=query_over_crafting).mode, 'prompt')

    def test_narrow_tall_window_is_a_prompt(self):
        # The in-game main menu is taller than 15 rows but narrower than 50 cells.
        def main_menu(array):
            self.box(array, 362, 160, 598, 482)
        self.assertEqual(read('sidebar_calm', edit=main_menu).mode, 'prompt')

    def item_selector(self, array, footer=True):
        # The Reload item window of #896 A2 frame 1868: 298 px wide, narrower than 50 cells, with the
        # filter and category controls drawn into its bottom border (row 31).
        self.box(array, 331, 135, 629, 504)
        if footer:
            array[503, 43 * 8:77 * 8] = 0
            put_text(array, 31, 43, '< [/] Filter >')
            put_text(array, 31, 59, '< [;] categories >')

    def test_narrow_item_selector_is_game_ui(self):
        self.assertEqual(read('sidebar_calm', edit=self.item_selector).mode, 'ui')

    def test_narrow_tall_window_without_the_selector_footer_is_a_prompt(self):
        self.assertEqual(read('sidebar_calm', edit=lambda a: self.item_selector(a, footer=False)).mode, 'prompt')

    def test_dialog_over_an_item_selector_is_a_prompt(self):
        def query_over_selector(array):
            self.item_selector(array)
            self.box(array, 352, 280, 600, 360)   # "How many?"
        self.assertEqual(read('sidebar_calm', edit=query_over_selector).mode, 'prompt')

        def narrow_dialog_over_selector(array):
            self.item_selector(array)
            self.box(array, 400, 200, 548, 422)   # 148x222 floating dialog (< DIALOG_MIN_WIDTH)
        self.assertEqual(read('sidebar_calm', edit=narrow_dialog_over_selector).mode, 'prompt')

        def tall_dialog_over_selector(array):
            self.item_selector(array)
            self.box(array, 362, 160, 598, 482)   # 236x322 floating main menu (>= UI_WINDOW_HEIGHT)
        self.assertEqual(read('sidebar_calm', edit=tall_dialog_over_selector).mode, 'prompt')

    def test_full_height_divider_with_every_sidebar_anchor_is_game_ui(self):
        # A side panel drawn while the sidebar labels are all still legible is not play.
        def divider(array):
            array[:, 300] = (255, 255, 255)
        self.assertEqual(read('sidebar_calm').mode, 'in_play')
        self.assertEqual(read('sidebar_calm', edit=divider).mode, 'ui')

    def test_covered_sidebar_label_is_a_prompt(self):
        def cover(array):
            array[19 * 16:20 * 16, 616:616 + 6 * 8] = 0
        self.assertEqual(read('sidebar_calm', edit=cover).mode, 'prompt')

    def test_loading_splash(self):
        def splash(array):
            array[100:520, 330:620] = (200, 150, 90)
        self.assertEqual(read(edit=splash).mode, 'loading')

    def test_mode_and_death_readings_are_recorded(self):
        frame_ = read('sidebar_calm', 'death_dialog')
        self.assertEqual(reading(frame_, 'mode').value, 'dead')
        self.assertTrue(reading(frame_, 'death').value)
        self.assertEqual(reading(frame_, 'identity').value, 'Russell Dobbs')
        calm = read('sidebar_calm')
        self.assertFalse(reading(calm, 'death').value)
        self.assertEqual(reading(calm, 'identity').abstain, 'no_name_on_screen')


class VitalTests(unittest.TestCase):
    def test_blank_labels_are_the_normal_state(self):
        frame_ = read('sidebar_calm')
        self.assertEqual(vital(frame_, 'pain').value, 1.0)
        self.assertEqual(vital(frame_, 'thirst').value, 0.85)
        self.assertFalse(any(v.critical for v in frame_.vitals))
        self.assertEqual(reading(frame_, 'vital.thirst').value['label'], '')

    def test_labelled_needs_map_through_the_game_ladder(self):
        frame_ = read('sidebar_thirsty_peckish')
        self.assertEqual((vital(frame_, 'thirst').value, vital(frame_, 'thirst').critical), (0.5, False))
        self.assertEqual(vital(frame_, 'hunger').value, 0.7)
        self.assertLess(vital(frame_, 'hunger').value, vital(read('sidebar_calm'), 'hunger').value)
        self.assertEqual(reading(frame_, 'vital.thirst').value['colour'], 'yellow')

    def test_severe_labels_are_critical(self):
        for ladder, critical in ((rd.THIRST, rd.THIRST_CRITICAL), (rd.HUNGER, rd.HUNGER_CRITICAL),
                                 (rd.WEARINESS, rd.WEARINESS_CRITICAL), (rd.REST, rd.REST_CRITICAL), (rd.PAIN, rd.PAIN_CRITICAL)):
            self.assertTrue(critical <= set(ladder))
            self.assertEqual(min(ladder.values()), 0.0)
        self.assertEqual(rd.THIRST_CRITICAL, {'very thirsty', 'dehydrated', 'parched'})
        self.assertEqual(rd.HUNGER_CRITICAL, {'very hungry', 'famished', 'near starving', 'starving'})
        self.assertTrue({'dead tired', 'exhausted'} <= rd.REST_CRITICAL)

    def test_truncated_pain_label_matches_by_prefix(self):
        frame_ = read('sidebar_truncated_pain')
        self.assertEqual(reading(frame_, 'vital.pain').value['label'], 'distracting pain')
        self.assertEqual(vital(frame_, 'pain').value, 0.5)
        self.assertFalse(vital(frame_, 'pain').critical)

    def test_severe_pain_and_red_limb_bars_are_critical(self):
        frame_ = read('sidebar_crowd_red')
        self.assertTrue(vital(frame_, 'pain').critical)
        for limb in ('head', 'torso', 'l_arm', 'r_arm', 'l_leg', 'r_leg'):
            bar = vital(frame_, 'limb', f'part:{limb}')
            self.assertEqual((bar.value, bar.critical), (0.0, True), limb)

    def test_healthy_limb_bars_are_full_and_not_critical(self):
        frame_ = read('sidebar_calm')
        for limb in ('head', 'torso', 'l_arm', 'r_arm', 'l_leg', 'r_leg'):
            bar = vital(frame_, 'limb', f'part:{limb}')
            self.assertEqual((bar.value, bar.critical), (1.0, False), limb)

    def test_partial_bar_glyphs_count_half(self):
        frame_ = read('sidebar_truncated_pain')
        values = {v.scope: v.value for v in frame_.vitals if v.name == 'limb'}
        self.assertTrue(all(0.0 <= value <= 1.0 and (value * 10) % 1 == 0 for value in values.values()))
        self.assertTrue(any(value < 1.0 for value in values.values()))

    def test_covered_label_abstains_instead_of_reading_blank_as_best(self):
        def cover(array):
            array[8 * 16:9 * 16, 616 + 22 * 8:616 + 29 * 8] = 0
        frame_ = read('sidebar_thirsty_peckish', edit=cover)
        self.assertIsNone(vital(frame_, 'thirst'))
        self.assertEqual(reading(frame_, 'vital.thirst').abstain, 'label_occluded')
        self.assertIsNotNone(vital(frame_, 'hunger'))

    def test_unknown_label_text_abstains(self):
        def smudge(array):
            array[9 * 16 + 4:9 * 16 + 12, 616 + 31 * 8:616 + 31 * 8 + 6] = (255, 255, 0)
        frame_ = read('sidebar_calm', edit=smudge)
        self.assertIsNone(vital(frame_, 'hunger'))
        self.assertEqual(reading(frame_, 'vital.hunger').abstain, 'unknown_glyph')


class ThreatTests(unittest.TestCase):
    def test_creature_list_counts_and_buckets(self):
        calm = read('sidebar_calm')
        self.assertEqual((calm.threat, calm.threat_count), ('low', 1))
        crowd = read('sidebar_crowd_red')
        self.assertEqual(crowd.threat, 'lethal')
        self.assertGreaterEqual(crowd.threat_count, 40)
        self.assertEqual(read('sidebar_thirsty_peckish').threat, 'none')

    def test_bucket_thresholds(self):
        self.assertEqual([rd.threat_bucket(n) for n in (0, 1, 2, 3, 9, 10, 50)],
                         ['none', 'low', 'low', 'high', 'high', 'lethal', 'lethal'])

    def test_named_people_are_not_threats(self):
        self.assertIsNotNone(rd.PERSON_NAME.match('Elijah Herring'))
        self.assertIsNotNone(rd.PERSON_NAME.match('Smokes'))
        self.assertIsNone(rd.PERSON_NAME.match('feral human'))

    def threat_rows(self, *rows):
        def draw(array):
            array[24 * 16:27 * 16, 616:960] = 0
            for n, text in enumerate(rows):
                put_text(array, 24 + n, 77, text)
        frame_ = read('sidebar_calm', edit=draw)
        return frame_.threat, frame_.threat_count

    def test_two_entries_per_row_are_both_parsed(self):
        self.assertEqual(self.threat_rows('Z 4 zombies   @ feral human', 'd 2 zombie dogs'), ('high', 7))
        self.assertEqual(self.threat_rows('@ feral human  Z fat zombie'), ('low', 2))

    def test_rows_of_only_named_people_count_nothing(self):
        self.assertEqual(self.threat_rows('@ Smokes   @ Roseann Romo'), ('none', 0))
        self.assertEqual(self.threat_rows('@ Elijah Herring', '@ Smokes  @ Roseann Romo'), ('none', 0))

    def test_named_people_beside_creatures_are_excluded(self):
        self.assertEqual(self.threat_rows('@ Smokes   Z 11 zombies', '@ Roseann Romo  @ feral soldier'), ('lethal', 12))

    def test_empty_list_is_none(self):
        self.assertEqual(self.threat_rows(), ('none', 0))

    def test_threat_is_only_read_in_play(self):
        self.assertIsNone(read('main_menu').threat)
        self.assertEqual(reading(read('main_menu'), 'threat').abstain, 'not_in_play')


class SafetyTests(unittest.TestCase):
    def test_garbage_input_never_raises(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / 'bytes.png').write_bytes(b'not an image at all')
            (base / 'empty.png').write_bytes(b'')
            Image.new('RGB', (1, 1)).save(base / 'tiny.png')
            Image.new('RGBA', (960, 640), (10, 20, 30, 255)).save(base / 'rgba.png')
            Image.new('L', (960, 640), 7).save(base / 'gray.png')
            noise = np.random.default_rng(1).integers(0, 256, (640, 960, 3), dtype=np.uint8)
            Image.fromarray(noise).save(base / 'noise.png')
            for name in ('bytes.png', 'empty.png', 'tiny.png', 'rgba.png', 'gray.png', 'noise.png', 'missing.png'):
                result = BINDING.read_frame(base / name)
                self.assertIn(result.mode, ('unknown', 'prompt', 'menu', 'loading'), name)
                self.assertIsNone(result.game_time, name)
                self.assertFalse(result.death, name)

    def test_read_frame_is_fast(self):
        path = synth('sidebar_calm', 'main_menu')
        try:
            BINDING.read_frame(path)
            start = time.perf_counter()
            for _ in range(10):
                BINDING.read_frame(path)
            self.assertLess((time.perf_counter() - start) / 10, 0.05)
        finally:
            path.unlink()


class LadderTests(unittest.TestCase):
    def rung(self, rung_id):
        return next(r for r in BINDING.ladder if r.id == rung_id)

    def reached(self, rung_id, history):
        state = {}
        return next((index for index, frame in enumerate(history)
                     if rung_id in BINDING.advance_rungs(state, frame)), None)

    def test_ladder_ids_and_evidence(self):
        ids = [r.id for r in BINDING.ladder]
        self.assertEqual(ids, ['in_play', 'armed', 'water_obtained', 'drank', 'food_obtained', 'ate', 'shelter', 'clean_water',
                               'slept', 'survived_first_night', 'elapsed_24h', 'elapsed_72h', 'elapsed_168h', 'resupplied'])
        human = {r.id for r in BINDING.ladder if r.evidence == 'human'}
        self.assertEqual(human, {'armed', 'water_obtained', 'food_obtained', 'shelter', 'clean_water', 'resupplied'})

    def test_human_rungs_are_never_reached(self):
        history = [frame(t=at(0, 61))]
        for r in BINDING.ladder:
            if r.evidence == 'human':
                self.assertIsNone(self.reached(r.id, history))

    def test_in_play_first_index(self):
        self.assertEqual(self.reached('in_play', [frame('menu'), frame('loading'), frame('in_play'), frame('in_play')]), 2)
        self.assertIsNone(self.reached('in_play', [frame('menu')]))

    def test_drank_and_ate_need_an_improvement_between_in_play_readings(self):
        history = [frame(t=1, thirst=0.5, hunger=0.7), frame('prompt', thirst=1.0), frame(t=2, thirst=0.5, hunger=0.7),
                   frame(t=3, thirst=0.85, hunger=0.7), frame(t=4, thirst=0.85, hunger=0.85)]
        self.assertEqual(self.reached('drank', history), 3)
        self.assertEqual(self.reached('ate', history), 4)
        self.assertIsNone(self.reached('drank', history[:3]))
        self.assertIsNone(self.reached('ate', [frame(t=1, hunger=0.85), frame(t=2, hunger=0.7)]))

    def test_slept_needs_a_gain_over_an_hour_of_game_time(self):
        start = at(0, 61, 22)
        quick = [frame(t=start, weariness=0.2), frame(t=start + 1800, weariness=1.0)]
        self.assertIsNone(self.reached('slept', quick))
        slept = [frame(t=start, weariness=0.2), frame(t=start + 1800, weariness=0.2), frame(t=start + 3600, weariness=0.4),
                 frame(t=start + 7200, weariness=1.0)]
        self.assertEqual(self.reached('slept', slept), 3)
        self.assertIsNone(self.reached('slept', [frame(t=start, weariness=1.0), frame(t=start + 36000, weariness=1.0)]))

    def test_elapsed_rungs_use_in_play_clock_minus_first_in_play_clock(self):
        start = at(0, 61, 8)
        history = [frame('menu', t=at(0, 1)), frame(t=start), frame('prompt', t=start + 3 * DAY),
                   frame(t=start + DAY - 1), frame(t=start + DAY), frame(t=start + 3 * DAY), frame(t=start + 5 * DAY), frame(t=start + 7 * DAY)]
        self.assertEqual(self.reached('elapsed_24h', history), 4)
        self.assertEqual(self.reached('elapsed_72h', history), 5)
        self.assertIsNone(self.reached('elapsed_168h', history[:-1]))
        self.assertEqual(self.reached('elapsed_168h', history), 7)

    def test_elapsed_spans_the_year_turn_but_not_a_world_reset(self):
        start = at(3, 91, 20)
        history = [frame(t=start), frame(t=at(0, 1, 12)), frame(t=at(0, 2, 12))]
        self.assertIsNone(self.reached('elapsed_24h', history[:2]))
        self.assertEqual(self.reached('elapsed_24h', history), 2)
        reset = [frame(t=at(3, 1, 8)), frame(t=at(0, 61, 8))]
        self.assertIsNone(self.reached('elapsed_24h', reset))

    def test_misread_far_jump_is_ignored(self):
        start = at(0, 61, 8)
        self.assertIsNone(self.reached('elapsed_168h', [frame(t=start), frame(t=start + 40 * DAY), frame(t=start + 100)]))

    def test_survived_first_night_needs_0600_of_the_next_day_in_play(self):
        start = at(0, 61, 8)
        night = start - 8 * 3600 + 2 * DAY // 2  # midnight after the first day
        self.assertEqual(night, at(0, 62, 0))
        history = [frame(t=start), frame(t=night), frame(t=night + 5 * 3600 + 3599), frame('dead', t=night + 6 * 3600),
                   frame(t=night + 6 * 3600), frame(t=night + 9 * 3600)]
        self.assertEqual(self.reached('survived_first_night', history), 4)
        self.assertIsNone(self.reached('survived_first_night', history[:3]))
        late = at(0, 61, 22)
        self.assertEqual(self.reached('survived_first_night', [frame(t=late), frame(t=at(0, 62, 5, 59, 59)), frame(t=at(0, 62, 6))]), 2)


class BindingShapeTests(unittest.TestCase):
    def test_identity_and_constants(self):
        self.assertEqual((BINDING.binding_id, BINDING.binding_version, BINDING.game_time_unit), ('cdda', 3, 'seconds'))
        self.assertEqual(BINDING.long_activity_seconds, 900)
        self.assertEqual(BINDING.map_region, (0, 0, 608, 640))
        self.assertTrue({'h', 'j', 'k', 'l', 'y', 'u', 'b', 'n', 'UP', 'DOWN', 'LEFT', 'RIGHT'} <= BINDING.movement_keys)
        self.assertGreater(BINDING.max_clock_jump_seconds, BINDING.long_activity_seconds)

    def test_every_reading_is_versioned(self):
        for r in read('sidebar_calm').readings:
            self.assertEqual(r.version, rd.MODE_READER_VERSION if r.reader == 'mode' else rd.READER_VERSION)


class DayCheckTests(unittest.TestCase):
    """The lineage day check uses #382's severe list, narrower than the readers' `critical` flag."""

    def needs(self, thirst='', hunger='', weariness='fresh', rest='', critical=False):
        value = lambda label: dict(label=label, level=0.5, critical=critical)
        # read_weariness's shape: `label` is the worse of the two, with each kept in its own field.
        wear, rested = rd.WEARINESS[weariness], rd.REST[rest]
        tired = dict(label=weariness if wear <= rested else rest, level=min(wear, rested), critical=critical,
                     weariness=weariness, rest=rest, colour=None)
        return {'vital.thirst': value(thirst), 'vital.hunger': value(hunger), 'vital.weariness': tired}

    def test_severe_labels_fail_and_others_pass(self):
        b = CddaBinding(atlas=Atlas.load())
        self.assertEqual(b.severe_needs(self.needs()), [])
        self.assertEqual(b.severe_needs(self.needs(thirst='parched', hunger='famished', rest='dead tired')),
            ['thirst: parched', 'hunger: famished', 'rest: dead tired'])
        # Severe pain, extreme weariness and red labels are critical to the readers but not in #382's list.
        values = self.needs(thirst='thirsty', hunger='hungry', weariness='extreme', critical=True)
        values['vital.pain'] = dict(label='severe pain', level=0.1, critical=True)
        self.assertEqual(b.severe_needs(values), [])

    def test_rest_is_read_even_when_weariness_is_the_worse_label(self):
        b = CddaBinding(atlas=Atlas.load())
        for weariness, rest in (('extreme', 'dead tired'), ('very', 'dead tired'), ('extreme', 'exhausted')):
            values = self.needs(weariness=weariness, rest=rest)
            self.assertEqual(values['vital.weariness']['label'], weariness)   # the case the review found
            self.assertEqual(b.severe_needs(values), [f'rest: {rest}'])

    def test_needs_not_legible_abstain(self):
        b = CddaBinding(atlas=Atlas.load())
        partial = self.needs()
        del partial['vital.hunger']
        self.assertIsNone(b.severe_needs(partial))
        self.assertIsNone(b.severe_needs({}))

    def test_a_severe_need_that_was_read_counts_even_if_another_is_unreadable(self):
        b = CddaBinding(atlas=Atlas.load())
        partial = self.needs(thirst='parched')
        del partial['vital.weariness']   # the weariness reader abstains as a whole
        self.assertEqual(b.severe_needs(partial), ['thirst: parched'])

    def test_severe_sets_are_the_readers_critical_sets(self):
        from harness.evaluation.cdda.binding import DAY_CHECK_SEVERE
        self.assertEqual({k[0]: set(v) for k, v in DAY_CHECK_SEVERE.items()},
            {'vital.thirst': rd.THIRST_CRITICAL, 'vital.hunger': rd.HUNGER_CRITICAL, 'vital.weariness': rd.REST_CRITICAL})


class EnvironmentTests(unittest.TestCase):
    def _frame(self, name: str, edit=None) -> rd.Frame:
        path = synth(name, edit=edit)
        try:
            arr = np.array(Image.open(path).convert('RGB'))
            return rd.Frame(arr, Atlas.load())
        finally:
            path.unlink()

    def test_reads_all_calm_and_weather_sidebar_fixtures(self):
        calm, conf, err = rd.read_environment(self._frame('sidebar_calm'))
        self.assertIsNone(err)
        self.assertGreaterEqual(conf, 0.95)
        self.assertEqual(calm['place'], 'field')
        self.assertEqual(calm['lighting'], 'bright')
        self.assertEqual(calm['weather'], 'Clear')
        self.assertEqual(calm['moon'], 'New moon')
        self.assertEqual(calm['wind'], 'Light Air')
        self.assertIsNone(calm['temperature'])
        self.assertEqual(calm['clock_minutes'], 8 * 60 + 5)
        self.assertEqual(calm['day_number'], 61)

        crowd, _, err = rd.read_environment(self._frame('sidebar_crowd_red'))
        self.assertIsNone(err)
        self.assertEqual((crowd['place'], crowd['lighting'], crowd['weather'], crowd['wind']),
                         ('road', 'very dark', 'Drizzle', 'Strong Breeze'))
        self.assertIsNone(crowd['temperature'])

        bank, _, err = rd.read_environment(self._frame('sidebar_thirsty_peckish'))
        self.assertIsNone(err)
        self.assertEqual((bank['place'], bank['weather'], bank['moon'], bank['clock_minutes']),
                         ('river bank', 'Cloudy', 'Waxing crescent', 13 * 60 + 19))

        shelter, _, err = rd.read_environment(self._frame('sidebar_two_digit_hour'))
        self.assertIsNone(err)
        self.assertEqual((shelter['place'], shelter['weather'], shelter['wind']),
                         ('evac shelter B-19', 'Sunny', 'Calm'))

        winter, _, err = rd.read_environment(self._frame('sidebar_winter_day1'))
        self.assertIsNone(err)
        self.assertEqual((winter['place'], winter['lighting'], winter['moon'], winter['day_number']),
                         ('evac shelter A-23', 'very dark', 'Half moon', 1))

    def test_parses_numeric_temperature_when_present(self):
        def write_temp(arr):
            arr[18 * 16:19 * 16, 616 + 34 * 8:616 + 43 * 8] = 0
            put_text(arr, 18, 35, '68 F', x0=616)

        env, _, err = rd.read_environment(self._frame('sidebar_calm', edit=write_temp))
        self.assertIsNone(err)
        self.assertEqual(env['temperature'], {'value': 68.0, 'unit': 'F'})

    def test_abstains_on_popup_divider_occluded_label_and_unknown_glyph(self):
        def popup(arr):
            arr[100, 100:340] = (150, 150, 150)

        def divider(arr):
            arr[20:600, 500] = (150, 150, 150)

        def hide_weather_label(arr):
            arr[14 * 16:15 * 16, 616:616 + 8 * 8] = 0

        def smudge_moon(arr):
            arr[15 * 16 + 4:15 * 16 + 12, 616 + 10 * 8 + 1:616 + 10 * 8 + 7] = (150, 150, 150)

        for edit, expected in ((popup, 'occluded'), (divider, 'occluded'),
                               (hide_weather_label, 'label_occluded'), (smudge_moon, 'unknown_glyph')):
            val, conf, err = rd.read_environment(self._frame('sidebar_calm', edit=edit))
            self.assertIsNone(val)
            self.assertIsNone(conf)
            self.assertEqual(err, expected)


if __name__ == '__main__':
    unittest.main()
