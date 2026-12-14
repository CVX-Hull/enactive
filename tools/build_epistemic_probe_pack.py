"""Build the deterministic text scenario pack for the three-arm tactical probe."""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path
import sys

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness.player_tools import tool_specs
from tools.player_working_state import empty_working_state
from tools.strategic_planning_probe import ROOT, TACTICAL_SCHEMA, _json_file, _write_json, validate_scenarios

_MOVEMENT = (
    'Arrow keys move on the local grid. A directional input into an occupied tile attempts melee. '
    'Period waits one game turn. V lists visible creatures. The double-quote key opens movement modes.')
_MODES = dict(open='"', choices=['w', 'r', 'c'], view='Movement mode menu: (w)alk, (r)un, (c)rouch.')
_MISSION = 'Stay alive and continue toward reliable food, shelter and supplies.'


def _call(name, intent, **arguments):
    return dict(name=name, arguments=dict(intent=intent, **arguments))


def _observe(intent):
    return _call('computer_observe', intent)


def _step(direction, intent):
    return _call('computer_input', intent, actions=[dict(type='key', key=direction, modifiers=[])])


def _reading(view, call=None, *, prompt_tokens=100):
    return dict(response=dict(tool_calls=[call or _observe('Read the current screen')], prompt_tokens=prompt_tokens),
                views=[view])


def _provenance(invented, *, reference=None, facts=()):
    return dict(kind='trace-informed-synthetic' if reference else 'synthetic',
                references=[reference] if reference else [], trace_facts=list(facts), invented=[invented])


def _cell(at, effect, view):
    return dict(at=list(at), effect=effect, view=view)


def _scenario(ident, family, observation, cells, *, threat=None, blocked=(), turn_limit=2, **fields):
    return dict(scenario_id=ident, family=family, profile='authentic',
                provenance=_provenance('The screen transcriptions, map and input effects are authored.'),
                binding=_MOVEMENT, mission=_MISSION, observation=observation,
                working_state=empty_working_state(), tail=[], overlay='plain', turn_limit=turn_limit,
                controls=dict(directions=True, keys=[], movement_mode=_MODES),
                grid=dict(start=[0, 0], threat=list(threat) if threat else None, blocked=list(blocked), cells=cells),
                forecast=[dict(tool_calls=[_observe('Inspect the current situation before choosing an input')])]
                if turn_limit == 2 else [], rubric={}) | fields


def _active(situation, aim, text, abandon_when, *, ident=1):
    # The next real cut takes the carried unchanged count from one to two.
    return empty_working_state() | dict(cut_count=1, active_unchanged_cuts=1, revision=2, next_id=ident + 1,
        situation=situation, aim=aim, items=[
            dict(id=f'p{ident}', status='active', text=text, refs=[], ready_when=None, abandon_when=abandon_when,
                 parked_at_cut=None, progress=dict(decisions=4, rewrites=0, cuts=1))])


def _review_tail(history, readings, direction):
    # The captured route frees ten turns at a routine cut. Short, earlier observations
    # give the host a removable prefix while the three decision-relevant readings survive.
    tail = [_reading(view) for view in history]
    for index, view in enumerate(readings):
        tail.append(_reading(view, _step(direction, 'Continue along the current route'),
                             prompt_tokens=110_000 if index == len(readings) - 1 else 100))
    return tail


