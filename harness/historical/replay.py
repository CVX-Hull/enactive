"""Reflection accounting for sealed context-prefix replays."""


ARCHIVE_SPEND_KEYS = 'percent_player_plus_reflection_saved', 'player_plus_reflection'


def account_background(totals, purpose, row, counted, threshold):
    usage = row['usage'] if row.get('usage_available') else None
    if purpose == 'reflection' and usage is not None and usage['cacheWrite'] > threshold:
        totals['large_reflection_responses'] += 1
        totals['large_reflection_write_tokens'] += usage['cacheWrite']
        totals['large_reflection_reported_usd'] += counted


class BackgroundReplay:
    def __init__(self):
        self.in_flight = set()
        self.next_request()

    def next_request(self):
        self.activity = set()
        self.commits = []

    def observe(self, event):
        fields = event.fields
        request = fields.get('request_id')
        if event.type == 'working-state-commit' and fields.get('cause') == 'reflection':
            self.commits.append(request)
        elif fields.get('purpose') == 'reflection':
            if event.type == 'request-start':
                self.in_flight.add(request)
                self.activity.add(request)
            elif event.type == 'response-complete':
                self.in_flight.discard(request)
                self.activity.add(request)

    @property
    def eviction_label(self):
        return '+reflection' if self.commits else ''

    def details(self):
        return dict(reflection_activity=sorted(self.activity), reflection_commits=self.commits,
                    reflection_in_flight=sorted(self.in_flight))

    def record_eviction(self, totals):
        totals['eviction_reflection_activity'] += bool(self.activity or self.in_flight)
        totals['eviction_reflection_in_flight'] += bool(self.in_flight)
