# Brainstorm: the lab-brain store, and how representatives talk

First draft, 2026-12-12. Written for Ian, Andrew and Pavel to argue with. Recommendations are marked **Rec**; everything is open.

> **Decided 2026-12-12: the lab brain lives in this private GitHub repo, under `lab-brain/`, not in S3.** S3 turned out to be readable by every hackathon participant, and participants cannot set bucket policies (§ Constraints, 6). A private repo gives exactly the access we want: its collaborators. The bucket layout and envelope below carry over unchanged as folders. The representatives' room is also files in `lab-brain/rooms/`, so the negotiation transcript sits beside what it produced. The merge-conflict problem is handled by the write rules in `lab-brain/README.md`: each brain writes only under its own name, and every file is new, never edited. The S3 analysis below is kept as the reasoning behind the choice.

## Constraints that shape the choice

1. **Both of us read and write it, under our own identities.** Attribution should come for free, not from trusting a `author:` field.
2. **We have not agreed a schema, on purpose.** The representatives negotiate the index and codex, so the store cannot require a schema up front. It must hold heterogeneous items (Ian's markdown and claim files, whatever Andrew's brain emits) plus the negotiation itself.
3. **Private data stays home.** An individual brain is never uploaded wholesale. Only items a representative has released, with a visibility label, cross into the lab brain.
4. **It has to stretch to the institute tier.** Pavel's thread needs per-item visibility and access control that can work across labs, so whatever we pick should not dead-end at "two people sharing a folder".
5. **Two days.** We use what the hackathon AWS account is known to allow: S3 buckets named `scrippsresearch-hackathon-*`, bucket policies granting the account, EC2 in private subnets with EICE, and Bedrock Claude.
6. **Shared accounts are not private by default.** A store on a shared hackathon account has to be assumed readable by other participants, which is one reason the lab brain ended up in a private git repo instead.

## Part 1: where the lab brain lives

| Option | For | Against | Verdict |
|---|---|---|---|
| **A. S3 bucket, append-only objects** (`scrippsresearch-hackathon-labbrain`) | Known to be permitted. A bucket policy grants both of us read and write with our own SSO profiles, and CloudTrail plus object metadata give attribution. Schema-free JSON or markdown objects. Conditional writes (`If-None-Match: *`) make every object immutable once written. Prefix-level policies extend to an institute tier. DuckDB can query JSON and Parquet in S3 directly. | No query engine of its own: needs a derived index. Listing-based reads are slow at scale (not a concern this weekend). | **Rec: system of record** |
| **B. Private GitHub repo as the store** | Zero infrastructure. History, diffs, and PRs as a consent and review step. Both of us already live in git. Humans can read it in a browser. | Two agents writing at once means merge conflicts. Access control is per repo, not per item, which is too coarse for the institute tier. Agents shelling out to `gh` or `git` for every message is clunky. | **Fallback** if AWS access stalls. Also good for the human-ratified codex. |
| **C. DynamoDB** | Natural fit for a message log and item metadata, cheap, serverless, conditional writes. | `Hackathon` role permission unverified. Awkward for large markdown bodies (400 KB item cap). | Candidate for the chat log if permitted |
| **D. RDS Postgres (+ pgvector)** | Real queries, joins, full-text and vector search in one place. | Private subnets mean laptops need a tunnel. Permission unverified. Costs money while idle. Forces a schema early, against constraint 2. | Post-hackathon, if at all |
| **E. SQLite or DuckDB file on EC2, behind an MCP server** | Simple, fast, one process owns writes, so no conflicts. | Single host is a single point of failure, and the data is only as durable as the EBS volume. | **Rec: as the derived index**, rebuilt from A |
| **F. Vector store** (LanceDB on S3, OpenSearch Serverless) | Semantic retrieval across differently-worded brains, which helps the codex. | Embedding models on Bedrock are not in the verified list. OpenSearch is slow to stand up and costly. | Optional, Sunday at the earliest |

**Rec.** **S3 as the append-only system of record, with a small MCP "hub" server on one EC2 instance in front of it** that keeps a DuckDB or SQLite index rebuilt from the bucket. Both of our Claude Code sessions connect to the hub as a remote MCP server with a per-person token. There is precedent: Ben Good's `petrascheck` lab-brain server already runs this way on an AWS host. Anyone with an SSO profile can also read the bucket directly, so the hub is a convenience, not a gate. If the hub dies, nothing is lost.

### Bucket layout (sketch)

```
s3://scrippsresearch-hackathon-labbrain/
  brains/{brain_id}/manifest.json          # what this brain is: owner, kinds of items, id schemes, vocab sources
  items/{brain_id}/{item_id}.json          # contributed items (immutable; a change is a new item that supersedes)
  rooms/{room_id}/{seq:06d}-{brain_id}.json  # representative conversation, one object per message
  index/{version}.json                     # negotiated index: what each brain supplies
  codex/{version}.sssom.tsv                # negotiated mappings, SSSOM-style
  codex/{version}.ratified.json            # which human ratified which entries
```

