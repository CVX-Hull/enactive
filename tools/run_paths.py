"""Run directories, their actor directories and the evaluator's game clock, shared by the offline replay tools."""
from __future__ import annotations

from bisect import bisect_right
from pathlib import Path

from harness.evaluation.core.records import open_readonly, read_steps
from harness.watch_terminal import list_actor_dirs


def run_dirs(paths: list[Path]) -> list[Path]:
    """Run directories (each holds `actors/`), or the run directories among a directory's children, in the order
    given and then by name."""
    found = []
    for path in paths:
        if (path / 'actors').is_dir():
            found.append(path)
        elif path.is_dir():
            found.extend(sorted(child for child in path.iterdir() if (child / 'actors').is_dir()))
        else:
            raise ValueError(f'{path}: not a run directory or a directory of run directories')
    if not found:
        raise ValueError('No run directory selected')
    return found


def actor_directories(run: Path, archived: bool) -> list[Path]:
    """The run's actor directories that hold a host trace, in admission order: numeric `actor-<N>` order for a
    current run, sorted names for a sealed historical one."""
    if archived:
        names = sorted(p.name for p in (run / 'actors').iterdir())
    else:
        names = list_actor_dirs(run)
    return [run / 'actors' / name for name in names if (run / 'actors' / name / 'host.jsonl').is_file()]


def game_clock(root: Path | None):
    """Map a wall time to the evaluator's game time at the last step at or before it, over every record in `root`."""
    steps = []
    for record in sorted(root.glob('*/*.sqlite3')) if root else ():
        connection = open_readonly(record)
        try:
            steps.extend((step.wall, step.game_time) for step in read_steps(connection) if step.game_time is not None)
        finally:
            connection.close()
    steps.sort()
    walls = [wall for wall, _ in steps]

    def at(wall: float | None) -> int | None:
        position = bisect_right(walls, wall) - 1 if wall is not None else -1
        return steps[position][1] if position >= 0 else None
    return at
