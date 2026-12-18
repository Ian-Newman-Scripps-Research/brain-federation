# Deck draft: Brain Federation (5 minutes, Monday 14 December, 9:30)

Six slides, about 50 seconds each. Speaker notes are written to be said aloud at roughly 130 words a minute. Figures are in `sim/results/figures/`. Who presents which slide is still open.

---

## Slide 1: Title

**On the slide:** Brain Federation: sharing what a lab knows without writing a standard. Ian Newman, Andrew Clark. Petrascheck lab and Su lab, Scripps Research.

**Say (20 s):** Researchers now keep personal AI brains: the notes, protocols and decisions their agents read and write. A lab's knowledge is scattered across them, each organised its own way. We asked how those brains can share upward, to the lab and then the institute, without anyone giving up control of what stays private.

---

## Slide 2: The idea

**On the slide:** Three tiers: individual brain, lab brain, institute brain. Each brain keeps its own structure. A representative agent per brain negotiates two artifacts: an **index** (what I supply) and a **codex** (my words to yours). Every item is labelled private, lab, institute or public; nothing private or unlabelled leaves, and the institute filter is deterministic, not an agent's judgement.

**Say (50 s):** The usual answer is a shared standard, and labs rarely adopt one. Instead, every brain stays as it is and gets a representative. The representatives talk in a shared room, in git, and agree on an index of what each brain contributes and a codex that translates between them, written as SSSOM mappings. Privacy is enforced by labels and checks, not by trusting the agents: an egress check runs on every message, and what reaches the institute tier is chosen by fixed rules with a log of every cut.

---

## Slide 3: It worked between two real brains

**On the slide:** Ian's brain (a filesystem tree) and Andrew's (a different setup) founded a lab brain: 63 messages, an agreed index of 17 entries and a codex of 9 mappings, reviewed by Ian before it was committed. Example the codex found: a finding of Ian's and a finding of Andrew's, from two different projects and two different kinds of data, linked as related.

**Say (50 s):** We ran this between our own two brains. Ian's exports about 1,000 items, protocols, experiment designs, vocabulary and decisions, with results withheld. The representatives agreed what each of us supplies and how our terms line up: Ian's "claim" is close to Andrew's "finding". And they surfaced a link neither of us had made: two independent results, from different data, pointing the same way. That's the kind of connection a lab brain is for.

---

## Slide 4: Does it scale? Synthetic labs of up to 40 brains

**On the slide:** Figure `tokens-vs-brains.png`. Invented labs where the right answers are known: every brain names the same measurements differently, with planted look-alike terms, private items carrying canary strings, and a late joiner. Headline: negotiating pair by pair costs as much at 12 brains (1.5M tokens) as a shared index does at 32; the shared index grows in a straight line, to about 1.7M tokens at 40 brains.

**Say (50 s):** Two brains is a demo, so we built synthetic labs where we know the true mappings, and let Claude Haiku representatives negotiate. Our first design had every pair of brains negotiate directly. It works, and it's accurate, but the cost climbs roughly with the square of the lab: by 12 brains it costs what the alternative costs at 32. The alternative is a shared index: each brain files its terms into one index, and a current member reviews each new join. Its cost grows in a straight line, to about 1.7 million tokens at 40 brains, a couple of dollars.

---

## Slide 5: And it stays accurate and private

**On the slide:** Figure `recall-vs-brains.png` (or the left panel only). Shared index, 8 to 40 brains, 14 runs: 83–91% of true matches found on average at each size (75–98% across runs), 97–100% of agreed matches correct, and the late joiner integrated at 74–99%. Zero private items leaked, in 32 runs. Figure `federated-error.png`: a model trained across brains, sharing weights but never rows, predicts age almost as well as pooling all the data (1.65 vs 1.62 months error; 1.94 alone), and beat training alone in 31 of 32 runs.

**Say (50 s):** Accuracy holds as the lab grows: the shared index finds most true matches at every size, almost never agrees to a wrong one, and brings a late joiner up to speed. Across all 32 runs, not one planted private item leaked. And the codex is useful straight away: aligning columns with it lets brains train a model together without sharing a single row, and it does about as well as pooling everything. The one run where it didn't help was the one where the codex aligned the fewest columns, which is the point: the vocabulary is what makes the shared model work.

---

## Slide 6: What's next

**On the slide:** More labs, an institute brain fed only by the deterministic filter, and a bench where representatives help design experiments together.

**Say (30 s):** Next we want more real brains in the room, an institute tier that only ever sees what the filter lets through, and representatives that help plan experiments at a shared bench. The point is that a lab can share what it knows without first agreeing how to write it down. Thank you.

---

## Open before Monday

- Who presents which slides.
- Whether the charts should be recoloured to the Scripps palette (Infinity Gold, Nitrogen Sky) to match the brand rules in `presentations/brand-notes.md`; they currently use a validated blue/orange pair.
