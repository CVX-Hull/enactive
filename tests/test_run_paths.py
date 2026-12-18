"""Run directories, actor directories and the evaluator's game clock shared by the replay tools."""
from pathlib import Path

import pytest

from harness.evaluation.core.records import RecordWriter, StepRow
from tools.run_paths import actor_directories, game_clock, run_dirs

SESSION = 'c' * 32
ACTOR = 'a' * 32


def make_run(path: Path, *actors: str) -> Path:
    for name in actors:
        (path / 'actors' / name).mkdir(parents=True)
        (path / 'actors' / name / 'host.jsonl').write_text('')
    return path


def test_run_dirs_take_runs_directly_or_the_runs_inside_a_directory_in_order(tmp_path):
    first = make_run(tmp_path / 'first', 'actor-1')
    batch = tmp_path / 'batch'
    second, third = make_run(batch / 'b-run', 'actor-1'), make_run(batch / 'a-run', 'actor-1')
    (batch / 'not-a-run').mkdir()
    assert run_dirs([first, batch]) == [first, third, second]


def test_run_dirs_refuse_a_missing_path_and_an_empty_selection(tmp_path):
    with pytest.raises(ValueError, match='not a run directory'):
        run_dirs([tmp_path / 'missing'])
    with pytest.raises(ValueError, match='No run directory selected'):
        run_dirs([tmp_path])


def test_actor_directories_follow_admission_order_for_a_current_run_and_name_order_for_a_sealed_one(tmp_path):
    run = make_run(tmp_path / 'run', 'actor-10', 'actor-2', 'actor-1')
    (run / 'actors' / 'actor-3').mkdir()  # no host trace: left out
    assert [p.name for p in actor_directories(run, archived=False)] == ['actor-1', 'actor-2', 'actor-10']
    assert [p.name for p in actor_directories(run, archived=True)] == ['actor-1', 'actor-10', 'actor-2']


def test_game_clock_reports_the_game_time_of_the_last_step_at_or_before_a_wall_time(tmp_path):
    with RecordWriter.create(tmp_path / 'records' / SESSION / 'record.sqlite3', dict(game_time_unit='seconds')) as writer:
        writer.append_steps([StepRow(1, 'o' * 32, ACTOR, 'input', 100.0, 1, None, None, 500, 'in_play', None, None, None),
                             StepRow(2, 'p' * 32, ACTOR, 'input', 200.0, 2, None, None, 9500, 'in_play', None, None, None)], [])
    clock = game_clock(tmp_path / 'records')
    assert (clock(99.0), clock(100.0), clock(150.0), clock(200.0), clock(None)) == (None, 500, 500, 9500, None)
    assert game_clock(None)(100.0) is None
