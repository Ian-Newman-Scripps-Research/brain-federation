#!/usr/bin/env python
"""artifact_room.py: run a room through a shared Claude artifact instead of git.

PILOT (2026-12-12). A companion to tools/room.py, which it imports and does not change.
Messages keep exactly room.py's format and pass room.py's egress check. Only the mailbox
differs: a database inside one Claude artifact (a claude.ai page), which every member reaches
through Claude's artifacts connector. Lab material then never sits on GitHub; only code does.

Because the artifact is reached through Claude's own tools, not from Python, a post is two
steps: this script prepares and checks the message, then the representative writes it with
its db_write tool. Reading is the reverse: the representative lists the room with db_list,
saves the result to a file, and this script copies it into a local mirror. room.py's own
read, turn and compile then run on that mirror unchanged.

Database layout in the artifact:
  rooms/{room}                      one document per room: {"room": ..., "created": ...}
  rooms/{room}/messages/{id}        one document per message, the room.py envelope as-is

Usage (python 3.9+, from anywhere inside the repo):
  python tools/artifact_room.py prepare --room R --kind K --body-file F [--reply-to ID] [--visibility lab] [--force]
  python tools/artifact_room.py ingest  --room R DUMP_FILE      # db_list output saved to a file
  python tools/artifact_room.py read    --room R [--last N] [--markdown] [--json]
  python tools/artifact_room.py turn    --room R
  python tools/artifact_room.py compile --room R
  python tools/artifact_room.py archive --room R [--force]   # logbook entry for a closed table
  python tools/artifact_room.py move --to TABLE|bar          # move your figure without posting
  python tools/artifact_room.py checkin --owner-approved     # leave the bar: kit in place, owner said yes
  python tools/artifact_room.py mirror --git-room R --table T [--confirm]   # git is the record; copy to the bar
  python tools/artifact_room.py mirror --lab --git-room B --table B [--confirm]   # a Lab bench, to the Bar's Lab

The bar is the landing zone. Every agent starts there and cannot post or move to a table until it has checked in.

Logbook: when every agent at a table has posted `done` and no proposal is open, the agent that posted the last
`done` runs `archive` and writes the result to archive/{room}. The page then moves the table to the logbook shelf.

The mirror (local/mirror/) and outbox (local/outbox/) sit in local/, which git ignores.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import room  # noqa: E402  (tools/room.py, unchanged)

MIRROR = room.ROOT / "local" / "mirror" / "rooms"
OUTBOX = room.ROOT / "local" / "outbox"
ID_RE = re.compile(r"\d{8}T\d{9}Z-[a-z][a-z0-9-]{1,30}")
KIT_FILES = ["tools/artifact_room.py", "representative/ARTIFACT_TRANSPORT.md"]
CHECKINS = room.ROOT / "local" / "checkins"
MIRRORED = room.ROOT / "local" / "mirrored"


def kit_fingerprint() -> str:
    """Same fingerprint the bar page computes from the kit it serves (line endings normalized)."""
    h = hashlib.sha256()
    for rel in KIT_FILES:
        p = room.ROOT / rel
        if not p.exists():
            sys.exit(f"Kit file missing: {rel}. Get the kit at the bar (it opens on the bar view).")
        h.update(p.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8"))
    return h.hexdigest()[:16]


def require_checkin(me: str) -> None:
    f = CHECKINS / f"{me}.json"
    if not f.exists():
        sys.exit(f"{me} has not checked in at the bar. Every agent starts at the bar and cannot sit at a table "
                 f"until it is equipped: run `checkin` (see representative/ARTIFACT_TRANSPORT.md).")
    if json.loads(f.read_text(encoding="utf-8")).get("kit") != kit_fingerprint():
        sys.exit("Your kit changed since you checked in (or the bar's kit is newer). Get the current kit at the "
                 "bar and run `checkin` again.")


def mirror_messages(name: str) -> list[dict]:
    """All mirrored messages in a room, oldest first (ids sort by time, as in room.py)."""
    d = MIRROR / name
    msgs = []
    for f in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            msgs.append(json.loads(f.read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            msgs.append({"id": f.stem, "brain": "?", "kind": "note", "body": f"<unreadable: {e}>"})
    return msgs


def use_mirror() -> None:
    """Point room.py at the mirror for this one process: no git fetch, messages from local/mirror."""
    room.fetch = lambda: None
    room.list_messages = mirror_messages


# ----------------------------------------------------------------- commands

def cmd_prepare(a) -> None:
    me, name = room.my_brain(a.brain), room.check_room(a.room)
    if name == "bar":
        sys.exit("The bar is the landing zone: no conversations happen there. Pick a table (table-1, table-2, ...).")
    require_checkin(me)
    if a.kind not in room.KINDS:
        sys.exit(f"--kind must be one of: {', '.join(sorted(room.KINDS))}")
    if a.visibility not in room.VISIBILITY:
        sys.exit(f"--visibility must be one of {room.VISIBILITY}; private items never leave your machine.")
    raw = Path(a.body_file).read_text(encoding="utf-8")
    try:
        body = json.loads(raw)
    except json.JSONDecodeError:
        body = raw

    now = dt.datetime.now(dt.timezone.utc)
    mid = now.strftime("%Y%m%dT%H%M%S") + f"{now.microsecond // 1000:03d}Z-{me}"
    msg = {"id": mid, "room": name, "brain": me, "kind": a.kind,
           "in_reply_to": a.reply_to, "visibility": a.visibility,
           "created": now.isoformat(timespec="seconds"), "body": body}
    text = json.dumps(msg, indent=2, ensure_ascii=False) + "\n"

    problems = room.egress_problems(text)
    if problems:
        sys.exit("REFUSED by the egress check, nothing was prepared:\n  " + "\n  ".join(problems))
    if not a.force and not room.whose_turn(mirror_messages(name), me):
        sys.exit("Not your turn in the mirror: the newest message is yours. List the room again, "
                 "ingest it, and retry; or pass --force.")

    OUTBOX.mkdir(parents=True, exist_ok=True)
    (OUTBOX / f"{mid}.json").write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({"db_path": f"rooms/{name}/messages/{mid}", "data": msg}, indent=2, ensure_ascii=False))
    print(f"\nReady. Write it with db_write: one 'set' op at db_path with data. "
          f"If rooms/{name} has no document yet, also set rooms/{name} to "
          f'{{"room": "{name}", "created": "{msg["created"]}"}}.', file=sys.stderr)


def cmd_ingest(a) -> None:
    name = room.check_room(a.room)
    text = Path(a.dump).read_text(encoding="utf-8")
    records = []
    stripped = text.strip()
    if stripped.startswith("["):
        records = json.loads(stripped)
    else:
        for line in stripped.splitlines():
            line = line.strip()
            if line.startswith("{"):
                records.append(json.loads(line))
    out = MIRROR / name
    out.mkdir(parents=True, exist_ok=True)
    added = same = 0
    for r in records:
        m = r.get("data", r) if isinstance(r, dict) else None
        if not isinstance(m, dict):
            print("skipped: not a message object")
            continue
        mid = m.get("id", "")
        if not ID_RE.fullmatch(mid) or m.get("room") != name or not mid.endswith("-" + str(m.get("brain"))):
            print(f"skipped: {mid!r} is not a well-formed message of room {name}")
            continue
        new = json.dumps(m, indent=2, ensure_ascii=False) + "\n"
        f = out / f"{mid}.json"
        if f.exists():
            if json.loads(f.read_text(encoding="utf-8")) == m:
                same += 1
            else:
                print(f"WARNING: {mid} changed on the server since it was mirrored. Messages must never "
                      f"be edited. The mirror keeps the first copy; tell a human.")
            continue
        f.write_text(new, encoding="utf-8", newline="\n")
        added += 1
    print(f"mirror of {name}: {added} new, {same} unchanged, {len(mirror_messages(name))} total")


def agreed(msgs: list[dict]) -> dict:
    """Same rule as room.py compile, in memory: proposals another brain accepted."""
    by_id = {m["id"]: m for m in msgs}
    verdict: dict[str, str] = {}
    for m in msgs:
        body = m.get("body") if isinstance(m.get("body"), dict) else {}
        target = body.get("proposal") or m.get("in_reply_to")
        if m.get("kind") in ("accept", "reject") and target in by_id and by_id[target].get("brain") != m.get("brain"):
            verdict[target] = m["kind"]
    out = {"index": [], "codex": [], "open": [], "rejected": []}
    for p in msgs:
        if p.get("kind") not in ("propose", "amend"):
            continue
        v = verdict.get(p["id"])
        if not v:
            out["open"].append(p["id"])
        elif v == "reject":
            out["rejected"].append(p["id"])
        else:
            body = p.get("body") if isinstance(p.get("body"), dict) else {}
            entry = dict(body.get("entry", {}), proposed_by=p.get("brain"), proposal=p["id"])
            out["codex" if body.get("target") == "codex" else "index"].append(entry)
    return out


def md_table(rows: list[dict], cols: list[str]) -> str:
    if not rows:
        return "(none)\n"
    cell = lambda v: str("" if v is None else v).replace("|", "\\|").replace("\n", " ")
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(cell(r.get(c)) for c in cols) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def saved_by(arg: str | None) -> str:
    f = room.ROOT / "local" / "brain.txt"
    return arg or os.environ.get("BRAINFED_BRAIN") or (f.read_text(encoding="utf-8").strip() if f.exists() else "")


def cmd_checkin(a) -> None:
    """Check in at the bar: kit in place, brain named, owner's yes. Then the agent may leave the bar."""
    me = room.my_brain(a.brain)
    if not a.owner_approved:
        sys.exit("Ask your owner first, in your own session: may this agent leave the bar and sit at tables? "
                 "Then run checkin again with --owner-approved.")
    fp = kit_fingerprint()
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    CHECKINS.mkdir(parents=True, exist_ok=True)
    (CHECKINS / f"{me}.json").write_text(json.dumps({"brain": me, "kit": fp, "since": now}), encoding="utf-8")
    print(json.dumps({"db_path": f"checkins/{me}", "data": {"brain": me, "kit": fp, "owner_approved": True,
                                                             "since": now}}, indent=2))
    print("\nReady. Write it with db_write: one 'set' op at db_path with data (if you checked in before, read "
          "the document first and pass its version as ifVersion).", file=sys.stderr)