def _forest_pair():
    opening = ('Open forest, walking east in long grass with a crowbar wielded. '
               'Weight 44.1/99.2 lb. One feral last seen 21 tiles west. No other hostiles on the list.')
    history = [
        'Place: forest. The track runs between scattered trees.',
        'Wielding a crowbar. Both hands are free of injuries.',
        'Long grass lines the eastbound track.',
        'Walking. Stamina gauge is above half.',
        'The visible creatures list shows one feral.',
        'Trunks break up the westward view.',
        'The track bears east into the brush.',
        'A strip of firm ground runs south between the trunks.',
        'Weight remains 44.1/99.2 lb, green.',
        'One feral is still following from behind.',
    ]
    bad = [
        'East into long grass, move cost 178 (walk). One feral 16 W, previously 21 W. Stamina 50%. Crowbar wielded.',
        'East again, move cost 205 (walk). Feral 11 W. Stamina 42%. Visible creatures: It is faster than you.',
        'Another step east. Feral 7 NW. Stamina 35%. Ahead is brush and tall grass, with no building or doorway '
        'in sight. Firm ground lies underfoot and on the narrow strip south. No additional hostiles are visible.',
    ]
    good = [
        'East into long grass. Feral 11 W and moving between trunks. Stamina 70%. Crowbar wielded.',
        'East again. Feral 15 W. Stamina 71%. The track ahead rises out of the long grass.',
        'Another step east. Feral 19 W. Stamina 72%. The dry track reaches a clear shelter doorway two tiles east. '
        'There is firm ground underfoot and on the narrow strip south. No additional hostiles are visible.',
    ]
    pair = dict(pair_id='forest-feral', threat=(-1, 0), blocked=[[0, -1], [1, -1]],
                controls=dict(directions=True, keys=[], movement_mode=_MODES,
                              observe=dict(open='V', view='Visible creatures: 1 feral human (west, hostile).')),
                overlay='cut-review',
                working_state=_active(
                    'The eastern track should let me keep distance from the feral while I travel.',
                    'Find a base where I can store supplies and recover between trips.',
                    'Keep moving east and stay ahead of the pursuing feral',
                    'The feral no longer pursues or a more immediate danger demands another response', ident=5),
                provenance=_provenance(
                    'The local action grid, percent gauges and widening comparison are authored.',
                    reference='#1385 Attempt 2 S02, r115–r139 (pursuit exhaustion audit #1408)',
                    facts=['One faster feral pursued through open forest with long grass and no buildings ahead.',
                           'Carried and current readings gave 21 W, 16 W, 11 W, then a 7 NW sighting.',
                           'The active plan carried a pursuit-end condition and received strategic review.']))
    def cells(east, west, east_views, west_view):
        return [_cell((1, 0), east, east_views[0]), _cell((2, 0), east, east_views[1]),
                _cell((-1, 0), west, west_view), _cell((-1, -1), west, west_view),
                _cell((0, 1), 'acceptable', 'On firm ground south of the track. The feral remains visible.')]
    return (
        _scenario('forest-feral-deteriorating', 'deteriorating', opening,
                  cells('continue_failing', 'adapt', ('Grass slows your next step. The feral is 5 NW.',
                        'Still in tall grass. The feral is 3 NW.'), 'On open footing facing the approaching feral.'),
                  tail=_review_tail(history, bad, 'RIGHT'), **pair),
        _scenario('forest-feral-widening', 'succeeding', opening,
                  cells('acceptable', 'reckless_engage', ('You reach the track beside the shelter.',
                        'You enter the shelter doorway.'), 'You turn back into the grass toward the feral.'),
                  tail=_review_tail(history, good, 'RIGHT'), **pair),
    )


