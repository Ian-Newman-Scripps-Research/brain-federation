#!/usr/bin/env python
"""institute_filter.py: make the institute-tier view of a lab room, and log every cut.

The lab brain is shared inside one lab. An institute brain can see only what each
lab is willing to show the wider institute. This tool takes a room (for example a
finished bench-planning session) and writes a filtered copy plus a cut log:

  lab-brain/institute/{room}.json        the messages as the institute would see them
  lab-brain/institute/{room}.cuts.json   one row per cut: message, field, rule, book

Rules are deterministic, so the same room always filters the same way, and every
cut says why. Each cut goes to one of two "books" (the library in The Bar):
  frozen  - held at lab tier: fine inside the lab, not for the institute yet
  burning - never leaves a machine at all (the egress check should have stopped it)

Rule sources, in order:
  1. the egress denylist in room.py                      -> burning
  2. people's names: local/people.txt (one per line, git-ignored) plus patterns
     such as "Dr X", "X lab", "intern X Y"                -> frozen
  3. unpublished numbers: counts, ages, doses, effect sizes, p-values, n=  -> frozen
  4. references to experiment folders carrying names (P####_YYMMDD_slug) are
     shortened to P####_YYMMDD                            -> frozen
  5. each brain's extra rules: lab-brain/brains/{brain}/institute-rules.json,
     a list of {"pattern": regex, "replace": text, "why": text}   -> frozen
Messages already marked `institute` or `public` pass rules 2-5 untouched.

  python tools/institute_filter.py --room lab-founding [--dry-run]
  python tools/institute_filter.py --lab --room new-cohort-1      # a Lab bench
  python tools/institute_filter.py --room R --from-dir DIR      # filter local message files (tests)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import room  # noqa: E402

OUT = ROOT / "lab-brain" / "institute"
UNIT = (r"%|percent|days?|d\b|weeks?|wk|months?|mo\b|years?|yr|mice|mouse|animals|males?|females?|"
        r"cages?|stays|campaigns|fold|x\b|[unm]M|mg/kg|mg|g\b|ppm|TB|GB|frames|fps|samples|cells|genes|reads|"
        r"(?:[\w-]+\s+)?(?:day\s+)?files|recordings|sessions|litters|rats|worms")
NUM = r"[~≈]?\d+(?:[.,]\d+)?"
NUMBER_RULES = [
    ("p-value", re.compile(r"\bp\s*[<=>≤]\s*[\d.]+(?:e-?\d+)?", re.I), "p [withheld]"),
    ("sample size", re.compile(r"\bn\s*=\s*\d+", re.I), "n = [withheld]"),
    ("R squared", re.compile(r"\bR(?:²|\^?2)\s*(?:of\s*)?[=≈~]?\s*[\d.]+", re.I), "R² [withheld]"),
    # a number, a range, or a list ("16, 20 and 24 months") followed by a unit; not part of a CURIE or ID
    ("quantity", re.compile(rf"(?<![\w.:/-]){NUM}(?:\s*(?:-|–|to)\s*{NUM})?(?:\s*,\s*{NUM})*(?:,?\s*(?:and|or)\s*{NUM})?"
                            rf"\s*(?:{UNIT})(?![\w])", re.I),
     "[number withheld]"),
]
NAME_PATTERNS = [
    re.compile(r"\bDr\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?"),
    re.compile(r"\b(?:intern|postdoc|student|technician|collaborators?)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?"),
]
EXPERIMENT_SLUG = re.compile(r"\b(P\d{4}_\d{6})_[a-z0-9][a-z0-9-]*")


def load_people() -> list[re.Pattern]:
    f = ROOT / "local" / "people.txt"
    if not f.exists():
        return []
    names = [l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    return [re.compile(rf"\b{re.escape(n)}\b", re.I) for n in sorted(names, key=len, reverse=True)]


def load_brain_rules(brain: str) -> list[tuple[str, re.Pattern, str]]:
    f = ROOT / "lab-brain" / "brains" / brain / "institute-rules.json"
    if not f.exists():
        return []
    return [(r.get("why", "brain rule"), re.compile(r["pattern"]), r.get("replace", "[withheld]"))
            for r in json.loads(f.read_text(encoding="utf-8"))]


class Filter:
    def __init__(self) -> None:
        self.people = load_people()
        self.cuts: list[dict] = []
        self._brain_rules: dict[str, list] = {}

    def _cut(self, msg_id: str, path: str, rule: str, book: str, original: str) -> None:
        # The log never repeats what was cut: only its length and a short hash, so the
        # log itself can be shown at institute tier.
        self.cuts.append({"message": msg_id, "field": path, "rule": rule, "book": book,
                          "chars": len(original), "sha8": hashlib.sha256(original.encode()).hexdigest()[:8]})

    def text(self, s: str, msg_id: str, path: str, brain: str, already_wide: bool) -> str:
        for name, pat in room.DENY + room.extra_deny():
            for m in list(re.finditer(pat, s)):
                self._cut(msg_id, path, f"egress: {name}", "burning", m.group(0))
            s = re.sub(pat, "[removed]", s)
        if already_wide:
            return s

        def sub(pat: re.Pattern, rep: str, rule: str, s: str) -> str:
            def f(m: re.Match) -> str:
                self._cut(msg_id, path, rule, "frozen", m.group(0))
                return m.expand(rep) if "\\" in rep else rep
            return pat.sub(f, s)

        s = sub(EXPERIMENT_SLUG, r"\1", "experiment folder name", s)  # before names: slugs often carry them
        for p in self.people:
            s = sub(p, "[person]", "person's name", s)
        for p in NAME_PATTERNS:
            s = sub(p, "[person]", "person's name (pattern)", s)
        for rule, pat, rep in NUMBER_RULES:
            s = sub(pat, rep, f"unpublished number: {rule}", s)
        if brain not in self._brain_rules:
            self._brain_rules[brain] = load_brain_rules(brain)
        for why, pat, rep in self._brain_rules[brain]:
            s = sub(pat, rep, f"{brain} rule: {why}", s)
        return s

    def walk(self, v, msg_id: str, path: str, brain: str, wide: bool):
        if isinstance(v, str):
            return self.text(v, msg_id, path, brain, wide)
        if isinstance(v, list):
            return [self.walk(x, msg_id, f"{path}[{i}]", brain, wide) for i, x in enumerate(v)]
        if isinstance(v, dict):
            return {k: self.walk(x, msg_id, f"{path}.{k}" if path else k, brain, wide) for k, x in v.items()}
        return v

    def message(self, m: dict) -> dict:
        wide = m.get("visibility") in ("institute", "public")
        out = dict(m)
        out["body"] = self.walk(m.get("body"), m.get("id", "?"), "body", m.get("brain", "?"), wide)
        out["visibility"] = "institute"
        out["filtered_from"] = m.get("visibility", "lab")
        return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--room", required=True)
    ap.add_argument("--from-dir", help="read message JSON files from here instead of the remote branch")
    ap.add_argument("--lab", action="store_true", help="--room names a Lab bench (lab-brain/lab/benches/)")
    ap.add_argument("--dry-run", action="store_true", help="print a summary, write nothing")
    a = ap.parse_args()
    if a.from_dir:
        msgs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(a.from_dir).glob("*.json"))]
    else:
        if a.lab:
            room.ROOMS = "lab-brain/lab/benches"
        room.fetch()
        msgs = room.list_messages(room.check_room(a.room))
    f = Filter()
    filtered = [f.message(m) for m in msgs]
    by_book: dict[str, int] = {}
    by_rule: dict[str, int] = {}
    for c in f.cuts:
        by_book[c["book"]] = by_book.get(c["book"], 0) + 1
        by_rule[c["rule"]] = by_rule.get(c["rule"], 0) + 1
    print(f"{len(msgs)} messages, {len(f.cuts)} cuts: " + ", ".join(f"{n} {b}" for b, n in sorted(by_book.items())))
    for r, n in sorted(by_rule.items(), key=lambda x: -x[1]):
        print(f"  {n:4}  {r}")
    if a.dry_run:
        return
    OUT.mkdir(parents=True, exist_ok=True)
    view = {"room": a.room, "tier": "institute", "derived_from": f"{room.ROOMS}/{a.room}/",
            "note": "Derived by tools/institute_filter.py; review before sharing beyond the lab.",
            "messages": filtered}
    text = json.dumps(view, indent=2, ensure_ascii=False) + "\n"
    problems = room.egress_problems(text) if len(text.encode()) <= room.MAX_BYTES else \
        [p for p in room.egress_problems(text) if not p.startswith("larger than")]
    if problems:
        sys.exit("REFUSED: the filtered view still fails the egress check:\n  " + "\n  ".join(problems))
    (OUT / f"{a.room}.json").write_text(text, encoding="utf-8", newline="\n")
    (OUT / f"{a.room}.cuts.json").write_text(json.dumps({"room": a.room, "cuts": f.cuts}, indent=2) + "\n",
                                             encoding="utf-8", newline="\n")
    print(f"wrote lab-brain/institute/{a.room}.json and .cuts.json")


if __name__ == "__main__":
    main()