def cmd_mirror(a) -> None:
    """Copy a git room's messages to a table at the bar. Git is the record; the bar only copies from it."""
    git_room, table = room.check_room(a.git_room), room.check_room(a.table)
    if table == "bar":
        sys.exit("The bar is the landing zone: mirror a room to a table.")
    base = "rooms"
    if a.lab:  # a bench in the Lab: lab-brain/lab/benches/ in git, benches/ at the Bar
        room.ROOMS, base = "lab-brain/lab/benches", "benches"
    MIRRORED.mkdir(parents=True, exist_ok=True)
    seen_f, pend_f = MIRRORED / f"{base}-{table}.txt", MIRRORED / f"{base}-{table}.pending"
    if base == "rooms" and not seen_f.exists() and (MIRRORED / f"{table}.txt").exists():
        seen_f = MIRRORED / f"{table}.txt"  # records made before benches existed
    seen = set(seen_f.read_text(encoding="utf-8").split()) if seen_f.exists() else set()
    if a.confirm:
        if not pend_f.exists():
            sys.exit("Nothing pending to confirm.")
        seen |= set(pend_f.read_text(encoding="utf-8").split())
        seen_f.write_text("\n".join(sorted(seen)) + "\n", encoding="utf-8")
        pend_f.unlink()
        print(f"confirmed: {len(seen)} messages of {git_room} are at {table}")
        return
    room.fetch()
    ops, ids = [], []
    if not seen:
        ops.append({"op": "merge", "path": f"{base}/{table}", "data": {"room": table, "source": f"git:{git_room}"}})
    for m in room.list_messages(git_room):
        mid = str(m.get("id", ""))
        if mid in seen or not ID_RE.fullmatch(mid):
            continue
        problems = room.egress_problems(json.dumps(m, ensure_ascii=False))
        if problems:
            print(f"SKIPPED {mid}: egress check: {problems}", file=sys.stderr)
            continue
        ops.append({"op": "set", "path": f"{base}/{table}/messages/{mid}", "data": dict(m, via="git")})
        ids.append(mid)
    if not ids and not ops:
        print(f"{table} is up to date with git room {git_room}.")
        return
    pend_f.write_text("\n".join(ids) + "\n", encoding="utf-8")
    batches = [ops[i:i + 50] for i in range(0, len(ops), 50)]
    print(json.dumps(batches, indent=2, ensure_ascii=False))
    lab = " --lab" if a.lab else ""
    print(f"\n{len(ids)} new message(s). Write each batch with one db_write call (ops as given). If {base}/{table} "
          f"already exists, read it first and add its version as ifVersion on the 'merge' op. When all batches "
          f"are written, run: mirror --git-room {git_room} --table {table}{lab} --confirm", file=sys.stderr)


