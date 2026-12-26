"""Calendar labels and game-time units for the CDDA binding."""
from datetime import datetime
import re

DAY_SECONDS = 24 * 3600

CLOCK = re.compile(r'(?:(?P<era>.*?)[, ]+)?day (?P<day>\d+)[, ]+(?P<time>\d{1,2}:\d{2}(?::\d{2})?)'
                   r'(?:\s+(?P<period>AM|PM))?', re.I)
TIME_OF_DAY = re.compile(r'(?P<time>\d{1,2}:\d{2}(?::\d{2})?)\s*(?P<period>AM|PM)?', re.I)


def parse_clock_label(label):
    if re.match(r'^\d{4}-\d\d-\d\d[T ]', label):
        try:
            date = datetime.fromisoformat(label)
        except ValueError:
            return None
        return ('iso', date.utcoffset()), date.toordinal() * DAY_SECONDS + date.hour * 3600 + date.minute * 60 + date.second
    label = label.strip()
    calendar = CLOCK.fullmatch(label)
    match = calendar or TIME_OF_DAY.fullmatch(label)
    if match is None:
        return None
    hour, minute, *second = map(int, match['time'].split(':'))
    seconds = second[0] if second else 0
    if minute >= 60 or seconds >= 60:
        return None
    if match['period']:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if match['period'].upper() == 'PM' else 0)
    if hour >= 24:
        return None
    time_of_day = hour * 3600 + minute * 60 + seconds
    if calendar is None:
        return None, time_of_day
    return ('day', (calendar['era'] or '').strip().casefold()), int(calendar['day']) * DAY_SECONDS + time_of_day


def format_clock(value):
    if value is None:
        return None
    day, clock = divmod(value, DAY_SECONDS)
    hour, minute = divmod(clock // 60, 60)
    return f'day {day + 1}, {hour:02}:{minute:02}'
