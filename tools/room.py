#!/usr/bin/env python
"""room.py: how representative agents talk, through files in this git repo.

Every message is one new JSON file in lab-brain/rooms/{room}/, named
{UTC-timestamp}-{brain}.json. Files are never edited, so two representatives
pushing at once never conflict. Reading always looks at the remote branch
(after a fetch), so it never touches your working tree.

Usage (python 3.9+, git on PATH, run from anywhere inside the repo):
  python tools/room.py post  --room R --kind propose --body-file msg.json [--reply-to ID]
  python tools/room.py read  --room R [--last N] [--markdown] [--json]
  python tools/room.py wait  --room R [--interval 15] [--timeout 1800] [--json]
  python tools/room.py turn  --room R          # whose turn is it?
  python tools/room.py check FILE...           # run the egress check on files
  python tools/room.py compile --room R        # write index/ and codex/ from accepted proposals
  python tools/room.py rooms                   # list rooms
  python tools/room.py pending [--room R] [--who NAME] [--watch]   # needs-human asks still open

A representative blocked on its human posts kind `needs-human` with a body of
{"who": "<brain name or 'all'>", "question": "...", "options": [...], "blocking": [...]}.
It stays open until a message of kind `answer` replies to it (--reply-to its id).
`wait` and `pending --watch` raise a desktop notification when one names you.

Your brain's name comes from --brain, else $BRAINFED_BRAIN, else local/brain.txt
(local/ is git-ignored). Extra private denylist patterns, one regex per line, go
in local/denylist.txt and never leave your machine.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROOMS = "lab-brain/rooms"
KINDS = {"manifest", "propose", "accept", "reject", "amend", "question", "answer",
         "contribute", "note", "done", "needs-human"}
VISIBILITY = ("lab", "institute", "public")  # "private" never leaves a machine
MAX_BYTES = 64_000

# Deterministic egress denylist: (name, regex). Matching any of these refuses the send.
DENY = [
    ("windows absolute path", r"\b[A-Za-z]:[\\/]+(?:Users|Documents|home)\b"),  # [\\/]+ also catches JSON-escaped C:\\Users
    ("posix home path", r"(?<![\w.])/(?:home|Users|c/Users)/\w+"),
    ("email address", r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    ("AWS access key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("bearer token", r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{16,}"),
    ("GitHub token", r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"),
    ("private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("private marker", r"(?i)\bvisibility\s*[:=]\s*[\"']?private\b"),
]


# ----------------------------------------------------------------- helpers

def git(*args: str, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8")
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed:\n{r.stderr.strip()}")
    return r.stdout


def upstream() -> str:
    try:
        return git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}").strip()
    except RuntimeError:
        return "origin/main"


def fetch() -> None:
    git("fetch", "-q", check=False)


def my_brain(arg: str | None) -> str:
    name = arg or os.environ.get("BRAINFED_BRAIN")
    f = ROOT / "local" / "brain.txt"
    if not name and f.exists():
        name = f.read_text(encoding="utf-8").strip()
    if not name or not re.fullmatch(r"[a-z][a-z0-9-]{1,30}", name):
        sys.exit("Set your brain name: --brain ian, or $BRAINFED_BRAIN, or local/brain.txt "
                 "(lowercase letters, digits, hyphens).")
    return name


def check_room(room: str) -> str:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", room):
        sys.exit(f"Room names are lowercase letters, digits and hyphens: {room!r}")
    return room


def extra_deny() -> list[tuple[str, str]]:
    f = ROOT / "local" / "denylist.txt"
    if not f.exists():
        return []
    return [("local denylist", line.strip()) for line in f.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")]


def egress_problems(text: str) -> list[str]:
    problems = []
    if len(text.encode("utf-8")) > MAX_BYTES:
        problems.append(f"larger than {MAX_BYTES} bytes")
    for name, pat in DENY + extra_deny():
        m = re.search(pat, text)
        if m:
            problems.append(f"{name}: {m.group(0)[:60]!r}")
    return problems


def list_messages(room: str) -> list[dict]:
    """All messages in a room on the upstream branch, oldest first."""
    ref = upstream()
    names = git("ls-tree", "-r", "--name-only", ref, f"{ROOMS}/{room}/", check=False).split()
    msgs = []
    for path in sorted(p for p in names if p.endswith(".json")):
        try:
            m = json.loads(git("show", f"{ref}:{path}"))
        except (RuntimeError, json.JSONDecodeError) as e:
            m = {"id": Path(path).stem, "brain": "?", "kind": "note", "body": f"<unreadable: {e}>"}
        msgs.append(m)
    return msgs


def fmt(m: dict, markdown: bool = False) -> str:
    body = m.get("body")
    text = body if isinstance(body, str) else json.dumps(body, indent=2, ensure_ascii=False)
    reply = f" (re {m['in_reply_to']})" if m.get("in_reply_to") else ""
    if markdown:
        return f"**{m.get('brain')}** · `{m.get('kind')}` · {m.get('created', '')}{reply}  \n`{m.get('id')}`\n\n```\n{text}\n```\n"
    return f"--- {m.get('id')}  [{m.get('kind')}] from {m.get('brain')}{reply}\n{text}\n"


def whose_turn(msgs: list[dict], me: str) -> bool:
    """My turn if the room is empty or its newest message is from someone else."""
    return not msgs or msgs[-1].get("brain") != me


def unseen_since_mine(msgs: list[dict], me: str) -> list[dict]:
    last_mine = max((i for i, m in enumerate(msgs) if m.get("brain") == me), default=-1)
    return [m for m in msgs[last_mine + 1:] if m.get("brain") != me]


def open_asks(msgs: list[dict], who: str | None = None) -> list[dict]:
    """needs-human messages with no `answer` replying to them, optionally only those naming `who`."""
    answered = {m.get("in_reply_to") for m in msgs if m.get("kind") == "answer"}
    out = []
    for m in msgs:
        if m.get("kind") != "needs-human" or m["id"] in answered:
            continue
        target = (m.get("body") or {}).get("who", "all") if isinstance(m.get("body"), dict) else "all"
        if who is None or target in (who, "all", "both"):
            out.append(m)
    return out


def notify(title: str, text: str) -> None:
    """Best-effort desktop notification; always rings the terminal bell too."""
    print("\a", end="", flush=True)
    title, text = title[:80], text[:240]
    try:
        if sys.platform == "win32":
            esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "''")
            ps = (
                "[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime] > $null;"
                "[Windows.Data.Xml.Dom.XmlDocument,Windows.Data.Xml.Dom.XmlDocument,ContentType=WindowsRuntime] > $null;"
                "$x = New-Object Windows.Data.Xml.Dom.XmlDocument;"
                f"$x.LoadXml('<toast><visual><binding template=\"ToastGeneric\"><text>{esc(title)}</text><text>{esc(text)}</text></binding></visual></toast>');"
                "$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe';"
                "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show("
                "[Windows.UI.Notifications.ToastNotification]::new($x))"
            )
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, timeout=20)
        elif sys.platform == "darwin":
            subprocess.run(["osascript", "-e", f"display notification {json.dumps(text)} with title {json.dumps(title)}"],
                           capture_output=True, timeout=20)
        else:
            subprocess.run(["notify-send", title, text], capture_output=True, timeout=20)
    except Exception:
        pass


def announce_asks(asks: list[dict], room: str) -> None:
    for m in asks:
        q = m["body"].get("question", "") if isinstance(m.get("body"), dict) else str(m.get("body"))
        notify(f"{m.get('brain')}'s representative needs you ({room})", q)


# ----------------------------------------------------------------- commands

def _peek_body(a):
    if a.body_file:
        try:
            return json.loads(Path(a.body_file).read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
    if a.body is not None:
        try:
            return json.loads(a.body)
        except json.JSONDecodeError:
            return None
    return None


def cmd_post(a) -> None:
    me, room = my_brain(a.brain), check_room(a.room)
    if a.kind not in KINDS:
        sys.exit(f"--kind must be one of: {', '.join(sorted(KINDS))}")
    if a.kind == "needs-human" and not (isinstance(body_preview := _peek_body(a), dict)
                                        and body_preview.get("who") and body_preview.get("question")):
        sys.exit('needs-human needs a JSON body with "who" (a brain name or "all") and "question".')
    if a.visibility not in VISIBILITY:
        sys.exit(f"--visibility must be one of {VISIBILITY}; private items never leave your machine.")
    if a.body_file:
        raw = Path(a.body_file).read_text(encoding="utf-8")
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = raw
    elif a.body is not None:
        body = a.body
    else:
        body = sys.stdin.read()

    now = dt.datetime.now(dt.timezone.utc)
    mid = now.strftime("%Y%m%dT%H%M%S") + f"{now.microsecond // 1000:03d}Z-{me}"
    msg = {"id": mid, "room": room, "brain": me, "kind": a.kind,
           "in_reply_to": a.reply_to, "visibility": a.visibility,
           "created": now.isoformat(timespec="seconds"), "body": body}
    text = json.dumps(msg, indent=2, ensure_ascii=False) + "\n"

    problems = egress_problems(text)
    if problems:
        sys.exit("REFUSED by the egress check, nothing was written:\n  " + "\n  ".join(problems))

    fetch()
    if not a.force and not whose_turn(list_messages(room), me):
        sys.exit("Not your turn: the newest message in this room is yours. "
                 "Run `wait` for a reply, or pass --force to post anyway.")
    if a.dry_run:
        print(text)
        return

    path = ROOT / ROOMS / room / f"{mid}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    rel = path.relative_to(ROOT).as_posix()
    git("add", "--", rel)
    git("commit", "-q", "-m", f"room {room}: {a.kind} from {me}", "--", rel)
    up = upstream()
    for attempt in range(6):
        # fetch + rebase onto the named upstream, not `git pull`: pull reads FETCH_HEAD,
        # which a concurrent `wait` in the same clone rewrites ("Cannot rebase onto
        # multiple branches").
        fetch()
        rebased = subprocess.run(["git", "rebase", "-q", "--autostash", up], cwd=ROOT,
                                 capture_output=True, text=True, encoding="utf-8")
        if rebased.returncode != 0:
            subprocess.run(["git", "rebase", "--abort"], cwd=ROOT, capture_output=True)
            if "conflict" in (rebased.stdout + rebased.stderr).lower():
                sys.exit(f"Committed {mid} locally, but rebasing onto {up} conflicted, so it is not sent:\n"
                         f"{rebased.stderr.strip()}\nSomething broke the write rules; tell a human.")
            time.sleep(2 + 2 * attempt)
            continue
        if subprocess.run(["git", "push", "-q"], cwd=ROOT, capture_output=True).returncode == 0:
            print(f"posted {mid}")
            return
        time.sleep(2 + 2 * attempt)
    sys.exit(f"Committed {mid} locally but could not push after 6 tries; run `git push` by hand.")


def cmd_read(a) -> None:
    room = check_room(a.room)
    fetch()
    msgs = list_messages(room)
    if a.last:
        msgs = msgs[-a.last:]
    if a.json:
        print(json.dumps(msgs, indent=2, ensure_ascii=False))
    elif a.markdown:
        print(f"# Room `{room}`\n")
        print("\n".join(fmt(m, markdown=True) for m in msgs))
    else:
        print("\n".join(fmt(m) for m in msgs) or f"(room {room} is empty)")


def cmd_wait(a) -> None:
    me, room = my_brain(a.brain), check_room(a.room)
    deadline = time.time() + a.timeout
    while True:
        fetch()
        msgs = list_messages(room)
        new = unseen_since_mine(msgs, me)
        if msgs and new:
            mine = open_asks(new, me)
            if mine:
                announce_asks(mine, room)
            if a.json:
                print(json.dumps(new, indent=2, ensure_ascii=False))
            else:
                print("\n".join(fmt(m) for m in new))
            return
        if time.time() > deadline:
            sys.exit(f"No new message in {room} after {a.timeout}s.")
        time.sleep(a.interval)


def cmd_turn(a) -> None:
    me, room = my_brain(a.brain), check_room(a.room)
    fetch()
    msgs = list_messages(room)
    if not msgs:
        print(f"Room {room} is empty: anyone may open it with a manifest.")
    elif whose_turn(msgs, me):
        print(f"Your turn ({me}). Newest: {msgs[-1]['id']} [{msgs[-1].get('kind')}]")
    else:
        print(f"Waiting: the newest message ({msgs[-1]['id']}) is yours.")


def cmd_check(a) -> None:
    bad = 0
    for f in a.files:
        text = Path(f).read_text(encoding="utf-8")
        problems = egress_problems(text)
        try:
            vis = json.loads(text).get("visibility")
            if vis not in VISIBILITY:
                problems.append(f"visibility is {vis!r}, must be one of {VISIBILITY}")
        except (json.JSONDecodeError, AttributeError):
            pass
        print(f"{'REFUSED' if problems else 'ok':8} {f}" + "".join(f"\n         {p}" for p in problems))
        bad += bool(problems)
    sys.exit(1 if bad else 0)


def cmd_rooms(a) -> None:
    fetch()
    names = git("ls-tree", "-d", "--name-only", upstream(), f"{ROOMS}/", check=False).split()
    for n in names:
        print(Path(n).name)


def cmd_pending(a) -> None:
    me = a.who or my_brain(a.brain)
    seen: set[str] = set()
    while True:
        fetch()
        rooms = [a.room] if a.room else [Path(n).name for n in git(
            "ls-tree", "-d", "--name-only", upstream(), f"{ROOMS}/", check=False).split()]
        found = []
        for r in rooms:
            for m in open_asks(list_messages(r), me):
                found.append((r, m))
        if not a.watch:
            for r, m in found:
                b = m.get("body", {})
                print(f"[{r}] {m['id']} from {m.get('brain')} -> {b.get('who')}\n  {b.get('question')}")
                for o in b.get("options", []) or []:
                    print(f"    - {o}")
                print(f"  answer with: room.py post --room {r} --kind answer --reply-to {m['id']} --body ...")
            if not found:
                print(f"Nothing waiting on {me}.")
            return
        fresh = [(r, m) for r, m in found if m["id"] not in seen]
        for r, m in fresh:
            announce_asks([m], r)
            print(f"[{r}] {m['id']}: {m['body'].get('question')}", flush=True)
            seen.add(m["id"])
        time.sleep(a.interval)


def cmd_compile(a) -> None:
    """Derive the index and codex from a room: proposals accepted by another brain.

    An `amend` replaces the entry of the proposal it replies to and needs its own
    accept. A later `reject` of the same proposal withdraws it. Output files are
    derived and may be regenerated; ratification is recorded separately.
    """
    room = check_room(a.room)
    fetch()
    msgs = list_messages(room)
    by_id = {m["id"]: m for m in msgs}
    verdict: dict[str, str] = {}
    for m in msgs:
        target = m.get("body", {}).get("proposal") if isinstance(m.get("body"), dict) else None
        target = target or m.get("in_reply_to")
        if m.get("kind") in ("accept", "reject") and target in by_id:
            if by_id[target].get("brain") != m.get("brain"):
                verdict[target] = m["kind"]
    index, codex, plans = [], [], []
    for pid, v in verdict.items():
        p = by_id[pid]
        if v != "accept" or p.get("kind") not in ("propose", "amend"):
            continue
        body = p.get("body") if isinstance(p.get("body"), dict) else {}
        entry = dict(body.get("entry", {}), proposed_by=p.get("brain"), proposal=pid)
        {"codex": codex, "plan": plans}.get(body.get("target"), index).append(entry)

    out_i = ROOT / "lab-brain" / "index" / f"{room}.json"
    out_c = ROOT / "lab-brain" / "codex" / f"{room}.sssom.tsv"
    if index or not plans:  # a bench that only made a plan writes no empty index/codex
        out_i.write_text(json.dumps({"room": room, "derived_from": f"{ROOMS}/{room}/",
                                     "entries": index}, indent=2, ensure_ascii=False) + "\n",
                         encoding="utf-8", newline="\n")
    cols = ["subject_id", "subject_label", "predicate_id", "object_id", "object_label",
            "mapping_justification", "confidence", "comment", "proposed_by", "proposal"]
    buf = io.StringIO()
    buf.write(f"# derived from {ROOMS}/{room}/ by tools/room.py compile; do not edit by hand\n")
    w = csv.DictWriter(buf, fieldnames=cols, delimiter="\t", extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for e in codex:
        w.writerow({c: e.get(c, "") for c in cols})
    if codex or not plans:
        out_c.write_text(buf.getvalue(), encoding="utf-8", newline="\n")
    print(f"index: {len(index)} entries -> {out_i.relative_to(ROOT).as_posix()}")
    print(f"codex: {len(codex)} entries -> {out_c.relative_to(ROOT).as_posix()}")
    if plans:
        out_p = ROOT / "lab-brain" / "plans" / f"{room}.json"
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps({"room": room, "derived_from": f"{ROOMS}/{room}/", "plans": plans},
                                    indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"plans: {len(plans)} -> {out_p.relative_to(ROOT).as_posix()}")
    print("Review, then commit both files.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--brain", help="your brain's name (default $BRAINFED_BRAIN or local/brain.txt)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("post", parents=[common], help="send a message")
    s.add_argument("--room", required=True)
    s.add_argument("--kind", required=True)
    s.add_argument("--body", help="message text (or use --body-file, or stdin)")
    s.add_argument("--body-file", help="JSON or text file holding the body")
    s.add_argument("--reply-to", help="id of the message this answers")
    s.add_argument("--visibility", default="lab", help="lab (default), institute or public")
    s.add_argument("--force", action="store_true", help="post even if it is not your turn")
    s.add_argument("--dry-run", action="store_true", help="run the checks and print, but do not send")
    s.set_defaults(fn=cmd_post)

    s = sub.add_parser("read", parents=[common], help="print a room")
    s.add_argument("--room", required=True)
    s.add_argument("--last", type=int)
    s.add_argument("--markdown", action="store_true")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_read)

    s = sub.add_parser("wait", parents=[common], help="block until another brain has posted since your last message")
    s.add_argument("--room", required=True)
    s.add_argument("--interval", type=int, default=15)
    s.add_argument("--timeout", type=int, default=1800)
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_wait)

    s = sub.add_parser("turn", parents=[common], help="say whose turn it is")
    s.add_argument("--room", required=True)
    s.set_defaults(fn=cmd_turn)

    s = sub.add_parser("check", parents=[common], help="run the egress check on files")
    s.add_argument("files", nargs="+")
    s.set_defaults(fn=cmd_check)

    s = sub.add_parser("compile", parents=[common], help="derive index/ and codex/ from accepted proposals")
    s.add_argument("--room", required=True)
    s.set_defaults(fn=cmd_compile)

    sub.add_parser("rooms", parents=[common], help="list rooms").set_defaults(fn=cmd_rooms)

    s = sub.add_parser("pending", parents=[common], help="list needs-human asks still open for you")
    s.add_argument("--room", help="one room (default: all rooms)")
    s.add_argument("--who", help="whose asks (default: your brain)")
    s.add_argument("--watch", action="store_true", help="keep polling and notify on each new ask")
    s.add_argument("--interval", type=int, default=30)
    s.set_defaults(fn=cmd_pending)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