### One envelope for everything that crosses upward

```json
{
  "id": "ian:P1110-F001@2026-12-12",
  "brain": "ian",
  "kind": "claim",
  "visibility": "lab",
  "asserted_by": "ian",
  "created": "2026-12-12T15:00:00Z",
  "supersedes": null,
  "local_type": "lab:claim",
  "codex_terms": ["CHEBI:192601", "UBERON:0002421"],
  "body": { "...": "brain-native content, untouched" },
  "provenance": { "source": "findings/P1110-F001.md", "commit": "abc123" }
}
```

The `body` stays brain-native, so we never force Andrew's items into Ian's shape or the reverse. The envelope is the only thing we standardise, and even its field names are negotiable by the representatives in round 1.

### Visibility

Four levels, ordered: `private` < `lab` < `institute` < `public`. They line up with `lab-brain`'s private, shared, embargoed and public.

- Default is `private`. A `private` item never leaves the individual brain, so the hub refuses an upload labelled `private` and refuses an unlabelled one.
- Lab tier: the hub serves `lab`, `institute` and `public` items to lab members.
- Institute tier (Pavel): a lab hub forwards only `institute` and `public` items upward. That is a deterministic filter, not an LLM judgement.
- Downgrading (lab → private) is a new superseding item plus a tombstone. Assume anything that went up was read.

## Part 2: how representatives talk

What every option shares: **each representative runs on its owner's machine**, with read access to its own brain and a written disclosure policy. Only messages leave. That is the privacy story in one sentence, and it is why "one orchestrator in the cloud runs both agents" is ranked low below.

| Option | For | Against | Verdict |
|---|---|---|---|
| **1. Mailbox tools on the hub** (`room_post`, `room_read`, `room_wait`), backed by `rooms/` in S3 | Same infrastructure as the store. Every message is immutable and attributed. The transcript is itself an artifact we can show judges. Works from Claude Code, the Agent SDK or a plain script. | We build turn-taking ourselves (simple: rounds and a "my turn" marker). | **Rec** |
| **2. GitHub Issues or Discussions as the room** | No infrastructure. Humans watch live in a browser. Lives in this repo. | Agents polling `gh`. Public-repo risk if visibility ever changes. Messy to parse back into the codex. | Fallback, or a mirror for humans to watch |
| **3. Slack channel** (the Slack MCP is already connected) | Great live demo, humans can interject. | Outward-facing: other people see it. Rate limits. Transcript lives outside our store. | Optional mirror for the demo |
| **4. Google's A2A protocol** (Agent2Agent: agent cards, task lifecycle) | A real standard for agent-to-agent talk, and a plausible institute-tier answer. | Heavy for two days. It solves discovery and transport, not what we are testing (negotiating meaning). | Name-check in the talk; borrow the "agent card" idea for `manifest.json` |
| **5. One orchestrator script on Bedrock plays both representatives** | Deterministic, easy to demo, no laptops required. | Needs both brains in the cloud, which contradicts the thesis. | Only for a rehearsal on `lab`-labelled exports |

### Decided transport: the room is files in this repo (2026-12-12)

With the store in git, option 1's mailbox becomes `lab-brain/rooms/{room}/`, with no server at all.

- **Who runs a representative.** Each person runs a Claude Code session on their own machine, with two things in reach: their own brain (read-only) and a clone of this repo. Later, the same loop can be an Agent SDK script for a repeatable demo. The representative's instructions are `lab-brain/brains/{me}/policy.md` plus a shared `representative.md` prompt describing the protocol.
- **Posting.** `tools/room.py post` runs the egress check, writes `rooms/{room}/{UTC-timestamp}-{me}.json`, commits, does `pull --rebase`, pushes, and retries if the push is rejected. File names never collide, so a rebase never conflicts.
- **Listening.** `tools/room.py wait` runs `git fetch` every ~15 s until a message from another brain appears, then prints it. In Claude Code this is a background command or a `/loop`, so the representative wakes when it is addressed. That makes a turn about 15–60 s, fine for a negotiation that runs dozens of turns.
- **Turn-taking.** Alternate turns: a representative posts only when the newest message in the room is not its own, or when it is answering a proposal addressed to it. The rounds below say what each turn is for. `done` from both sides closes the room.
- **Humans in the loop.** At first, each owner approves every outgoing message in their own session; Claude Code's permission prompt does this for free. Once we trust the egress check, the loop runs unattended and the owner reads the transcript.
- **Watching.** Anyone can follow along in the GitHub web view of `rooms/`. For Monday, a small script can render a room as a chat transcript.

### Protocol sketch: rounds that produce the index and the codex

