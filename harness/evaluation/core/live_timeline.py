"""Derive live readings, events and aggregates from a page and its saved frontier."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict

from .derive import (CORE_VERSION, READER_CLOCK, READER_FRAME, READER_INPUT, STALL_DECISIONS, STUCK_CHANGE, STUCK_INPUTS,
                     VITAL_STEP, frame_confidence, max_jump, movement_key, page_readings, unit_seconds)
from .metrics import INSUFFICIENT, LOST_REASONS, _row, censor_reason
from .records import EventRow, dumps, loads

#: The most queued alternative-clock and episode rows one live pass settles: one operation page.
RECONCILE_ROWS = 256


def _successors(values):
    """The next legible observation at every page position, computed in one reverse pass."""
    following = None
    result = [None] * len(values)
    for index in range(len(values) - 1, -1, -1):
        result[index] = following
        if values[index] is not None:
            following = values[index]
    return result


class LiveTimeline:
    def __init__(self, rows, binding):
        self.rows = rows
        self.binding = binding
        self.state = rows.get('timeline', 'frontier', {})
        self.counts = Counter(self.state.get('counts', {}))
        self.coverage = Counter(self.state.get('coverage', {}))
        self.handoff_rows = []
        self.new_handoff_actors = set()
        self.closed_stalls = set()
        self.budget = RECONCILE_ROWS  # queued alternative rows this pass may still settle

    @staticmethod
    def reconciling(db) -> bool:
        """A saved frontier still holds a queued alternative branch, so a pass must run even with nothing new."""
        row = db.execute("SELECT value FROM live_state WHERE domain='timeline' AND key='frontier'").fetchone()
        return bool(row and loads(row[0]).get('reconcile'))

    def advance(self, steps, readings, operation_events):
        self.reconcile()  # a branch queued by an earlier pass settles before this page's steps
        frames, actions, changes, by_seq = page_readings(steps, readings)
        times = _successors([frame.game_time for frame in frames])
        names = _successors([frame.identity for frame in frames])
        state = self.state
        handoffs = {event.seq_start: event for event in operation_events if event.kind == 'handoff'}
        for event in operation_events:
            self.rows.event(f'operation:{event.seq_start}:{event.kind}', event)
            if event.kind == 'custody_stop':
                state['custody_stop'] = True
        for step, frame, action, change, following, next_name in zip(steps, frames, actions, changes, times, names):
            seq = step.seq
            rank = step.decision
            confidence = frame_confidence([frame])
            first = state.get('first_in_play')
            if frame.mode == 'in_play' and first is None:
                state['first_in_play'] = [seq, rank]
            if step.source_id is not None:
                self.counts['captured'] += 1
                for name, reading in by_seq.get(seq, {}).items():
                    if name != READER_INPUT:
                        self.coverage[name] += int(reading.abstain is None)
                self.coverage[READER_CLOCK] += 0

            sample = dict(seq=seq, rank=rank, wall=step.wall, tokens=step.tokens, dollars=step.dollars,
                          mode=frame.mode, confidence=confidence, captured=step.source_id is not None)
            event = self._guard(sample, frame.identity, frame.game_time, following, next_name)
            if event:
                self._record_episode(event)
            self._appearance(frame, seq, confidence)
            self._decision(sample, frame)
            if step.kind == 'input':
                self._input(step, action, change)
            if handoff := handoffs.get(seq):
                self._handoff(handoff, rank)
            if pending := state.get('pending_identity'):
                self._alternative_clock(pending, sample, frame.game_time, following)
            self._milestones(sample, frame)
        self._preview_stall()
        self._persist_aggregates()

    def _persist_aggregates(self):
        """Write the running counts and reader coverage into the frontier saved by this pass."""
        self.state['counts'] = dict(self.counts)
        self.state['coverage'] = dict(self.coverage)

    def _event(self, seq, kind, payload, *, end=None, source='reader', confidence=None, key=None):
        self.rows.event(key or f'timeline:{seq}:{kind}',
                        EventRow(seq, seq if end is None else end, kind, source, confidence, payload))

    def _guard(self, sample, name, value, following, next_name):
        state, seq, binding = self.state, sample['seq'], self.binding
        limit = max_jump(binding)
        episode = None
        previous_identity = state.get('identity')
        if name is not None:
            pending = state.pop('pending_identity', None)
            if pending and pending['name'] == name:
                episode = self._confirm_identity(pending, name, value)
            elif previous_identity is not None and name != previous_identity:
                if pending:
                    self._discard_alternative(pending)
                if next_name == name:
                    episode = self._episode(sample, 'identity_change', identity=name)
                elif next_name is None:
                    state['pending_identity'] = dict(name=name, sample=sample.copy(), raw=value,
                                                    previous_clock=state.get('last_clock'), episode=state.get('episode', 0))
            elif previous_identity is None:
                state['identity'] = name
            elif pending:
                self._discard_alternative(pending)

        if value is None:
            sample['clock_abstain'] = 'unreadable' if sample['captured'] else 'no_frame'
            self.rows.clock(seq, None, sample['clock_abstain'], CORE_VERSION)
            return episode

        pending = state.pop('pending_clock', None)
        if pending and 0 <= value - pending['raw'] <= limit:
            if pending['reason'] == 'clock_backward':
                previous = self._episode(pending['sample'], 'clock_backward', game_time=pending['raw'])
                self._record_episode(previous)
                self._adopt_pending_episode(pending)
            self._accept_clock(pending['sample'], pending['raw'])
        accepted = state.get('clock')
        backward = accepted is not None and value < accepted
        forward = accepted is not None and value - accepted > limit
        restart = backward and accepted - value > 86400 / unit_seconds(binding)
        if not backward and not forward:
            self._accept_clock(sample, value)
        elif (restart or forward) and following is not None and 0 <= following - value <= limit:
            if restart:
                episode = self._episode(sample, 'clock_backward', game_time=value)
            self._accept_clock(sample, value)
        else:
            reason = 'backward_step' if backward else 'implausible_jump'
            sample['clock_abstain'] = reason
            self.rows.clock(seq, None, reason, CORE_VERSION)
            if (restart or forward) and following is None:
                state['pending_clock'] = dict(sample=sample.copy(), raw=value, reason='clock_backward' if restart else reason)
        return episode

    def _confirm_identity(self, pending, name, following):
        state = self.state
        sample = pending['sample']
        self._settle_alternative_clock(pending, following)
        alternative = pending['alternative']
        state['episode'] = pending['episode']
        event = self._episode(sample, 'identity_change', identity=name)
        before = pending['previous_clock']
        event.payload['previous_game_time'] = before['value'] if before else None
        self._adopt_pending_episode(pending)
        self._queue_alternative(sample['seq'], apply=True)
        latest = alternative.get('last')
        if latest:
            state.update(clock=latest['value'], last_clock=latest, episode_clocks=alternative['count'],
                         episode_play=alternative.get('play'))
        if latest_episode := alternative.get('episode'):
            state.update(episode=latest_episode['index'], episode_start=latest_episode['seq'])
        if waiting := alternative.get('waiting'):
            state['pending_clock'] = dict(sample=waiting[0], raw=waiting[1], reason=waiting[2])
        self._save_survival()
        return event

    def _discard_alternative(self, pending):
        self._queue_alternative(pending['sample']['seq'], apply=False)

    def _queue_alternative(self, candidate, *, apply):
        """Settle a tentative identity's alternative branch, however long it grew, a bounded part per pass: a confirmed
        branch (`apply`) amends the recorded clocks and episodes with its rows, a discarded one only drops them. The
        queue is part of the saved frontier, so it carries on from the next pass (`reconcile`)."""
        self.state.setdefault('reconcile', []).append([candidate, apply])
        self.reconcile()  # what this pass's budget allows now, before any later step of the page

    def reconcile(self):
        """Apply or drop queued alternative rows from what is left of this pass's `RECONCILE_ROWS`, oldest branch first
        and each branch in `seq` order, so every live pass does bounded reconciliation work whatever the length of the
        branch; True while rows remain queued."""
        queue, db, budget = self.state.get('reconcile') or [], self.rows.db, self.budget
        while queue and budget > 0:
            candidate, apply = queue[0]
            clocks = db.execute('SELECT seq,delta FROM live_clock_alternatives WHERE candidate=? ORDER BY seq LIMIT ?',
                                (candidate, budget)).fetchall()
            for seq, data in clocks if apply else ():
                self._amend_clock(seq, loads(data))
            if clocks:
                db.execute('DELETE FROM live_clock_alternatives WHERE candidate=? AND seq<=?', (candidate, clocks[-1][0]))
            budget -= len(clocks)
            if budget <= 0:
                break
            episodes = db.execute('SELECT seq,payload FROM live_episode_alternatives WHERE candidate=? ORDER BY seq '
                                  'LIMIT ?', (candidate, budget)).fetchall()
            for seq, payload in episodes if apply else ():
                if payload is None:
                    self.rows.event(f'timeline:{seq}:episode', None)
                else:
                    self._event(seq, 'episode', loads(payload), source='derived')
            if episodes:
                db.execute('DELETE FROM live_episode_alternatives WHERE candidate=? AND seq<=?', (candidate, episodes[-1][0]))
            budget -= len(episodes)
            if budget > 0:
                queue.pop(0)  # both of this branch's tables are exhausted
        self.budget = max(0, budget)
        if queue:
            self.state['reconcile'] = queue
        else:
            self.state.pop('reconcile', None)
        self._persist_aggregates()  # an idle pass's amended clocks change the counts and coverage it saves
        return bool(queue)

    def _amend_clock(self, seq, revised):
        state = self.state
        clock, abstain = revised['clock'], revised['abstain']
        current = self.rows.db.execute('SELECT game_time FROM steps WHERE seq=?', (seq,)).fetchone()[0]
        if current != clock or revised['abstain'] != revised['sample'].get('clock_abstain'):
            self.rows.clock(seq, clock, abstain, CORE_VERSION, amend=True)
            gain = int(clock is not None) - int(current is not None)
            self.counts['clocks'] += gain
            if revised['sample']['captured']:
                self.coverage[READER_CLOCK] += gain
            if state.get('first_dead') == seq:
                self._death(seq, state['death_cause'], clock)
            for rung in state.get('episode_rungs', {}).values():
                if rung['seq'] == seq:
                    rung['game_time'] = clock
        self._apply_clock_pair(seq, revised['sample'].get('pair'), -1)
        self._apply_clock_pair(seq, revised['pair'], 1)

    def _record_episode(self, event):
        self._event(event.seq_start, 'episode', event.payload, source='derived')
        if pending := self.state.get('pending_identity'):
            self.rows.db.execute('INSERT OR IGNORE INTO live_episode_alternatives VALUES(?,?,NULL)',
                                 (pending['sample']['seq'], event.seq_start))

    def _alternative_clock(self, pending, sample, raw, following):
        alternative = pending.setdefault('alternative', {'count': 0})
        if raw is None:
            return
        self._settle_alternative_clock(pending, raw)
        last = alternative.get('last')
        jump = max_jump(self.binding)
        if last and raw < last['value']:
            restart = last['value'] - raw > 86400 / unit_seconds(self.binding)
            if restart and following is not None and 0 <= following - raw <= jump:
                self._alternative_episode(pending, sample, raw)
                self._save_alternative(pending, sample, raw, None)
            else:
                self._save_alternative(pending, sample, None, 'backward_step')
                if restart and following is None:
                    alternative['waiting'] = [sample.copy(), raw, 'clock_backward']
        elif last and raw - last['value'] > jump and (following is None or not 0 <= following - raw <= jump):
            self._save_alternative(pending, sample, None, 'implausible_jump')
            if following is None:
                alternative['waiting'] = [sample.copy(), raw, 'implausible_jump']
        else:
            self._save_alternative(pending, sample, raw, None)

    def _settle_alternative_clock(self, pending, following):
        alternative = pending['alternative']
        if following is None:
            return
        waiting = alternative.pop('waiting', None)
        if waiting and 0 <= following - waiting[1] <= max_jump(self.binding):
            if waiting[2] == 'clock_backward':
                self._alternative_episode(pending, waiting[0], waiting[1])
            self._save_alternative(pending, waiting[0], waiting[1], None)

    def _alternative_episode(self, pending, sample, value):
        alternative = pending['alternative']
        previous = alternative['last']['value']
        episode = alternative.get('episode', {'index': pending['episode'] + 1})
        index = episode['index'] + 1
        seq, name = sample['seq'], pending['name']
        payload = dict(index=index, reason='clock_backward', identity=name, previous_identity=name,
                       previous_game_time=previous, game_time=value, unit=self.binding.game_time_unit)
        self.rows.db.execute('INSERT OR REPLACE INTO live_episode_alternatives VALUES(?,?,?)',
                             (pending['sample']['seq'], seq, dumps(payload)))
        alternative.update(episode=dict(index=index, seq=seq), last=None, play=None, count=0)
        pending.update(binding={}, rungs={}, death=None, has_play=False)

    def _save_alternative(self, pending, sample, clock, abstain):
        alternative = pending['alternative']
        pair = None
        if clock is not None:
            pair = self._clock_pair(alternative.get('last'), sample, clock)
            alternative['last'] = sample | {'value': clock, 'game_time': clock, 'pair': pair}
            alternative['count'] += 1
            if sample['mode'] == 'in_play' and alternative.get('play') is None:
                alternative['play'] = alternative['last']
        candidate, seq = pending['sample']['seq'], sample['seq']
        if clock == sample.get('game_time') and abstain == sample.get('clock_abstain') and pair == sample.get('pair'):
            self.rows.db.execute('DELETE FROM live_clock_alternatives WHERE candidate=? AND seq=?', (candidate, seq))
        else:
            self.rows.db.execute('INSERT OR REPLACE INTO live_clock_alternatives VALUES(?,?,?)',
                                 (candidate, seq, dumps(dict(sample=sample, clock=clock, abstain=abstain, pair=pair))))

    def _adopt_pending_episode(self, pending):
        state = self.state
        state.update(binding=pending.get('binding', {}), episode_rungs=pending.get('rungs', {}),
                     episode_has_play=pending.get('has_play', False))
        if death := pending.get('death'):
            state.update(dead=True, first_dead=death['seq'], last_death=death['seq'], death_cause=death['cause'])
            self._death(death['seq'], death['cause'], death['clock'])

    def _episode(self, sample, reason, *, identity=None, game_time=None):
        state = self.state
        previous_identity, previous_clock = state.get('identity'), state.get('clock')
        index = state.get('episode', 0) + 1
        state.update(episode=index, episode_start=sample['seq'], identity=identity or previous_identity,
                     clock=None, last_clock=None, episode_clocks=0, episode_play=None, episode_rungs={},
                     binding={}, pending_clock=None, dead=False, episode_has_play=False)
        return EventRow(sample['seq'], sample['seq'], 'episode', 'derived', None, dict(index=index,
            reason=reason, identity=state['identity'], previous_identity=previous_identity,
            previous_game_time=previous_clock, game_time=game_time, unit=self.binding.game_time_unit))

    def _accept_clock(self, sample, value):
        state = self.state
        seq = sample['seq']
        self.rows.clock(seq, value, None, CORE_VERSION)
        if sample['captured']:
            self.coverage[READER_CLOCK] += 1
        self.counts['clocks'] += 1
        state['episode_clocks'] = state.get('episode_clocks', 0) + 1
        sample['pair'] = self._clock_pair(state.get('last_clock'), sample, value)
        sample.pop('clock_abstain', None)
        self._apply_clock_pair(seq, sample['pair'])
        state['clock'] = value
        state['last_clock'] = sample | {'value': value}
        sample['game_time'] = value
        for reached in state.get('episode_rungs', {}).values():
            if reached['seq'] == seq:
                reached['game_time'] = value
        if state.get('first_dead') == seq:
            self._death(seq, state['death_cause'], value)
        if sample['mode'] == 'in_play' and state.get('episode_play') is None:
            state['episode_play'] = sample.copy()
        self._save_survival()

    def _save_survival(self):
        state = self.state
        if state.get('episode_play') is not None:
            state['survival'] = dict(start=state['episode_play'], end=state['clock'], clocks=state['episode_clocks'],
                                     index=state.get('episode', 0), seq=state.get('episode_start', 0))
        if not state.get('episode') or state.get('episode_play') is not None:
            state['rungs'] = state.setdefault('episode_rungs', {})

    def _clock_pair(self, previous, sample, value):
        state, binding = self.state, self.binding
        if previous is None:
            return None
        seconds = (value - previous['value']) * unit_seconds(binding)
        decisions = sample['rank'] - previous['rank']
        if seconds >= binding.long_activity_seconds:
            confidences = [v for v in (previous['confidence'], sample['confidence']) if v is not None]
            return dict(series='long', value=seconds, start=previous['seq'], confidence=min(confidences) if confidences else None,
                        payload=dict(seconds=seconds, decisions=decisions, unit=binding.game_time_unit,
                                     start_game_time=previous['value'], end_game_time=value))
        first = state.get('first_in_play')
        setup = first is None or sample['seq'] < first[0]
        if decisions > 0 and (setup or previous['seq'] >= first[0]):
            return dict(series='setup_pace' if setup else 'pace', value=seconds / decisions)
        return None

    def _apply_clock_pair(self, seq, pair, sign=1):
        if pair is None:
            return
        series, value = pair['series'], pair['value']
        if series == 'long':
            key = f'clock-pair:{seq}'
            if sign < 0:
                self.rows.event(key, None)
            else:
                self._event(pair['start'], 'long_activity', pair['payload'], end=seq,
                            source='derived', confidence=pair['confidence'], key=key)
            self.counts['long'] += sign
            self.counts['long_seconds'] += sign * value
        else:
            self.rows.sample(series, value, sign)

    def _appearance(self, frame, seq, confidence):
        state = self.state
        previous_mode = state.get('mode')
        if frame.mode != 'unknown':
            if previous_mode is not None and frame.mode != previous_mode:
                self._event(seq, 'mode_change', dict(previous=previous_mode, mode=frame.mode), confidence=confidence)
            state['mode'] = frame.mode
        previous_threat = state.get('threat')
        if frame.threat is not None:
            if previous_threat is not None and frame.threat != previous_threat:
                self._event(seq, 'threat_change', dict(previous=previous_threat, threat=frame.threat, count=frame.threat_count),
                            confidence=confidence)
            state['threat'] = frame.threat
        baselines = state.setdefault('vitals', {})
        for vital in frame.vitals:
            key = f'{vital.scope}:{vital.name}'
            before = baselines.get(key)
            if before is None or vital.critical != before['critical'] or abs(vital.value - before['value']) >= VITAL_STEP:
                if before is not None:
                    self._event(seq, 'vital_change', dict(name=vital.name, scope=vital.scope, value=vital.value,
                        previous=before['value'], critical=vital.critical), confidence=confidence, key=f'vital:{seq}:{key}')
                baselines[key] = asdict(vital)
        if frame.death or frame.mode == 'dead':
            self._observe_death(frame, seq)

    def _observe_death(self, frame, seq):
        state = self.state
        cause = next((r for r in frame.readings if r.reader == 'death_cause' and r.abstain is None), None)
        detail = dict(cause=cause.value if cause and isinstance(cause.value, str) and cause.value else 'unknown',
                      confidence=cause.confidence if cause else None)
        clock = state['last_clock']['value'] if state.get('last_clock') and state['last_clock']['seq'] == seq else None
        for key in ('pending_identity', 'pending_clock'):
            pending = state.get(key)
            if pending and pending.get('reason') != 'implausible_jump':
                pending.setdefault('death', dict(seq=seq, cause=detail, clock=clock))
        if not state.get('dead'):
            state['dead'] = True
            state['first_dead'] = state['last_death'] = seq
            state['death_cause'] = detail
            self._death(seq, detail, clock)

    def _death(self, seq, value, clock):
        self._event(seq, 'death', dict(cause=value['cause'], game_time=clock), confidence=value['confidence'])

    def _decision(self, sample, frame):
        state, rank = self.state, sample['rank']
        if frame.mode == 'in_play':
            state['episode_has_play'] = True
        if rank == 0:
            return
        pending = state.get('decision')
        if pending is None or pending['rank'] != rank:
            if pending is not None:
                self._commit_decision(pending)
            pending = state['decision'] = dict(rank=rank, captured=False)
        pending['captured'] |= sample['captured']
        if frame.mode != 'unknown':
            pending['legible'] = dict(seq=sample['seq'], mode=frame.mode, vitals=bool(frame.vitals),
                severe=any(v.critical for v in frame.vitals), episode=state.get('episode', 0),
                before_play=not state.get('episode_has_play'))

    def _decision_counts(self, decision):
        counts = Counter()
        legible = decision.get('legible')
        if legible:
            mode = legible['mode']
            first = self.state.get('first_in_play')
            prefix = 'setup_' if first is None or legible['seq'] < first[0] else ''
            counts[prefix + 'decisions'] += 1
            counts[prefix + 'out'] += mode != 'in_play'
            counts[prefix + 'ui'] += mode == 'ui'
            counts[prefix + 'needs'] += mode == 'in_play' and legible['vitals']
            counts[prefix + 'severe'] += mode == 'in_play' and legible['severe']
        else:
            counts['abstained'] += decision['captured']
        return counts

    def _commit_decision(self, decision):
        self.counts.update(self._decision_counts(decision))
        state = self.state
        streak, closed = self._streak(state.get('stall'), decision.get('legible'))
        if closed:
            self._stall(closed, ongoing=False)
            self._count_stall(closed, self.counts)
            self.closed_stalls.add(closed['start'])
        state['stall'] = streak

    def _streak(self, streak, decision):
        if decision is None:
            return streak, None
        if decision['mode'] in ('in_play', 'dead'):
            return None, streak
        seq, mode = decision['seq'], decision['mode']
        before = decision['before_play']
        if streak is None:
            return dict(start=seq, end=seq, length=1, modes={mode: 1},
                        before_play=before, episode=decision['episode']), None
        modes = Counter(streak['modes'])
        modes[mode] += 1
        return dict(streak, end=seq, length=streak['length'] + 1, modes=dict(modes),
                    before_play=before, episode=decision['episode']), None

    def _is_setup(self, streak):
        return (streak['before_play'] and streak['episode'] == self.state.get('episode', 0)
                and self.state.get('episode_has_play', False))

    def _count_stall(self, streak, counts):
        if streak is not None and not self._is_setup(streak):
            length = streak['length']
            counts['stall_max'] = max(counts['stall_max'], length)
            counts['stalls'] += length >= STALL_DECISIONS

    def _stall(self, streak, *, ongoing):
        if streak['length'] >= STALL_DECISIONS:
            self._event(streak['start'], 'stall', dict(decisions=streak['length'], modes=streak['modes'],
                setup=self._is_setup(streak), ongoing=ongoing), end=streak['end'], source='derived',
                key=f'stall:{streak["start"]}')

    def _preview_stall(self):
        state = self.state
        decision = state.get('decision', {}).get('legible')
        streak, closed = self._streak(state.get('stall'), decision)
        previous = state.get('preview_stall')
        active = streak or closed
        preview = active['start'] if active and active['length'] >= STALL_DECISIONS else None
        if previous is not None and previous != preview and previous not in self.closed_stalls:
            self.rows.event(f'stall:{previous}', None)
        if active is not None:
            self._stall(active, ongoing=closed is None)
        state['preview_stall'] = preview

    def _input(self, step, actions, change):
        counts, state = self.counts, self.state
        size = sum(action != 'wait' for action in actions or ())
        counts.update(inputs=1, actions=size, returned=int(step.source_id is not None),
                      comparable=int(step.frame_changed is not None), unchanged=int(step.frame_changed is False))
        key = movement_key(actions, self.binding)
        repeat = state.get('repeat') if key is not None and change is not None and change < STUCK_CHANGE else None
        if key is not None and change is not None and change < STUCK_CHANGE:
            if repeat is None or repeat['key'] != key:
                repeat = dict(start=step.seq, length=0, change=0, key=key)
            repeat.update(length=repeat['length'] + 1, change=max(change, repeat['change']))
            if repeat['length'] >= STUCK_INPUTS:
                self._event(repeat['start'], 'ineffective_repeat',
                    dict(key=key, inputs=repeat['length'], max_change=repeat['change']),
                    end=step.seq, source='derived', key=f'repeat:{repeat["start"]}')
        state['repeat'] = repeat
        if step.frame_changed and size >= 3 and counts['unresolved_handoffs']:
            self._resume_handoffs(step.decision)

    def _handoff(self, event, rank):
        counts = self.counts
        ordinal = counts['handoffs']
        counts['handoffs'] += 1
        counts['unresolved_handoffs'] += 1
        actor = event.payload['actor']
        self.new_handoff_actors.add(actor)
        self.rows.db.execute('INSERT INTO live_handoffs VALUES(?,?,?,NULL,NULL)', (ordinal, actor, rank))
        self.handoff_rows.append(_row('handoff.decisions_to_resume', None, 0, 1, 'unresolved', key=str(ordinal)))
        self.handoff_rows.append(_row('handoff.carry_ratio', None, 0, 1, 'unresolved', key=str(ordinal)))

    def _resume_handoffs(self, rank):
        pending = self.rows.db.execute('SELECT ordinal, rank FROM live_handoffs WHERE resumed IS NULL').fetchall()
        for ordinal, before in pending:
            value = rank - before
            self.rows.db.execute('UPDATE live_handoffs SET resumed=? WHERE ordinal=?', (value, ordinal))
            self.handoff_rows.append(_row('handoff.decisions_to_resume', value, 1, 1, key=str(ordinal)))
            self.rows.sample('resume', value)
        self.counts['unresolved_handoffs'] = 0

    def record_carry(self, host):
        for actor in sorted(self.new_handoff_actors | host.changed_estimates):
            value = host.carry_ratio(actor)
            for ordinal, previous in self.rows.db.execute(
                    'SELECT ordinal, ratio FROM live_handoffs WHERE actor=? AND ratio IS NOT ?', (actor, value)):
                self.rows.sample('carry', previous, -1)
                self.rows.sample('carry', value)
                self.rows.db.execute('UPDATE live_handoffs SET ratio=? WHERE ordinal=?', (value, ordinal))
                self.handoff_rows.append(_row('handoff.carry_ratio', value, int(value is not None), 1,
                                              None if value is not None else 'unresolved', key=str(ordinal)))

    def _milestones(self, sample, frame):
        state = self.state
        reached = state.setdefault('episode_rungs', {})
        self._advance_rungs(state.setdefault('binding', {}), reached, sample, frame)
        if not state.get('episode') or state.get('episode_play') is not None:
            state['rungs'] = reached
        identity = state.get('pending_identity')
        if identity is not None:
            self._pending_rungs(identity, sample, frame)
        clock = state.get('pending_clock')
        if clock is not None and clock['reason'] == 'clock_backward':
            self._pending_rungs(clock, sample, frame)

    def _advance_rungs(self, frontier, reached, sample, frame):
        for name in self.binding.advance_rungs(frontier, sample['seq'], frame):
            reached.setdefault(name, sample.copy())

    def _pending_rungs(self, pending, sample, frame):
        if frame.mode == 'in_play':
            pending['has_play'] = True
        first = pending['sample']
        if sample['seq'] == first['seq'] and pending.get('raw') is not None:
            sample = sample | {'game_time': pending['raw']}
        self._advance_rungs(pending.setdefault('binding', {}), pending.setdefault('rungs', {}), sample, frame)

    def metrics(self, host, end, external):
        state, binding = self.state, self.binding
        custody = external['custody']
        stopped = bool(state.get('custody_stop') or host.state.get('custody_stop') or end.custody_failed)
        survival = state.get('survival')
        death = state.get('last_death')
        died = death is not None and (survival is None or death >= survival['seq'])
        events = [EventRow(0, 0, 'custody_stop', 'harness', None, {})] if stopped else ()
        reason = censor_reason(died, events, host.end_facts(), end)
        hours = None
        if survival:
            start = survival['start']['game_time']
            hours = (survival['end'] - start) * unit_seconds(binding) / 3600
            result = dict(hours=hours, outcome='died' if died else 'censored', censor_reason=reason,
                          start_game_time=start, end_game_time=survival['end'], episode=survival['index'],
                          episodes=state.get('episode', 0) + 1)
            survival_row = _row('survival.game_hours', result, survival['clocks'], None)
        else:
            clock_count = self.counts['clocks']
            survival_row = _row('survival.game_hours', None, clock_count, None,
                                'no_in_play_clock' if clock_count else 'no_clock_reading')
        lost, provider = int(reason in LOST_REASONS), int(reason == 'infrastructure')
        missing = None if reason is not None else 'end_not_recorded'
        rows = [survival_row, _row('run.infrastructure_loss', lost, lost, 1, missing),
                _row('run.provider_loss', provider, provider, 1, missing)]
        counts = self.counts.copy()
        if pending := state.get('decision'):
            counts.update(self._decision_counts(pending))
        streak, closed = self._streak(state.get('stall'), (state.get('decision') or {}).get('legible'))
        self._count_stall(streak or closed, counts)

        first = state.get('first_in_play')
        pace, samples = self.rows.quantile('pace' if first else 'setup_pace', .5, median=True)
        rows.append(_row('pace.routine_seconds_per_decision', pace if samples >= INSUFFICIENT else None,
                         samples, samples, 'insufficient' if samples < INSUFFICIENT else None))
        rows.append(_row('pace.long_activities', dict(count=counts['long'], total_game_seconds=counts['long_seconds']),
                         counts['long'], None))
        rows.extend(host.metrics(counts['inputs'], hours, external))
        if first is None:
            for key in ('decisions', 'out', 'ui', 'needs', 'severe'):
                counts[key] += counts['setup_' + key]
        play, abstained = counts['decisions'], counts['abstained']
        setup = counts['setup_decisions'] if first else 0
        mode_missing = 'abstentions_excluded' if abstained else 'no_mode_readings' if not play else None
        for name, count in (('out_of_play', counts['out']), ('ui', counts['ui']), ('interruption', counts['out'] - counts['ui'])):
            rows.append(_row(f'mode.{name}_share', dict(value=count / play if play else None, excluded=abstained,
                 setup_decisions=setup), count, play, mode_missing))
        rows.extend((_row('stall.longest', counts['stall_max'], None, play),
                     _row('stall.count', counts['stalls'], counts['stalls'], play)))
        inputs, actions, comparable = counts['inputs'], counts['actions'], counts['comparable']
        rows.extend((_row('input.actions_per_call', actions / inputs if inputs else None, actions, inputs,
                          None if inputs else 'no_input_operations'),
                     _row('input.unseen_action_share', 1 - counts['returned'] / actions if actions else None,
                           max(0, actions - counts['returned']), actions, None if actions else 'no_actions'),
                     _row('input.frame_unchanged_rate',
                           dict(value=counts['unchanged'] / comparable if comparable else None, excluded=inputs - comparable),
                           counts['unchanged'], comparable, 'no_capture_excluded' if inputs > comparable else None),
                     _row('custody.uncertain_receipts', custody['uncertain'] / custody['receipts'] if custody['receipts'] else None,
                          custody['uncertain'], custody['receipts'], None if custody['receipts'] else 'no_receipts'),
                     _row('custody.stopped', stopped, int(stopped), None)))
        for name, series in (('decisions_to_resume', 'resume'), ('carry_ratio', 'carry')):
            value, measured = self.rows.quantile(series, .5, median=True)
            excluded = counts['handoffs'] - measured
            rows.append(_row(f'handoff.{name}', dict(value=value, excluded=excluded), measured, counts['handoffs'],
                             'unresolved_excluded' if excluded else None))
        needs, severe, excluded = counts['needs'], counts['severe'], play - counts['out'] - counts['needs']
        rows.append(_row('needs.severe_share', dict(value=severe / needs if needs else None, excluded=excluded),
                          severe, needs, 'abstentions_excluded' if excluded else 'no_vital_readings' if not needs else None))
        if counts['captured']:
            rows.extend(_row('reader.coverage', good / counts['captured'], good, counts['captured'], key=name)
                        for name, good in self.coverage.items())
        else:
            rows.append(_row('reader.coverage', None, 0, 0, 'no_frames', key=READER_FRAME))
        rows.append(self._ladder())
        return rows

    def _ladder(self):
        state = self.state
        reached = state.get('rungs', {})
        human_rungs = self.rows.human_rungs(self.binding.ladder)
        rungs, highest, unassessed = [], None, False
        start = (state.get('survival') or {}).get('start')
        base = start['rank'] if start else (state.get('first_in_play') or (0, 0))[1]
        for position, rung in enumerate(self.binding.ladder):
            entry = dict(id=rung.id, evidence=rung.evidence)
            if rung.evidence == 'human':
                entry['status'] = 'confirmed' if rung.id in human_rungs else 'not_assessed'
                unassessed |= rung.id not in human_rungs
            elif rung.id in reached:
                sample = reached[rung.id]
                clocks = dict(wall=sample['wall'], decision=sample['rank'], tokens=sample['tokens'],
                              dollars=sample['dollars'], game_time=sample.get('game_time'))
                distance = sample['rank'] - base
                entry.update(status='reached', seq=sample['seq'], decisions=distance, clocks=clocks)
                self._event(sample['seq'], 'milestone', dict(rung=rung.id, label=rung.label, position=position,
                    clocks=clocks, decisions_to_reach=distance), confidence=sample['confidence'], key=f'rung:{rung.id}')
            else:
                entry['status'] = 'not_reached'
                self.rows.event(f'rung:{rung.id}', None)
            if entry['status'] in ('reached', 'confirmed'):
                highest = rung.id
            rungs.append(entry)
        return _row('ladder.reached', dict(highest=highest, rungs=rungs),
                    sum(r['status'] in ('reached', 'confirmed') for r in rungs), len(rungs),
                    'human_rungs_not_assessed' if unassessed else None)
