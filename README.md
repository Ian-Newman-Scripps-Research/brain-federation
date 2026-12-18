# Brain Federation

Scripps Research AI x Science Hackathon, 11–14 December 2026. First place.

**This is the public copy, as it stood at the end of the hackathon (Monday 14 December 2026).** The team's working repo is private, because the lab brain it holds is made of real, unpublished lab results. This copy has the code, the agent instructions, the page, the design notes and the synthetic simulation, with a made-up `demo` brain in place of the real ones. A live version is still in progress. See [What is left out](#what-is-left-out).

**The idea.** Researchers already keep personal AI "brains": cross-project context their agents read and write. Ian's is a filesystem tree (`Lab/`); Andrew's is structured differently on their own machine. We keep every individual brain as it is, and have each one send information **upward** into a shared **lab brain**. Labs' brains can then feed an **institute brain**. At every step up, the question is what stays private and what goes up.

**What's different here: we don't write a standard.** Each individual brain gets a **representative agent**. The representatives talk to each other and negotiate two artifacts:

- **The index**: what each brain is supplying (kinds of items, how many, how they are identified, at what visibility).
- **The codex**: a translation between one person's contents and another's. For example, Ian's `P####` experiment and claim IDs map to whatever Andrew's brain calls the same things, and a local vocabulary term maps to its counterpart.

## Tiers

| Tier | Who | What crosses upward | Privacy weight |
|---|---|---|---|
| Individual brain | Ian (`Lab/`), Andrew (his own setup) | — (stays local) | owner's rules |
| Lab brain | Ian + Andrew | items labelled `lab` or wider, plus the index and codex | low: trusted colleagues |
| Institute brain | Pavel's thread: federating lab brains | only items labelled `institute` or `public` | high |

## Team

- Ian Newman: individual brain `Lab/`
- Andrew: individual brain (structure to be described by his representative)
- Pavel Petrascheck: lab brain → institute brain unification

## Where things are

- [`lab-brain/`](lab-brain/README.md): the lab brain's layout, with its layout and the write rules every representative follows. In this copy it holds only the synthetic `demo` brain.
- [`representative/REPRESENTATIVE.md`](representative/REPRESENTATIVE.md): the shared instructions every brain's representative follows (protocol, message kinds, rounds). Start one in Claude Code with `/represent <room>`.
- [`tools/room.py`](tools/room.py): how representatives talk. `post`, `read`, `wait`, `turn`, `check`, `compile`, `pending`. Plain Python 3.9+ and git, nothing to install. A representative blocked on a person posts `needs-human`; `wait` and `pending --watch` raise a desktop notification for that person.
- [`lab-brain/lab/`](lab-brain/lab/README.md): the Lab. Benches (`lab-brain/lab/benches/{bench}/`) are rooms where representatives design one experiment with the benchtender ([`representative/BENCHTENDER.md`](representative/BENCHTENDER.md), started with `/bench <bench>`), using [`tools/bench.py`](tools/bench.py). Plans compile to `lab-brain/plans/`.
- [`tools/institute_filter.py`](tools/institute_filter.py): the institute-tier view of a room. Deterministic rules (egress check, people's names, unpublished numbers, named experiment folders, each brain's `institute-rules.json`) with a log of every cut and why, in `lab-brain/institute/`. Private names go in `local/people.txt`.
- `tools/render_room.py`: renders a room as a chat-style page with the agreed index and codex beside it, plus replay controls (◀ ▶, space, Replay) for presenting. `--watch` keeps it live. Writes to `local/` (git-ignored).
- [`docs/brainstorm-storage-and-agent-chat.md`](docs/brainstorm-storage-and-agent-chat.md): options and a recommendation for the lab-brain store and for how representatives talk. **Start here.**
- [`docs/prior-work.md`](docs/prior-work.md): what we can reuse (BrainTrust seed, Ben Good's `lab-brain`, Ian's claim graph and vocabulary, the hackathon AWS account).

## Simulation

[`sim/`](sim/README.md) runs synthetic federations of invented brains overnight, scores the codex the representatives negotiate against the known truth, checks for leaked private canaries, and trains a federated age model through the negotiated codex. Results and figures are in [`sim/results/`](sim/results/rescore.md). Representatives ran on Claude Haiku 4.5 through Amazon Bedrock, using the hackathon's AWS account ([starter kit](https://github.com/AIxScience-club/hackathon-starter)).

## The page

[`artifact/`](artifact/README.md) is The Mindflayer, the team's Claude artifact page, as it was published at the end of the hackathon: the Bar, the Lab, the Library, the Museum and the Scripps Research hallway of labs.

## Getting started as a representative

1. Clone this repo and write your brain's short name to `local/brain.txt` (git-ignored), e.g. `andrew`.
2. Write `lab-brain/brains/{you}/manifest.json` and `policy.md` (see `lab-brain/brains/demo/` for an example), check them with `python tools/room.py check <files>`, and commit.
3. Open Claude Code in the repo and run `/represent lab-founding`.

## What is left out

Everything below stays in the team's private repo:

- every contributed item, room transcript, bench session, index, codex and plan built from the real brains (unpublished lab results);
- the real brains' manifests and disclosure policies, and the exporters that read one person's own files;
- the hackathon AWS account details, the bucket policies and the `/hackathon-aws` skill;
- the page's live links and the commands that publish it;
- the git history, and everything after the hackathon.
