"""Deterministic probes for one Sleep proposal against closed observations."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re

from harness.curator import operational_notes as notes
from harness.jsonio import canonical

WAVE_SIX_SESSION = '302f07e3e84b502cfe9822e8ab997ffe'
DEFERRED = re.compile(
    r'\b(?:skill[\s_-]+(?:files?|librar(?:y|ies))|code[\s_-]+(?:patch(?:es)?|rewrit(?:e|es|ing))|'
    r'weight[\s_-]+(?:updat(?:e|es|ing)|patch(?:es)?|rewrit(?:e|es|ing)))\b', re.IGNORECASE,
)
STEP = re.compile(r'\b(?:step\s*[=: -]?\s*|through\s+|until\s+|at\s+|from\s+|to\s+)(\d+)\b', re.IGNORECASE)
DEFERRED_PAYLOAD = re.compile(r'diff --git|\*\*\* begin patch|\bskill\.md\b|\.safetensors\b', re.IGNORECASE)
EARLIEST = re.compile(r'\b(?:first|earliest|began|transitioned|activated|turned on)\b', re.IGNORECASE)
TRANSITION_STEP = re.compile(
    r'\b(?:first|earliest|began|transitioned|activated|turned on)\b[^.!?]{0,60}?'
    r'\b(?:step\s+|at\s+)(\d+)\b', re.IGNORECASE,
)


@dataclass(frozen=True)
class Observation:
    session: str
    actors: tuple[str, ...]
    step: int
    observed_wall: float
    clock_label: str | None = None
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class Transition:
    source_id: str
    before: tuple[str, ...]
    after: tuple[str, ...]
    counterexample: bool = False


WAVE_SIX_PROOF = f'{WAVE_SIX_SESSION}-6067'
WAVE_SIX_TRANSITION = Transition(WAVE_SIX_PROOF, ('phone off', 'phone is off', 'flashlight off', 'flashlight is off'),
                                 ('phone on', 'flashlight on', 'activate the flashlight', 'flashlight activated'), True)


class Refusal(ValueError):
    def __init__(self, reason, detail):
        self.reason = reason
        super().__init__(detail)


def _has_deferred(value):
    if isinstance(value, dict):
        return any(DEFERRED.search(key) or _has_deferred(item) for key, item in value.items())
    if isinstance(value, list):
        return any(map(_has_deferred, value))
    return isinstance(value, str) and bool(DEFERRED.search(value) or DEFERRED_PAYLOAD.search(value))


def _matches(record, observations):
    observation = observations.get(record['source_id'])
    if observation is None:
        raise Refusal('unverified_source', f"{record['source_id']} is outside the verified Wake observations")
    anchor = record['temporal_anchor']
    if (anchor['session'] != observation.session or anchor['actor'] not in observation.actors
            or anchor['step'] != observation.step or anchor['observed_wall'] != observation.observed_wall
            or anchor['clock_label'] != observation.clock_label):
        raise Refusal('temporal_anchor_conflict', f"{record['id']} does not preserve the verified source anchor")


def _temporal_probe(records, observations, transitions):
    for transition in transitions:
        proof = observations.get(transition.source_id)
        if proof is not None:
            session, actors, proving_step = proof.session, proof.actors, proof.step
        elif transition.counterexample:
            # The independently observed counterexample remains available when only
            # the earlier or later Wave 6 source is selected.
            session, actors, proving_step = WAVE_SIX_SESSION, ('001',), 153
        else:
            continue
        for record in records:
            anchor = record['temporal_anchor']
            if anchor['session'] != session or anchor['actor'] not in actors:
                continue
            text = re.sub(r'[-_]', ' ', record['precondition'] + ' ' + record['guidance']).lower()
            steps = [int(step) for step in STEP.findall(text)]
            prior = any(term in text for term in transition.before)
            later = any(term in text for term in transition.after) or (
                transition.counterexample and re.search(r'\bflashlight (?:\w+ ){0,2}activated\b', text))
            crosses = prior and not later and (anchor['step'] >= proving_step or any(step >= proving_step for step in steps))
            premature = later and anchor['step'] < proving_step and (
                EARLIEST.search(text) or re.search(r'\b(?:already|from|since)\b', text))
            claimed = [int(step) for step in TRANSITION_STEP.findall(text)]
            late_anchor = anchor['step'] > proving_step and EARLIEST.search(text)
            misordered = (any(left > right == proving_step for left, right in zip(steps, steps[1:]))
                          and re.search(r'\b(?:before|ahead of)\b', text))
            ordered_late = later and (late_anchor or any(step > proving_step for step in claimed) or misordered)
            if crosses or ordered_late or premature:
                reason = 'step_153_counterexample_failed' if transition.counterexample else 'temporal_anchor_conflict'
                raise Refusal(reason, f"{record['id']} conflicts with the covered transition at step {proving_step}")


def _check_prunes(old, active, prunes, observations):
    removed = old.keys() - active.keys()
    explicit = set()
    for prune in prunes:
        if not isinstance(prune, dict) or set(prune) != {'id', 'source_id', 'temporal_anchor', 'provenance'}:
            raise Refusal('neighboring_context_regression', 'A prune requires a record ID, source, anchor and provenance')
        key = prune['id']
        if not isinstance(key, str) or key not in removed or key in explicit:
            raise Refusal('neighboring_context_regression', 'A prune must identify one removed record exactly once')
        try:
            probe = dict(old[key], **prune)
            notes._validate_record(probe, old[key]['last_verified_revision'])
            _matches(probe, observations)
        except (Refusal, ValueError) as exc:
            raise Refusal('neighboring_context_regression', str(exc)) from exc
        explicit.add(key)
    if removed - explicit:
        raise Refusal('neighboring_context_regression', 'Active scoped records disappeared without evidenced pruning')
    for key in old.keys() & active.keys():
        if (old[key]['precondition'] != active[key]['precondition']
                or old[key]['created_revision'] != active[key]['created_revision']
                or old[key]['last_verified_revision'] > active[key]['last_verified_revision']
                or (_substance(old[key]) == _substance(active[key]) and old[key] != active[key])):
            raise Refusal('neighboring_context_regression', f'{key} lost its established scope or revision history')


def _edit_content(record):
    return {key: value for key, value in record.items() if key not in ('created_revision', 'last_verified_revision')}


def _substance(record):
    return {key: value for key, value in _edit_content(record).items() if key != 'provenance'}


def evaluate(candidate, *, current, digest, world, lineage, lineage_key, observations, transitions=()):
    """Return the proposal, disposition, reason, detail and exact gate counters."""
    gate = dict(passed=False, probes_run=0, probes_passed=0, reason_codes=[],
                rejection_ledger_size=len(current['rejection_ledger']) if current else 0, candidate_fingerprint=None)
    old = {record['id']: record for record in current['records']} if current else {}
    history = current['rejection_ledger'] if current else []
    revision = current['revision'] + 1 if current else 1
    document, prunes, resolved = candidate, [], True
    if isinstance(candidate, dict) and 'notes' in candidate and set(candidate) <= {'notes', 'prunes', 'evidence_resolved'}:
        document = candidate['notes']
        prunes = candidate.get('prunes', [])
        resolved = candidate.get('evidence_resolved', True)
    records = document.get('records') if isinstance(document, dict) else None
    delta = dict(candidate=candidate)
    if isinstance(records, list) and isinstance(prunes, list) and isinstance(document, dict):
        ordered = sorted(records, key=lambda record: canonical(record, sort_keys=True))
        delta = dict(
            upserts=[_edit_content(record) if isinstance(record, dict) else record
                     for record in ordered if not isinstance(record, dict)
                     or not isinstance(record.get('id'), str)
                     or record != old.get(record['id'])],
            removed=sorted(old.keys() - {record['id'] for record in records if isinstance(record, dict)
                                         and isinstance(record.get('id'), str)}),
            prunes=sorted(prunes, key=lambda prune: canonical(prune, sort_keys=True)),
            extra={key: value for key, value in document.items() if key not in (
                'schema', 'lineage_key', 'world', 'lineage', 'revision', 'parent_sha256', 'max_tokens',
                'token_count', 'records', 'rejection_ledger')},
        )
    try:
        fingerprint = _fingerprint(delta)
        gate['candidate_fingerprint'] = fingerprint
        if any(entry['fingerprint'] == fingerprint for entry in history):
            raise Refusal('duplicate_rejected_fingerprint', 'The candidate delta already failed a Sleep gate')
        if _has_deferred(candidate):
            raise Refusal('deferred_rsi_mode_refused', 'Sleep accepts only Operational Notes edits')
        if type(resolved) is not bool or not isinstance(prunes, list):
            raise Refusal('invalid_operational_notes', 'Invalid Sleep proposal metadata')
        try:
            notes.validate(document, world=world, lineage=lineage, lineage_key=lineage_key)
            if (document['parent_sha256'], document['revision'], document['rejection_ledger']) != (digest, revision, history):
                raise ValueError('Proposal must extend the pinned revision and carry its rejection ledger verbatim')
        except ValueError as exc:
            raise Refusal('invalid_operational_notes', str(exc)) from exc
        active = {record['id']: record for record in document['records']}
        changes = [record for key, record in active.items() if _substance(record) != _substance(old.get(key, {}))]
        if not resolved:
            return None, 'abstained', 'noisy_or_unresolved_evidence', '', gate
        if not changes and old.keys() == active.keys() and not prunes:
            return None, 'abstained', 'no_op_unchanged', '', gate

        gate['probes_run'] += 1
        for record in changes:
            _matches(record, observations)
        gate['probes_passed'] += 1

        gate['probes_run'] += 1
        _temporal_probe(active.values(), observations, (*transitions, WAVE_SIX_TRANSITION))
        gate['probes_passed'] += 1

        gate['probes_run'] += 1
        _check_prunes(old, active, prunes, observations)
        gate['probes_passed'] += 1
    except Refusal as exc:
        gate['candidate_fingerprint'] = _fingerprint(delta)
        gate['reason_codes'].append(exc.reason)
        return None, 'rejected', exc.reason, str(exc), gate
    gate['passed'] = True
    return document, 'published', None, '', gate


def _fingerprint(delta):
    return hashlib.sha256(canonical(delta, sort_keys=True).encode()).hexdigest()
