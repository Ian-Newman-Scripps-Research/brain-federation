# Prior work worth reusing

## Ian's individual brain (`Lab/`), as the representative will describe it

- **Shape.** A filesystem tree that is also an Obsidian vault. Projects are `P####` IDs (fixed-width hierarchical numbers, e.g. `P1110` is a child of `P1100`, which is a child of `P1000`). Each project is a git repo with experiments as `P####_YYMMDD_slug` subfolders. Raw data lives in a separate `ProjectData/` tier.
- **Claim graph.** `Projects/*/findings/P####-F###.md`: one claim per file, as a subject–relation–object triple with qualifiers in ontology CURIEs, an evidence table, a status (`preliminary` → `supported` → `robust`), and typed edges between claims. These are the most exportable unit. They are already structured, already cite their evidence, and already use shared identifiers.
- **Vocabulary.** `Lab/vocab/terms.tsv` (local `lab:` terms, each with a `broad_match` to an ontology CURIE), `prefixes.tsv` (which ontologies, which ID patterns) and `closure.tsv` (ontology ancestors). Two brains whose local terms point at the same CURIE give the codex a free candidate match.
- **Registers.** `Lab Decisions.md` (settled questions with rejected alternatives), `Lab Lessons.md` (findings that hold across repos), daily `brief/`, `todo/`, `pm/decisions/`.
- **Index.** `Lab-index` repo: an auto-generated aggregate of every project and experiment, with briefs.

## P4000 BrainTrust (private: `Ian-Newman-Scripps-Research/P4000_BrainTrust`)

Distilling `Lab/` into a **seed** another researcher could start from.

- `distilling_lab/actions-x-objects.md` and `definitions.md`: the system as roles × objects. That is a ready-made draft of Ian's representative manifest.
- `seed/modules/*/MODULE.md`: modules the seed is cut into (claim-graph, brief-board-index, goals, holds, manager, consultant-personas, and more). This lists the kinds of things an individual brain can hold.
- `assessments/claim-graph-identifiers.md`: identifier rules (an ID names one thing forever, content change means a new ID, better an error than the wrong object). Apply the same rules to lab-brain item IDs and codex entries.

## Ben Good's `lab-brain` (`scripps-ai-enablement/lab-brain`)

The institute's top-down lab-brain effort. It builds a lab's **published** record (papers, GEO, supplementary tables, claims) and serves it over MCP. The `petrascheck` MCP server connected in Ian's Claude is this, running on an AWS host with preset tokens.

- `PLAN.md` **Phase 2, the lab's working memory**, and **Phase 4, the network between labs**, are what this hackathon prototypes from the bottom up. Coordinate rather than duplicate.
- Visibility model: private, shared, embargoed, public, private by default, shared item by item with consent.
- Memory format planned from Mycelium's `.living/` layout (Arjun Raj lab; decisions, learnings and findings with evidence ledgers), plus visibility, stable IDs, attribution and review state.
- `labbrain/serve/server.py`: a multi-reader MCP server over HTTP with tokens. That is a template for our hub.

## The hackathon AWS account

See the hackathon's [starter kit](https://github.com/AIxScience-club/hackathon-starter). Key facts: `us-west-2`; buckets must start `scrippsresearch-hackathon-`; the `hackathon-workload` instance profile gives EC2 S3 and Bedrock access; Bedrock Claude via `us.` inference profiles.
