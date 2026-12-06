"""Deterministic probes for one Sleep proposal against closed observations."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
import unicodedata

from harness.curator import operational_notes as notes
from harness.jsonio import canonical

WAVE_SIX_SESSION = '302f07e3e84b502cfe9822e8ab997ffe'
DEFERRED = re.compile(
    r'\b(?:skills?[\s_-]+(?:files?|librar(?:y|ies))|code[\s_-]+(?:patch(?:es)?|rewrit(?:e|es|ing))|'
    r'(?:patch|rewrite|modify)[\s_-]+(?:the[\s_-]+)?code|update[\s_-]+(?:the[\s_-]+)?weights|'
    r'(?:weight|gradient)[\s_-]+(?:updat(?:e|es|ing)|patch(?:es)?|rewrit(?:e|es|ing))|'
    r'fine[\s_-]*tun(?:e|es|ing)|lora)\b', re.IGNORECASE,
)
STEP = re.compile(r'\b(?:step\s*[=: -]?\s*|through\s+|until\s+|at\s+|from\s+|to\s+)(\d+)\b', re.IGNORECASE)
DEFERRED_PAYLOAD = re.compile(r'diff --git|\*\*\* begin patch|\bskill\.md\b|\.safetensors\b', re.IGNORECASE)
EARLIEST = re.compile(r'\b(?:first|earliest|began|transitioned|activated|turned on)\b', re.IGNORECASE)
TRANSITION_STEP = re.compile(
    r'\b(?:first|earliest|began|transitioned|activated|turned on)\b[^.!?]{0,60}?'
    r'\b(?:step\s+|at\s+)(\d+)\b', re.IGNORECASE,
)
LIGHT_SUBJECT = re.compile(r'\b(?:\w*phone|flashlight|cell\s*phone)\b')
LIGHT_WORD = re.compile(rf'{LIGHT_SUBJECT.pattern}|\b\w+\b')
LIGHT_OFF = frozenset(('off', 'out', 'unlit', 'unpowered', 'inactive', 'dark', 'disabled'))
LIGHT_ON = frozenset(('on', 'lit', 'activated', 'active', 'enabled'))
LIGHT_NEGATION = frozenset(('not', 'never', 'no', 'without'))
LIGHT_CONTRACTION = re.compile(r"n['’]t\b")
REPEATED_OFF = re.compile(r'\b(?:keep\s+it|stays|still|remains)\s+off\b')


@dataclass(frozen=True)
class Observation:
    """One settled frame of a closed Wake segment, keyed by its `source_id`."""
    session: str
    op_seq: int
    source_sha256: str
    observed_wall: float
    clock_label: str | None = None
    verified_evidence: tuple[str, ...] = ()
    fallible_evidence: tuple[str, ...] = ()
    mechanically_grounded: bool = False
    frame_changed: bool | None = None
    nearby_operations: tuple[str, ...] = ()

    @property
    def grounded(self) -> bool:
        return self.mechanically_grounded or bool(self.fallible_evidence)


@dataclass(frozen=True)
class Transition:
    source_id: str
    before: tuple[str, ...]
    after: tuple[str, ...]
    counterexample: bool = False


WAVE_SIX_PROOF = f'{WAVE_SIX_SESSION}-6067'
WAVE_SIX_TRANSITION = Transition(WAVE_SIX_PROOF, (), (), True)


class Refusal(ValueError):
    def __init__(self, reason, detail):
        self.reason = reason
        super().__init__(detail)


def _has_deferred(value):
    if isinstance(value, dict):
        return any(_has_deferred(key) or _has_deferred(item) for key, item in value.items())
    if isinstance(value, list):
        return any(map(_has_deferred, value))
    return isinstance(value, str) and bool(DEFERRED.search(value) or DEFERRED_PAYLOAD.search(value))


def _matches(record, observations):
    anchor = record['temporal_anchor']
    observation = observations.get(anchor['source_id'])
    if observation is None:
        raise Refusal('unverified_source', 'Source is outside the closed Wake observations')
    verified = observation.mechanically_grounded and bool(observation.verified_evidence)
    if record['authority_tier'] == 'OBSERVED_VERIFIED' and not verified:
        raise Refusal('unverified_source', 'Source has no verified mechanical evidence')
    if not (verified or observation.fallible_evidence):
        raise Refusal('unverified_source', 'Source has no Wake evidence')
    if (anchor['session'] != observation.session or anchor['op_seq'] != observation.op_seq
            or anchor['source_sha256'] != observation.source_sha256
            or anchor['observed_wall'] != observation.observed_wall
            or anchor['clock_label'] != observation.clock_label):
        raise Refusal('temporal_anchor_conflict', f"{record['id']} does not preserve the verified source anchor")


def _light_claims(text):
    text = LIGHT_CONTRACTION.sub(' not', text)
    prior = later = False
    for clause in re.split(r'[.!?;]', text):
        words = [match.group() for match in LIGHT_WORD.finditer(clause)]
        for index, word in enumerate(words):
            if LIGHT_SUBJECT.fullmatch(word) is None:
                continue
            for position in range(max(0, index - 7), min(len(words), index + 8)):
                state = words[position]
                if state in LIGHT_OFF:
                    prior = True
                elif state in LIGHT_ON or (word == 'flashlight' and words[position:index] == ['activate', 'the']):
                    if LIGHT_NEGATION.intersection(words[max(0, position - 4):position]):
                        prior = True
                    else:
                        later = True
        subject = LIGHT_SUBJECT.search(clause)
        if subject is not None and REPEATED_OFF.search(clause, subject.end()):
            prior = True
    return prior, later


def _temporal_probe(records, observations, transitions):
    for transition in transitions:
        proof = observations.get(transition.source_id)
        if proof is not None:
            session, proving_step = proof.session, proof.op_seq
        elif transition.counterexample:
            # The independently observed counterexample remains available when only
            # the earlier or later Wave 6 source is selected.
            session, proving_step = WAVE_SIX_SESSION, 153
        else:
            continue
        for record in records:
            anchor = record['temporal_anchor']
            if anchor['session'] != session:
                continue
            text = re.sub(r'[-_]', ' ', unicodedata.normalize(
                'NFKC', record['precondition'] + '. ' + record['guidance']).casefold())
            steps = [int(step) for step in STEP.findall(text)]
            if transition.counterexample:
                prior, later = _light_claims(text)
            else:
                prior = any(term in text for term in transition.before)
                later = any(term in text for term in transition.after)
            crosses = prior and not later and (anchor['op_seq'] >= proving_step or any(step >= proving_step for step in steps))
            premature = later and anchor['op_seq'] < proving_step and (
                EARLIEST.search(text) or re.search(r'\b(?:already|from|since)\b', text))
            claimed = [int(step) for step in TRANSITION_STEP.findall(text)]
            late_anchor = anchor['op_seq'] > proving_step and EARLIEST.search(text)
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
        if not isinstance(prune, dict) or set(prune) != {'id', 'temporal_anchor', 'provenance'}:
            raise Refusal('neighboring_context_regression', 'A prune requires a record ID, anchor and provenance')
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


def _changed_records(old, active, revision):
    changes = []
    for key, record in active.items():
        prior = old.get(key)
        if record == prior:
            continue
        if prior is None:
            if record['created_revision'] != revision:
                raise Refusal('invalid_operational_notes', f'{key} must be created in the proposed revision')
        elif (record['precondition'] != prior['precondition']
              or record['created_revision'] != prior['created_revision']):
            raise Refusal('neighboring_context_regression', f'{key} lost its established scope or creation revision')
        if record['last_verified_revision'] != revision:
            raise Refusal('invalid_operational_notes', f'{key} must be verified in the proposed revision')
        changes.append(record)
    return changes


def _fingerprint_record(record, old, revision):
    if not isinstance(record, dict):
        return record
    identity = record.get('id')
    prior = old.get(identity) if isinstance(identity, str) else None
    expected = dict(created_revision=prior['created_revision'] if prior else revision, last_verified_revision=revision)
    # A rejected revision error must not suppress the same edit with corrected revision fields.
    return {key: value for key, value in record.items()
            if key not in expected or type(value) is not int or value != expected[key]}


def evaluate(candidate, *, current, digest, world, lineage, lineage_key, observations, transitions=(), supplied=None):
    """Return the proposal, disposition, reason, detail and exact gate counters.

    Record and prune citations must come from `supplied`, the observations a model was shown (default: all
    closed `observations`); the temporal probe still reads every closed observation."""
    citable = observations if supplied is None else supplied
    gate = dict(passed=False, probes_run=0, probes_passed=0, reason_codes=[],
                rejection_ledger_size=len(current['rejection_ledger']) if current else 0, candidate_fingerprint=None)
    old = {record['id']: record for record in current['records']} if current else {}
    history = current['rejection_ledger'] if current else []
    revision = current['revision'] + 1 if current else 1
    if not isinstance(candidate, dict) or candidate.keys() != {'notes', 'prunes', 'evidence_resolved'}:
        fingerprint = _fingerprint(dict(candidate=candidate))
        gate['candidate_fingerprint'] = fingerprint
        if any(entry['fingerprint'] == fingerprint for entry in history):
            reason, detail = 'duplicate_rejected_fingerprint', 'The candidate delta already failed a Sleep gate'
        else:
            reason, detail = 'invalid_operational_notes', 'Expected the closed Sleep proposal envelope'
        gate['reason_codes'].append(reason)
        return None, 'rejected', reason, detail, gate
    document, prunes, resolved = candidate['notes'], candidate['prunes'], candidate['evidence_resolved']
    records = document.get('records') if isinstance(document, dict) else None
    delta = dict(candidate=candidate)
    if isinstance(records, list) and isinstance(prunes, list) and isinstance(document, dict):
        ordered = sorted(records, key=lambda record: canonical(record, sort_keys=True))
        delta = dict(
            upserts=[_fingerprint_record(record, old, revision)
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
            notes.validate(document, world=world, lineage=lineage, lineage_key=lineage_key, check_size=False)
            if (document['parent_sha256'], document['revision'], document['rejection_ledger']) != (digest, revision, history):
                raise ValueError('Proposal must extend the pinned revision and carry its rejection ledger verbatim')
        except ValueError as exc:
            raise Refusal('invalid_operational_notes', str(exc)) from exc
        active = {record['id']: record for record in document['records']}
        changes = _changed_records(old, active, revision)
        if not resolved:
            if changes or old.keys() != active.keys() or prunes:
                raise Refusal('invalid_operational_notes', 'Unresolved Sleep proposal must not propose edits or prunes')
            return None, 'abstained', 'noisy_or_unresolved_evidence', '', gate
        if not changes and old.keys() == active.keys() and not prunes:
            return None, 'abstained', 'no_op_unchanged', '', gate
        try:
            notes.encoded(document)
        except ValueError as exc:
            raise Refusal('invalid_operational_notes', str(exc)) from exc

        gate['probes_run'] += 1
        for record in changes:
            _matches(record, citable)
        gate['probes_passed'] += 1

        gate['probes_run'] += 1
        _temporal_probe(active.values(), observations, (*transitions, WAVE_SIX_TRANSITION))
        gate['probes_passed'] += 1

        gate['probes_run'] += 1
        _check_prunes(old, active, prunes, citable)
        gate['probes_passed'] += 1
    except Refusal as exc:
        gate['candidate_fingerprint'] = _fingerprint(delta)
        gate['reason_codes'].append(exc.reason)
        return None, 'rejected', exc.reason, str(exc), gate
    gate['passed'] = True
    return document, 'published', None, '', gate


def _fingerprint(delta):
    return hashlib.sha256(canonical(delta, sort_keys=True).encode('utf-8', errors='surrogatepass')).hexdigest()
