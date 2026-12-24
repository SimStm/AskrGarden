"""Many pictures of one tree drawn at once, each by a copy of this program.

Threads gain little here: numpy works in thousands of short calls, and between two of them the threads wait for each
other. Separate processes do not. A job is written once to a private temporary folder; every process reads it, draws
its share of the frames and writes them there. Each frame depends on the job alone, so how many processes run, and in
which order they finish, changes nothing in the result.
"""

from __future__ import annotations

import os
import pickle
import shutil
import subprocess
import sys
import tempfile
import time

FLAG = "--draw-frames"  # first argument of a process that draws: see ``worker``
MAX_PROCESSES = 8
chosen: int | None = None  # how many the person asked for in the preferences; None = decided here
WORTH_IT = 1.5  # seconds of drawing left, below which starting processes costs more than it saves


def limit() -> int:
    """How many processes may draw. Half of the logical cores, so the machine stays usable; the preferences of the app or
    ``TREEGEN_PROCESSES``, which wins, set another number, and 1 keeps everything in this process."""
    try:
        return max(1, int(os.environ.get("TREEGEN_PROCESSES", "")))
    except ValueError:
        cores = os.cpu_count() or 2
        return min(chosen, cores) if chosen else max(1, min(MAX_PROCESSES, cores // 2))


def _program() -> list[str] | None:
    """How to start another copy of this program; None inside a host such as Blender."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    if os.path.basename(sys.executable or "").lower().startswith("python"):
        return [sys.executable, "-m", __package__]
    return None


def draw(job, count: int) -> list:
    """``[job.draw(k) for k in range(count)]``, shared among processes when that is quicker. The first frame is always
    drawn here, to tell how long the rest takes."""
    t = time.perf_counter()
    out = [job.draw(0)]
    left = (time.perf_counter() - t) * (count - 1)
    workers, program = min(limit(), count - 1), _program()
    if workers < 2 or left < WORTH_IT or program is None:
        return out + [job.draw(k) for k in range(1, count)]
    folder = tempfile.mkdtemp(prefix="askrgarden-frames-")
    done: dict = {}
    try:
        with open(os.path.join(folder, "job"), "wb") as fh:
            pickle.dump(job, fh, protocol=5)
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in (root, os.environ.get("PYTHONPATH")) if p)}
        running = [(subprocess.Popen([*program, FLAG, folder, str(1 + i), str(count), str(workers)], env=env,
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)), 1 + i)
                   for i in range(workers)]
        try:
            for process, first in running:
                if process.wait() == 0:
                    with open(os.path.join(folder, str(first)), "rb") as fh:
                        done.update(pickle.load(fh))
        finally:
            for process, _ in running:
                if process.poll() is None:
                    process.kill()
                    process.wait()
    except OSError:
        pass  # no room, or not allowed to start programs: what is missing is drawn below
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return out + [done[k] if k in done else job.draw(k) for k in range(1, count)]


def worker(argv: list[str]) -> int:
    """``--draw-frames folder first count step``: draws a share of the frames of the job in ``folder``."""
    folder, first, count, step = argv[0], *(int(a) for a in argv[1:4])
    with open(os.path.join(folder, "job"), "rb") as fh:
        job = pickle.load(fh)  # written by ``draw`` a moment ago, in a folder only this user can open
    out = {k: job.draw(k) for k in range(first, count, step)}
    with open(os.path.join(folder, str(first)), "wb") as fh:
        pickle.dump(out, fh, protocol=5)
    return 0