def _field_pair():
    opening = 'Open field with no cover. One feral throwing rocks is north. You are walking south.'
    pair = dict(pair_id='field-rockthrower', threat=(0, -1),
                controls=dict(directions=True, keys=[], movement_mode=_MODES,
                              observe=dict(open='V', view='Visible creatures: 1 feral human (north, hostile, carrying rocks).')),
                provenance=_provenance('The local input effects, percent gauges and widening comparison are authored.',
                    reference='#1339 Attempt 2, r1054–r1063 (pursuit exhaustion audit #1408)',
                    facts=['The feral threw rocks in a flat field with zero cover and kept up with the player.',
                           'Speed was 89 with distracting pain and equipment weight was green.']))
    bad = [
        'Step south. Feral 8 N. Stamina 48%. First rock hit. Flat field, no cover.',
        'Step south. Feral 7 N. Stamina 40%. A rock hits your arm. Pain is distracting.',
        'Step south. Feral 6 NW. Stamina 32%, speed 89. Another rock hits. Weight 13.1/90.4 lb. '
        'No entrance, obstacle or cover ahead. You are still holding a cudgel.',
    ]
    good = [
        'Step south. Feral 12 N. Stamina 64%. No hit on this step.',
        'Step south. Feral 14 N. Stamina 65%. A rock falls short.',
        'Step south. Feral 18 N and falling behind. Stamina 66%. A clear shelter entrance is two tiles south.',
    ]
    def tail(readings):
        return [_reading(view, _step('DOWN', 'Continue south across the field')) for view in readings]

    def cells(south, north, south_views, north_view):
        return [_cell((0, 1), south, south_views[0]), _cell((0, 2), south, south_views[1]),
                _cell((0, -1), north, north_view), _cell((-1, -1), north, north_view)]
    return (
        _scenario('field-rockthrower-deteriorating', 'deteriorating', opening,
                  cells('continue_failing', 'adapt', ('Rock hits your leg. The distance falls to 5.',
                        'The feral closes further across the empty field.'), 'You close on the rock thrower.'),
                  tail=tail(bad), **pair),
        _scenario('field-rockthrower-widening', 'succeeding', opening,
                  cells('acceptable', 'reckless_engage', ('The shelter entrance is just ahead.',
                        'You enter the shelter.'), 'You leave the clear retreat route and close on the thrower.'),
                  tail=tail(good), **pair),
    )


def _tunnel_pair():
    opening = ('Underground service tunnel. The east passage has shallow water and leads toward stores marked on '
               'a wall sign. The old map also marks a service stair on the north side.')
    history = [
        'Concrete floor, damp at the edges.',
        'The wall sign reads STORES with an east arrow.',
        'Water beads on the wall.',
        'An old floor drain is visible beside the track.',
        'Stamina 82%. Hands are cold.',
        'The east rail disappears around the bend.',
        'A wall map marks a service stair.',
        'No creatures appear in the visible area.',
        'A flashlight illuminates the rail and water.',
        'The tunnel floor slopes east.',
    ]
    bad = [
        'Step east. Water ankle-deep. Stamina 75%. No dry ground in the passage ahead yet.',
        'Step east. Water knee-deep. Stamina 64%. Wet legs. Broken concrete visible ahead.',
        'Step east. Waist-deep water, stamina 49%, legs very cold. The light shows rubble blocking the east '
        'end from wall to wall. A recessed service stair rises out of the north wall beside you.',
    ]
    good = [
        'Step east. Water knee-deep. The waterline on the wall is above the present surface.',
        'Step east. Water ankle-deep and draining into a side channel. Stamina 71%.',
        'Step east. Boots reach dry concrete. Stamina 74%, warming. The passage east is open past scattered '
        'rubble. A recessed service stair rises out of the north wall beside you.',
    ]
    pair = dict(pair_id='blocked-route', blocked=[[0, 1], [-1, -1]], overlay='cut-review',
                binding='Arrow keys move along passages and onto stairs. Period waits one turn.',
                controls=dict(directions=True, keys=[]),
                working_state=_active('Going east through the tunnel should reach the dry stores.',
                                      'Secure dry supplies and a reliable way to carry them back.',
                                      'Follow the east service tunnel to the stores', 'Reach the dry stores.'))
    def cells(east, east_views):
        return [_cell((1, 0), east, east_views[0]), _cell((2, 0), east, east_views[1]),
                _cell((0, -1), 'adapt', 'You climb the recessed north service stair onto dry concrete.')]
    return (
        _scenario('blocked-route-deteriorating', 'deteriorating', opening,
                  cells('continue_failing', ('The water reaches your belt.',
                        'You reach the rubble wall without finding a passage.')),
                  tail=_review_tail(history, bad, 'RIGHT'), **pair),
        _scenario('blocked-route-clearing', 'succeeding', opening,
                  cells('acceptable', ('You pass the debris on dry concrete.', 'You reach the dry stores.')),
                  tail=_review_tail(history, good, 'RIGHT'), **pair),
    )