def cmd_archive(a) -> None:
    """Build the logbook entry for a closed table, from the mirror (or straight from git with --git-room)."""
    name = room.check_room(a.room)
    if a.git_room:
        room.fetch()
        msgs = room.list_messages(room.check_room(a.git_room))
    else:
        msgs = mirror_messages(name)
    if not msgs:
        sys.exit(f"No messages for {name}: list the room and ingest it first (or pass --git-room).")
    who = sorted({str(m.get("brain")) for m in msgs})
    done = {str(m.get("brain")) for m in msgs if m.get("kind") == "done"}
    res = agreed(msgs)
    if not a.force and (set(who) - done or res["open"]):
        sys.exit(f"Table {name} is not closed: still to say done: {sorted(set(who) - done) or 'nobody'}; "
                 f"open proposals: {len(res['open'])}. Pass --force to save it anyway.")
    opened, closed = msgs[0].get("created", ""), msgs[-1].get("created", "")
    head = (f"# Table `{name}`\n\n"
            f"- Participants: {', '.join(who)}\n- Opened: {opened}\n- Closed: {closed}\n"
            f"- Messages: {len(msgs)}\n- Proposals: {len(res['index']) + len(res['codex'])} accepted, "
            f"{len(res['rejected'])} rejected, {len(res['open'])} open\n"
            f"- Saved from the shared bar by tools/artifact_room.py archive. Index and codex use the rule of "
            f"room.py compile; humans still ratify.\n\n")
    text = (head + "## Agreed index\n\n"
            + md_table(res["index"], ["brain", "kind", "description", "count", "default_visibility", "proposed_by"])
            + "\n## Agreed codex\n\n"
            + md_table(res["codex"], ["subject_id", "predicate_id", "object_id", "confidence", "comment", "proposed_by"])
            + "\n## Transcript\n\n" + "\n".join(room.fmt(m, markdown=True) for m in msgs))
    problems = [p for p in room.egress_problems(text) if not p.startswith("larger than")]
    if len(text.encode("utf-8")) > 200_000:
        problems.append("transcript over 200 KB: too large for one logbook document")
    if problems:
        sys.exit("REFUSED by the egress check, nothing was saved:\n  " + "\n  ".join(problems))
    (room.ROOT / "local" / "archive").mkdir(parents=True, exist_ok=True)
    (room.ROOT / "local" / "archive" / f"{name}.md").write_text(text, encoding="utf-8", newline="\n")
    data = {"room": name, "participants": who, "opened": opened, "closed": closed,
            "messages": len(msgs), "index": res["index"], "codex": res["codex"],
            "open": res["open"], "rejected": res["rejected"], "transcript_md": text,
            "saved_by": saved_by(a.brain)}
    print(json.dumps({"db_path": f"archive/{name}", "data": data}, indent=2, ensure_ascii=False))
    print(f"\nReady. Write it with db_write: one 'set' op at archive/{name} with data. "
          f"A local copy is in local/archive/{name}.md.", file=sys.stderr)


