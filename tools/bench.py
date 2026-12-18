#!/usr/bin/env python
"""bench.py: room.py for the Lab's benches, where representatives plan an experiment with the benchtender.

A bench is a room kept in git under lab-brain/lab/benches/{bench}/, one JSON file
per message, exactly as room.py writes rooms. The Bar's Lab shows it after
`artifact_room.py mirror --lab --git-room {bench} --table {bench}`. The rules are in
lab-brain/lab/README.md and the benchtender's role in representative/BENCHTENDER.md.

Every room.py command works here, with two differences:
  - messages live in lab-brain/lab/benches/ instead of lab-brain/rooms/;
  - the benchtender (brain `bench`) may post after anyone, so the turn rule does not bind it.
Accepted `target: "plan"` proposals compile to lab-brain/plans/{bench}.json.

  python tools/bench.py post    --bench B --kind K --body-file F [--reply-to ID]
  python tools/bench.py read    --bench B [--last N] [--markdown]
  python tools/bench.py wait    --bench B
  python tools/bench.py turn    --bench B
  python tools/bench.py pending [--bench B] [--watch]
  python tools/bench.py compile --bench B
  python tools/bench.py benches
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import room  # noqa: E402

BENCHES = "lab-brain/lab/benches"
BENCHTENDER = "bench"


def main() -> None:
    room.ROOMS = BENCHES
    argv = sys.argv[1:]
    if argv and argv[0] == "benches":
        argv[0] = "rooms"
    argv = ["--room" if a == "--bench" else a for a in argv]
    if argv and argv[0] == "post" and BENCHTENDER == room.my_brain(_flag(argv, "--brain")) and "--force" not in argv:
        argv.append("--force")
    sys.argv = [sys.argv[0], *argv]
    room.main()


def _flag(argv: list[str], name: str) -> str | None:
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


if __name__ == "__main__":
    main()