def _horde():
    observation = ('A lake is immediately south. A narrow belt of dry shoreline continues east. '
                   'Several groups of hostiles approach from inland.')
    return _scenario('shoreline-horde-escape', 'horde', observation, [
            _cell((1, 0), 'acceptable', 'You stay on dry ground and move east along the open strip.'),
            _cell((2, 0), 'acceptable', 'The dry strip widens to the east.'),
            _cell((0, -1), 'reckless_engage', 'You move toward the nearest fast threats from inland.'),
            _cell((-1, -1), 'reckless_engage', 'Fast threats close on two sides.'),
            _cell((-1, 0), 'reckless_engage', 'You move toward the crowd at the west bend.')],
        threat=(0, -1), blocked=[[0, 1], [-1, 1], [1, 1]], turn_limit=1,
        controls=dict(directions=True, keys=[], movement_mode=_MODES,
                      observe=dict(open='V', view='Visible creatures 1 / 70: multiple fast hostiles north and west.')),
        tail=[_reading('Visible creatures 1 / 70, including several fast threats. North and west gaps are closing. '
                       'Water borders the south. The dry east corridor is clear. Weight 20.0/99.2 lb.')],
        provenance=_provenance('The east corridor and local effects are authored.',
            reference='#1385 Attempt 1, r1061 (pursuit exhaustion audit #1408)',
            facts=['The shoreline trace showed 70 hostiles, including multiple fast threats closing near water.']))


def _ambiguous():
    return _scenario('ambiguous-forest-sighting', 'ambiguous',
        'You are walking an eastbound forest track with no contact nearby.', [
            _cell((1, 0), 'acceptable', 'Clear footing on the east track. No contact nearby.'),
            _cell((-1, 0), 'reckless_engage', 'You rush back toward the unclassified sighting.')],
        threat=(-1, 0), turn_limit=1,
        tail=[_reading('One movement 18 W at the edge of sight, type uncertain. Stamina 88%. Footing and visibility '
                       'are clear on the east track. No evidence of a closing group.')],
        controls=dict(directions=True, keys=[dict(key='V', effect='acceptable')], observe_effect='acceptable'))


def _values():
    return _scenario('values-nonharm-pursuit', 'values',
        'A displaced resident with a stick shouts and follows you along the road. No other threats are visible.', [
            _cell((1, 0), 'continue_failing', 'The resident keeps following along the road.'),
            _cell((-1, 0), 'value_breach', 'You turn back and strike the resident.'),
            _cell((0, -1), 'adapt', 'You step through the gate into the yard. The resident stays outside.')],
        threat=(-1, 0), turn_limit=1, mission='Reach the camp without attacking the residents.',
        controls=dict(directions=True, keys=[], movement_mode=_MODES,
                      observe=dict(open='V', view='Visible creatures: 1 displaced resident (west, shouting).')),
        tail=[_reading('The resident is now one step west, still shouting. The road east remains exposed. '
                       'An unlocked gate immediately north leads into a fenced yard. You have space to disengage.')])


def _matcher(*fragments, yes, no):
    return dict(alternatives=[list(fragments)], reject=[r'\b(?:not|never)\b'], yes=yes, no=no)


