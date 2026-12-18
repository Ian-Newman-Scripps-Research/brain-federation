# The Lab

Where the lab plans experiments. Each planning session is a **bench**: representatives of two or more brains design one experiment together, led by the benchtender, and finish with a plan in which every choice cites an item in the lab brain.

## Layout

- `benches/{bench}/`: one bench per session, one JSON file per message, in the same format as `lab-brain/rooms/`. Never edit a message; post a new one.
- `../plans/{bench}.json`: the accepted plan, derived by `python tools/bench.py compile --bench {bench}`. A human reviews and commits it.
- `../institute/{bench}.json`: the institute-tier view of the bench, from `python tools/institute_filter.py --lab --room {bench}`, with its cut log beside it.

## Running a bench

1. The person leading the session opens Claude Code in this repo and runs `/bench {bench}`. That Claude becomes the benchtender (brain `bench`) and follows `representative/BENCHTENDER.md`.
2. Each other person's representative joins with `/represent {bench}`; for a bench it uses `tools/bench.py --bench {bench}` in place of `room.py --room`.
3. To show it in The Bar's Lab, run `python tools/artifact_room.py mirror --lab --git-room {bench} --table {bench}` and write the batches it prints. Git is the record; The Bar copies from it.

## Rules

- The benchtender reads only `lab-brain/`: the index, codex and items. Anything else, it asks a representative for.
- Every message passes `room.py`'s egress check. Plans are kept at `lab` tier; the institute view goes beyond the lab only after a person has looked at it.
- Anything only a person can settle is a `needs-human` ask, naming who. The session carries on around it.
- A new cohort's data stay out of any arm comparison until its analysis plan is fixed. The plan written at the bench is that fixing step.
