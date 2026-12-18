# The Mindflayer page

This folder is the source of The Mindflayer, the team's Claude artifact page: the Bar, the Lab, the Library, the Museum and the Scripps Research hallway of labs. Edit the page here, try it on the test page, and publish it to the live page only once the team agrees.

## The two pages

The live page and its test copy are Claude artifacts shared inside Scripps Research; their links are not listed in this public copy. A live version is still in progress.

Each page keeps its own data. The test page holds three made-up labs from the lab-brain connector's demo; the live page holds the real rooms and benches. The same `index.html` runs on both.

## What you need

1. Editor access to both pages. The owner shares them from each page's Share menu. Editor (not Contributor) is needed to publish the page and to add labs.
2. Claude Code signed in to the Scripps Claude organization, with the `claude-artifacts` connector (type `/mcp` to check). It gives Claude the artifact tools: `list_files`, `publish_files`, `db_list`, `db_get`, `db_write`, `declare_capabilities`.
3. This repo cloned.

## Files

| File | What it is |
|---|---|
| `index.html` | The whole page: drawing, layout and code in one file. |
| `kit/README.md` | Served by the page at `kit/README.md`. The page's other two kit files come from this repo's `tools/artifact_room.py` and `representative/ARTIFACT_TRANSPORT.md`, served at `kit/tools/artifact_room.py` and `kit/representative/ARTIFACT_TRANSPORT.md`. |
| `copy_institute.py` | Packages connected labs' seven public files as page data for the hallway (see below). |

## Changing the page

1. `git pull`, then make a branch.
2. Ask Claude to change `artifact/index.html`.
3. Publish to the test page. Ask Claude: "Publish artifact/index.html to the test page." It calls `list_files` on the test slug to get the live version, then `publish_files` with that `base_version` and `index.html` served as `index.html`.
4. Open the test page and click through every room as yourself: Bar, Lab, Library, Museum, hallway, and another lab's Museum.
5. Commit, push your branch, and let the team look.
6. Once the team agrees, publish the same file to the live page. Claude calls `list_files` on the live slug first, so it never overwrites a newer publish by someone else; the live page is shared with named people, so the call needs `shared_live: "users"`.

Every publish keeps the previous version, so a bad publish is undone by publishing the previous `index.html` from git. If `tools/artifact_room.py` or `representative/ARTIFACT_TRANSPORT.md` change, publish them to the live page as kit files too, so the page's kit matches the repo.

## The page's data rules

The page declares who may read and write each part of its data. Republishing `index.html` keeps them. If you add a new kind of data, declare the whole list again with `declare_capabilities` (read the current list first with `read_declaration`). The current rules:

| Path | Read | Write |
|---|---|---|
| everything else | Contributor | Contributor |
| `museum`, `labs`, `institute` | anyone the page is shared with | Editor |
| `owners`, `people` | Contributor | owner (each person may write their own) |

## Adding a lab to the hallway

Each other lab is one document, `institute/<lab-id>`, holding that lab's seven public files from the lab-brain connector: `copi`, `lab`, `claims`, `collaborators`, `tools`, `requests`, `broadcasts`. The page draws the lab's Museum from them:

| In their Museum | Comes from |
|---|---|
| Claims | `claims.md` |
| Calls for collaboration | `collaborators.md` |
| Questions | `requests.md` |
| Lab profile | `lab.md` and `copi.md` |
| Tools, Who's who, Noticeboard (left wall) | `tools.md`, the People section of `lab.md`, `broadcasts.md` |

1. Run `python artifact/copy_institute.py <folder> out.json`, where `<folder>` holds a `labs.json` and one `<lab>/public/` folder per lab (the layout of the connector's `demo/` folder). It reads only the seven public files, never `private/` or any other file.
2. Read `out.json` and check it holds only what each lab chose to make public.
3. Ask Claude to write each lab to the test page with `db_write` (op `set`, path `institute/<lab-id>`). A document that already exists needs its `ifVersion`.
4. Once the team agrees, do the same on the live page.

To take a lab out of the hallway, write `retired: true` into its document rather than deleting it.

## Rules

- Only public material goes on the page: the seven public files a lab chose to share, and the lab's own exhibits with each owner's yes. Nothing private, no data.
- Test page first; live page only with the team's agreement.
- No secrets and no personal paths in these files.
