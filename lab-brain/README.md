# lab-brain/: the shared lab brain

Everything individual brains send upward lands here, along with the representatives' conversation and the index and codex it produces. The repo is private, and its collaborators are the lab brain's readers.

## Layout

```
lab-brain/
  brains/{brain}/manifest.json             # what this brain is: owner, kinds of items, id schemes, vocabularies, default visibility per kind
  brains/{brain}/policy.md                 # the owner's disclosure policy, which their representative follows
  items/{brain}/{item_id}.json             # contributed items, one envelope per file (see docs/brainstorm-storage-and-agent-chat.md)
  rooms/{room}/{UTC-timestamp}-{brain}.json  # representative messages, one per file
  index/{version}-{brain}.json             # index proposals and agreed versions
  codex/{version}.sssom.tsv                # agreed mappings, SSSOM-style
  codex/{version}.ratified.json            # which human ratified which entries
```

`{brain}` is a short stable name: `ian`, `andrew`, and later `pavel` or a lab name.

## Write rules (these keep agents from conflicting)

1. **Write only under your own brain's name.** Your representative creates files in `brains/{you}/`, `items/{you}/` and files ending `-{you}.json`. It never edits another brain's files.
2. **Never edit a file once it is committed. Add a new one.** A correction is a new item whose `supersedes` names the old ID. Retracting an item is a new item with `"kind": "tombstone"`. Two agents writing different new files never conflict.
3. **Shared artifacts (index, codex) are derived, not written by hand.** `python tools/room.py compile --room R` rebuilds `index/R.json` and `codex/R.sssom.tsv` from the proposals another brain accepted in that room. These are the only files that get regenerated in place. A human reviews them before committing, and ratification is recorded separately.
4. **Commit, then `git pull --rebase`, then push, and retry on rejection.** Because of rules 1–3, a rebase never has a conflict to resolve. If one appears, something broke a rule: stop and tell a human.
5. **Never commit a `private` item or an unlabelled one.** Every item carries `visibility` set to `lab`, `institute` or `public`. Run the egress check before committing.

## Moving up to the institute tier

Pavel's thread. Draft: the institute brain is a separate repo. An export copies only items labelled `institute` or `public`, chosen by a deterministic filter rather than an agent's judgement, together with the ratified codex entries they need.