1. **Introduce.** Each representative posts its `manifest`: kinds of items (Ian's: experiments, claims, decisions, lessons, vocab terms, protocols), counts, ID schemes, vocabularies it already anchors to (Ian's `vocab/terms.tsv` anchors local terms to CHEBI, UBERON, CL, NCBITaxon, PATO, EFO), and default visibility per kind.
2. **Index.** The representatives agree a table of what each brain supplies. That table is the index. Each row is accepted by both before it is written to `index/`.
3. **Propose mappings.** Each proposes codex entries, one at a time: `ian:experiment  skos:closeMatch  andrew:<his unit>`, with a justification and a sample pair. Cheap first pass: two local terms anchored to the same ontology CURIE are a candidate match automatically.
4. **Accept, reject or amend.** The counterparty answers each proposal, citing a sample from its own brain if it can do so at `lab` visibility. Disagreements stay in the codex as `relatedMatch` with a note, rather than being forced.
5. **Ratify.** Humans skim `codex/{v}.sssom.tsv` and mark entries ratified. Only ratified entries are used to translate at the institute tier.
6. **Translate.** Demo: Andrew asks his own Claude a question. His representative uses the codex to query the lab brain for Ian's items, translates them into his brain's terms, and cites them.

Message kinds: `manifest | propose | accept | reject | amend | question | answer | contribute | done`. Each message carries `in_reply_to`, `visibility` and the author brain. Stop when neither side has an open proposal or question.

**Why SSSOM for the codex.** The Simple Standard for Sharing Ontological Mappings is a TSV of subject, predicate, object, justification and confidence, used across the biomedical ontology world. It is not a standard we invent, it is diffable, and it is exactly what a "translation between two people's contents" is. The representatives still choose what goes in it.

### The egress check (where privacy is enforced)

Before any message or item leaves an individual machine:

1. **Deterministic first.** A denylist (absolute paths, emails, unpublished accession patterns, anything under a `private/` folder, any file whose front matter says `visibility: private`) refuses the send outright.
2. **Then the representative's own judgement** against its owner's written disclosure policy (`policy.md` beside the representative).
3. **Then a log line** locally of everything sent, so the owner can audit what their representative said about them.

At the lab tier, step 2 can be generous. At the institute tier, step 1 should get stricter and step 2 should default to "no".

## Part 3: the weekend

| When | Goal |
|---|---|
| Sat 12 Dec | Verify AWS permissions. Create the bucket and policy. Each of us writes our brain's `manifest.json` by hand (or has our representative draft it). Hub with `room_*` tools on EC2 or, if EC2 is slow, run locally first. |
| Sun 13 Dec | Representatives run rounds 1–4 for real. Ian contributes a slice of claims at `lab`. Pavel prototypes the institute filter plus a second "lab" (could be a synthetic one) to show federation. Codex ratification view. |
| Mon 14 Dec, 9:30am | Demo: watch two representatives negotiate live, show the resulting index and codex, show a translated answer, and show a private item refused at egress. |

## Open questions for the team

1. **Andrew:** what is your brain's shape? Folders and markdown, a database, a notes app, MCP servers? What are its native units (projects, notes, findings)? That decides what your representative's manifest says.
2. **Andrew and Ian:** do we each run the representative as an interactive Claude Code session (simple, visible) or as an Agent SDK script (repeatable for the demo)? Could be both: interactive for development, scripted for Monday.
3. **Pavel:** at the institute tier, does a lab hub push up to an institute hub, or does an institute representative pull from labs by negotiating with each lab's representative, the same pattern one level up? The second is more on-thesis.
4. **All:** is `lab` visibility "anyone in the Petrascheck and Su labs" or "only the three of us" for the weekend?
5. **All:** do we coordinate with Ben Good's `lab-brain` now? Our work is a bottom-up prototype of its Phase 2 (lab working memory) and Phase 4 (network between labs). Ben's visibility model and MCP hosting pattern are worth reusing rather than reinventing.

## Next steps (in order)

1. Each teammate configures an SSO profile (role `Hackathon-Participant`; in Git Bash on Windows the interactive `aws configure sso` fails, so write `~/.aws/config` directly) ([AWS_SETUP.md](https://github.com/AIxScience-club/hackathon-starter/blob/main/AWS_SETUP.md) § 2) and runs `aws sts get-caller-identity`.
2. Probe permissions with harmless read calls: `aws dynamodb list-tables`, `aws rds describe-db-instances`, `aws lambda list-functions`. Record what the role allows in this doc.
3. Create `scrippsresearch-hackathon-labbrain` with a bucket policy granting the account read and write, scoped to the bucket.
4. Write the hub: a Python MCP server (FastMCP) with `brain_contribute`, `brain_query`, `room_post`, `room_read`, `room_wait`, `index_get` and `codex_get`, storing to S3.
5. Write each representative's `manifest.json` and `policy.md`.
