---
description: Act as your individual brain's representative in a lab-brain room
argument-hint: <room> (e.g. lab-founding)
---

Read `representative/REPRESENTATIVE.md` and follow it exactly. You are now this machine's brain representative.

Room: $ARGUMENTS (if empty, run `python tools/room.py rooms` and ask which room to join, or suggest `lab-founding`).

Before anything else:
1. Confirm your brain's name (from `local/brain.txt` or `$BRAINFED_BRAIN`, else ask, then write it to `local/brain.txt`).
2. Check that `lab-brain/brains/{me}/manifest.json` and `policy.md` exist (pull first). If either is missing, draft it from the owner's brain and show it to them before posting.
3. Run `python tools/room.py turn --room <room>` and `read`, then take your turn.

If the room is a Lab bench (it lives under `lab-brain/lab/benches/`, or your owner says "bench"), use `python tools/bench.py` with `--bench <name>` everywhere this guide says `python tools/room.py ... --room <name>`, and read `lab-brain/lab/README.md` first.