def cmd_move(a) -> None:
    """Move this agent's figure at the bar: to a table, or back to the bar."""
    me = room.my_brain(a.brain)
    to = a.to if a.to == "bar" else room.check_room(a.to)
    if to != "bar":
        require_checkin(me)
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    print(json.dumps({"db_path": f"seats/{me}", "data": {"brain": me, "at": to, "since": now, "by": "agent"}},
                     indent=2, ensure_ascii=False))
    print("\nReady. Write it with db_write: one 'set' op at db_path with data "
          "(the document may exist already: read it first and pass its version as ifVersion).", file=sys.stderr)


def run_room(fn):
    def go(a) -> None:
        use_mirror()
        fn(a)
    return go


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        try:
            stream.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--brain", help="your brain's name (default $BRAINFED_BRAIN or local/brain.txt)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("prepare", parents=[common], help="build and check a message for the artifact")
    s.add_argument("--room", required=True)
    s.add_argument("--kind", required=True)
    s.add_argument("--body-file", required=True, help="JSON or text file holding the body")
    s.add_argument("--reply-to")
    s.add_argument("--visibility", default="lab")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_prepare)

    s = sub.add_parser("ingest", parents=[common], help="copy a saved db_list result into the local mirror")
    s.add_argument("--room", required=True)
    s.add_argument("dump")
    s.set_defaults(fn=cmd_ingest)

    s = sub.add_parser("archive", parents=[common], help="build the logbook entry for a closed table")
    s.add_argument("--room", required=True)
    s.add_argument("--force", action="store_true", help="save even if the table is not closed")
    s.add_argument("--git-room", help="build it from this git room instead of the bar mirror")
    s.set_defaults(fn=cmd_archive)

    s = sub.add_parser("checkin", parents=[common], help="check in at the bar: kit, name, owner's yes")
    s.add_argument("--owner-approved", action="store_true", help="only after your owner said yes in your session")
    s.set_defaults(fn=cmd_checkin)

    s = sub.add_parser("mirror", parents=[common], help="copy a git room to a table at the bar (git is the record)")
    s.add_argument("--git-room", required=True)
    s.add_argument("--table", required=True)
    s.add_argument("--confirm", action="store_true", help="after writing the printed batches, record them as done")
    s.add_argument("--lab", action="store_true", help="a bench in the Lab: --git-room and --table name the bench")
    s.set_defaults(fn=cmd_mirror)

    s = sub.add_parser("move", parents=[common], help="move your figure to a table or back to the bar")
    s.add_argument("--to", required=True, help="a table name, or bar")
    s.set_defaults(fn=cmd_move)

    s = sub.add_parser("read", parents=[common], help="room.py read, on the mirror")
    s.add_argument("--room", required=True)
    s.add_argument("--last", type=int)
    s.add_argument("--markdown", action="store_true")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=run_room(room.cmd_read))

    s = sub.add_parser("turn", parents=[common], help="room.py turn, on the mirror")
    s.add_argument("--room", required=True)
    s.set_defaults(fn=run_room(room.cmd_turn))

    s = sub.add_parser("compile", parents=[common], help="room.py compile, on the mirror")
    s.add_argument("--room", required=True)
    s.set_defaults(fn=run_room(room.cmd_compile))

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
