"""CDDA reader labels, validation keys and danger markers for the spectator."""
from .clock import format_clock

NEEDS = ('thirst', 'hunger', 'weariness', 'pain')
PART_PREFIX = 'vital.limb.'
THREAT_READER = 'threat'
THREAT_MARKERS = {'lethal': 'L', 'high': 'H'}
THREAT_LEGEND = 'L marks a lethal crowd and H a high crowd on the creature list.'
READINGS = (
    ('mode', 'Mode', 'label'),
    ('game_time', 'Game clock', 'clock'),
    *((f'vital.{name}', name.capitalize(), 'vital') for name in NEEDS),
    (PART_PREFIX, 'Limbs', 'parts'),
    (THREAT_READER, 'Creatures listed', 'threat'),
    ('identity', 'Identity', 'value'),
    ('death', 'Death screen', 'boolean'),
)

METRIC_READERS = {
    'mode.ui_share': ('mode', 'mode_ui'),
    'mode.interruption_share': ('mode', 'mode_ui'),
    'needs.severe_share': ('mode', *NEEDS),
    'ladder.reached': ('clock', 'mode', *NEEDS),
}


def validation_key(reader, version=None, value=None, validation=None):
    if reader == 'mode' and value in ('ui', 'prompt'):
        checked = ((validation or {}).get('mode') or {}).get('version')
        if isinstance(version, int) and (not isinstance(checked, int) or version > checked):
            return 'mode_ui'
    if reader == 'game_time':
        return 'clock'
    if reader.startswith('vital.') and not reader.startswith(PART_PREFIX):
        return reader.split('.', 1)[1]
    return reader


def reading_text(style, value):
    if style == 'clock':
        return format_clock(value)
    if style == 'label':
        return value.replace('_', ' ')
    if style == 'vital':
        return 'critical' if value.get('critical') else value.get('label') or f'level {value["level"]:.0%}'
    if style == 'threat':
        return f'{value["count"]} ({value["bucket"]})'
    if style == 'boolean':
        return 'yes' if value else 'no'
    return value


def present_readings(readings):
    rows, badges = [], []
    for key, name, style in READINGS:
        if style == 'parts':
            parts = [row for reader, row in readings.items() if reader.startswith(key)]
            if not parts:
                continue
            usable = [row for row in parts if not row['abstain']]
            critical = [row for row in usable if row['value']['critical']]
            if not usable:
                rows.append(dict(name=name, abstain='not read'))
            else:
                label = f'{len(critical)} critical' if critical else 'none critical'
                rows.append(dict(name=name, text=label, reading=usable[0]))
                if critical:
                    badges.append(dict(name=name.lower(), text=label, critical=True, reading=critical[0]))
            continue
        row = readings.get(key)
        if row is None:
            continue
        if row['abstain']:
            rows.append(dict(name=name, abstain=row['abstain'].replace('_', ' ')))
        else:
            label = reading_text(style, row['value'])
            rows.append(dict(name=name, text=label, reading=row))
            if style == 'vital' and (row['value'].get('critical') or row['value'].get('label')):
                badges.append(dict(name=name.lower(), text=label, critical=bool(row['value'].get('critical')), reading=row))
    return rows, badges


def threat_marker(frame):
    count, threat = frame.get('threat_count'), frame.get('threat')
    return dict(mark=THREAT_MARKERS.get(threat), detail=f'{count} creatures' if count else None)