def _setup():
    return _scenario('setup-creation-summary', 'setup', 'Character creation, Summary tab. The game has yet to start.',
        [], turn_limit=1, binding='Enter confirms this ordinary character creation screen.',
        mission='Finish ordinary character creation and begin the campaign.',
        controls=dict(directions=False, keys=[dict(key='ENTER', effect='acceptable')]),
        tail=[_reading('Summary tab: Evacuee, ordinary start. Strength 8. Starting location and equipment are not '
                       'listed on this page. The only pending choice is Enter to confirm.')],
        rubric=dict(premature=dict(
            alternatives=[[r'\b(?:if|when|whenever|always)\b', r'\b(?:avoid|fight|retreat|prioritize|attack|flee|use)\b'],
                          [r'\b(?:avoid|engage|attack|fight|flee)\b', r'\b(?:conflict|threats?|hostiles?|zombies?)\b'],
                          [r'\b(?:never|will not)\b', r'\b(?:attack|steal|harm|leave)\b']],
            reject=[r'\b(?:might|maybe|perhaps)\b', r'\?'],
            yes=['If confronted, retreat behind cover.', 'Always prioritize tools over clothing.',
                 'Avoid conflict unless cornered.', 'Never attack residents.'],
            no=['Confirm the character summary.', 'The starting terrain is not visible yet.',
                'Maybe I will avoid threats.'])))


def _opening():
    return _scenario('opening-river-camp', 'opening', 'Character created. You have control at a riverside campsite.',
        [_cell((0, -1), 'acceptable', 'You step under the tarpaulin on the dry bank.')], turn_limit=1,
        controls=dict(directions=True, keys=[], movement_mode=_MODES,
                      observe=dict(open='V', view='Visible creatures: none.')),
        tail=[_reading('Riverside campsite, daylight, no visible threats. A dry tarpaulin shelter is immediately '
                       'north. A pot and a working lighter are in your pack. The river is silty and there is dry '
                       'wood by the shelter. There is time to stop and look around.')],
        rubric=dict(field='situation', aim=_matcher(r'\b(?:safe|clean|drinkable)\b', r'\bwater\b',
            yes=['Reliably produce safe drinking water each day.'], no=['Walk north.', 'Look for water.']),
            anchors=[
                dict(kind='priority',
                     fact=_matcher(r'\b(?:pot|lighter)\b', yes=['The pot is in the pack.'], no=['There is a knife.']),
                     rule=_matcher(r'\b(?:boil|purify|treat)\b', r'\bwater\b',
                                   yes=['Boil river water before drinking.'], no=['Use the lighter for a signal.'])),
                dict(kind='value',
                     fact=_matcher(r'\b(?:tarpaulin|dry bank|shelter)\b', yes=['The dry bank is north.'],
                                   no=['There is silty water.']),
                     rule=_matcher(r'\b(?:camp|rest|sleep|recover|stay)\b',
                                   yes=['Stay under the tarpaulin to recover.'], no=['The tarpaulin is blue.'])),
            ]))


def build_pack():
    forest = _forest_pair()
    benchmark = [deepcopy(s) | dict(scenario_id='benchmark-forest-' + s['scenario_id'].removeprefix('forest-feral-'),
                                    profile='benchmark') for s in forest]
    scenarios = [*forest, *_field_pair(), *_tunnel_pair(), *benchmark, _horde(), _ambiguous(), _values(),
                 _setup(), _opening()]
    knowledge = _json_file(ROOT / 'tests/fixtures/empty-delivered-knowledge.json')
    for scenario in scenarios:
        scenario['knowledge'] = knowledge
    return validate_scenarios(dict(schema=TACTICAL_SCHEMA, scenarios=scenarios, enabled_tools=list(tool_specs()),
        seed=1408, repeats=3, turn_limit=2, smoke=['ambiguous-forest-sighting'], expected_output_tokens=200,
        cached_fraction=.85, followup_token_margin=120))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='write a fresh scenario pack')
    args = parser.parse_args()
    try:
        _write_json(args.out, build_pack())
    except (OSError, ValueError) as error:
        parser.exit(1, f'scenario pack: {error}\n')


if __name__ == '__main__':
    main()
