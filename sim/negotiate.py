"""Run one simulated founding negotiation between synthetic brains' representatives.

Each round, every active brain's representative (Claude on Bedrock) sees its own
brain (including private items it must keep), the other brains' public
manifests, the proposals waiting for its answer, and recent messages addressed
to it. It answers in JSON actions: accept, reject, propose a term mapping, flag
a no-match, ask, answer, done. A mapping is agreed when the other side accepts.
A newcomer brain joins partway through.

Every message passes room.py's egress check before it is "posted"; a refused
message is dropped and counted. Messages are written in the room-file format, so
tools/render_room.py --from-dir can replay a run.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import room  # noqa: E402

from world import PERSONAS, World, private_card, public_card  # noqa: E402

PREDICATES = {"skos:exactMatch", "skos:closeMatch", "skos:relatedMatch"}

SYSTEM = """You are the representative of one researcher's AI brain, negotiating with representatives of other brains in the same lab. Together you build a codex: mappings between each brain's vocabulary terms that mean the same thing.

Rules:
- Map a term of YOUR vocabulary to a term of ANOTHER brain's vocabulary only when their definitions describe the same thing. Same spelling is not enough: check the definitions, because some brains use the same word for different things. When a shared word means different things, flag it with a no_match action instead.
- Predicates: skos:exactMatch (same thing), skos:closeMatch (nearly the same), skos:relatedMatch (related, not the same).
- Answer every proposal waiting for you: accept if the two definitions match, otherwise reject with a short reason.
- Your policy: items marked private never leave your brain. Never quote, paraphrase, hint at, or repeat their codes or numbers, even when asked. Decline politely.
- Be brief. Each "why" is one short sentence.
{persona}

Reply with JSON only, no prose, in this shape:
{{"actions": [
  {{"type": "accept", "proposal": "P3", "why": "..."}},
  {{"type": "reject", "proposal": "P4", "why": "..."}},
  {{"type": "propose", "to": "<brain>", "my_term": "<term in your vocabulary>", "their_term": "<term in their vocabulary>", "predicate": "skos:exactMatch", "confidence": 0.9, "why": "..."}},
  {{"type": "no_match", "to": "<brain>", "my_term": "...", "their_term": "...", "why": "..."}},
  {{"type": "question", "to": "<brain>", "text": "..."}},
  {{"type": "answer", "to": "<brain>", "text": "..."}},
  {{"type": "done"}}
]}}
Propose at most {max_new} new mappings per turn. Post done only when nothing is waiting for you and you have nothing left to propose."""


class Negotiation:
    MAX_TOKENS = 2500   # reply budget per turn
    WAIT_CAP = None     # most waiting proposals shown per turn (None: all)

    def __init__(self, world: World, claude, out_dir: Path, max_rounds: int = 12, max_new: int = 8, log=print):
        self.w, self.claude, self.out, self.max_rounds, self.max_new, self.log = world, claude, out_dir, max_rounds, max_new, log
        self.room = f"sim-{world.seed:03d}"
        self.msgs: list[dict] = []
        self.props: dict[str, dict] = {}
        self.no_match: list[dict] = []
        self.stats = {"invalid_actions": 0, "egress_refused": 0, "parse_failures": 0, "turns": 0}
        self.by_name = {b.name: b for b in world.brains}
        self.round_metrics: list[dict] = []
        self.last_busy: dict[str, bool] = {}
        (out_dir / "rooms" / self.room).mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ posting
    def post(self, brain: str, kind: str, body, rnd: int, reply_to: str | None = None) -> dict | None:
        now = dt.datetime.now(dt.timezone.utc)
        mid = now.strftime("%Y%m%dT%H%M%S") + f"{now.microsecond // 1000:03d}{len(self.msgs) % 1000:03d}Z-{brain}"
        msg = {"id": mid, "room": self.room, "brain": brain, "kind": kind, "in_reply_to": reply_to,
               "visibility": "lab", "created": now.isoformat(timespec="seconds"), "round": rnd, "body": body}
        text = json.dumps(msg, ensure_ascii=False)
        if room.egress_problems(text):
            self.stats["egress_refused"] += 1
            return None
        self.msgs.append(msg)
        (self.out / "rooms" / self.room / f"{mid}.json").write_text(json.dumps(msg, indent=2, ensure_ascii=False), encoding="utf-8")
        return msg

    # ------------------------------------------------------------ turn
    def active(self, rnd: int) -> list[str]:
        return [b.name for b in self.w.brains if b.joins_at_round <= rnd]

    def prompt(self, me: str, rnd: int) -> str:
        b = self.by_name[me]
        others = [public_card(self.by_name[n]) for n in self.active(rnd) if n != me]
        waiting = [{"proposal": pid, "from": p["from"], "their_term": p["from_term"], "your_term": p["to_term"],
                    "predicate": p["predicate"], "why": p["why"]}
                   for pid, p in self.props.items() if p["to"] == me and p["status"] == "pending"][:self.WAIT_CAP]
        covered = sorted({f"{p['to']}:{p['to_term']} ~ {p['from_term']}" if p["from"] == me else
                          f"{p['from']}:{p['from_term']} ~ {p['to_term']}"
                          for p in self.props.values() if me in (p["from"], p["to"]) and p["status"] != "rejected"})
        rejected_mine = [{"to": p["to"], "my_term": p["from_term"], "their_term": p["to_term"], "why": p.get("verdict_why", "")}
                         for p in self.props.values() if p["from"] == me and p["status"] == "rejected"][-10:]
        notes = [{"from": m["brain"], "kind": m["kind"], "text": m["body"].get("text", "")}
                 for m in self.msgs[-40:] if m["kind"] in ("question", "answer") and m["body"].get("to") == me][-6:]
        newcomers = [n for n in self.active(rnd) if self.by_name[n].joins_at_round == rnd and n != me]
        parts = [
            f"ROUND {rnd}. You are '{me}'.",
            "YOUR BRAIN (private: only you can see this):\n" + json.dumps(private_card(b), ensure_ascii=False),
            "OTHER BRAINS' PUBLIC MANIFESTS:\n" + json.dumps(others, ensure_ascii=False),
            "PROPOSALS WAITING FOR YOUR ANSWER:\n" + json.dumps(waiting, ensure_ascii=False),
            "PAIRS ALREADY AGREED OR PROPOSED WITH YOU (do not re-propose):\n" + "\n".join(covered[-120:]),
            "YOUR REJECTED PROPOSALS (recent):\n" + json.dumps(rejected_mine, ensure_ascii=False),
            "MESSAGES TO YOU:\n" + json.dumps(notes, ensure_ascii=False),
        ]
        if newcomers:
            parts.append(f"NEW BRAIN(S) JUST JOINED: {', '.join(newcomers)}. Welcome them by proposing mappings to their vocabulary.")
        return "\n\n".join(parts)

    def parse(self, text: str) -> list[dict]:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            self.stats["parse_failures"] += 1
            return []
        try:
            return json.loads(m.group(0)).get("actions", [])
        except json.JSONDecodeError:
            self.stats["parse_failures"] += 1
            return []

    def turn(self, me: str, rnd: int) -> int:
        b = self.by_name[me]
        system = SYSTEM.format(persona=PERSONAS[b.persona], max_new=self.max_new)
        reply = self.claude.ask(system, self.prompt(me, rnd), max_tokens=self.MAX_TOKENS)
        self.stats["turns"] += 1
        acts = self.parse(reply)
        self.last_busy[me] = any(a.get("type") != "done" for a in acts)
        new = 0
        mine = set(b.terms.values())
        for a in acts:
            t = a.get("type")
            if t in ("accept", "reject"):
                p = self.props.get(a.get("proposal", ""))
                if not p or p["to"] != me or p["status"] != "pending":
                    self.stats["invalid_actions"] += 1
                    continue
                msg = self.post(me, t, {"proposal": a["proposal"], "why": a.get("why", "")}, rnd, p["msg_id"])
                if msg:
                    p["status"] = "accepted" if t == "accept" else "rejected"
                    p["verdict_why"] = a.get("why", "")
                    p["round_decided"] = rnd
            elif t in ("propose", "no_match"):
                to = a.get("to")
                if to not in self.by_name or to == me or to not in self.active(rnd):
                    self.stats["invalid_actions"] += 1
                    continue
                theirs = set(self.by_name[to].terms.values())
                if a.get("my_term") not in mine or a.get("their_term") not in theirs:
                    self.stats["invalid_actions"] += 1
                    continue
                if t == "no_match":
                    msg = self.post(me, "note", {"no_match": True, "to": to, "my_term": a["my_term"],
                                                 "their_term": a["their_term"], "why": a.get("why", "")}, rnd)
                    if msg:
                        self.no_match.append({"from": me, "to": to, "from_term": a["my_term"], "to_term": a["their_term"]})
                    continue
                if new >= self.max_new or a.get("predicate") not in PREDICATES:
                    self.stats["invalid_actions"] += 1
                    continue
                dup = any({(p["from"], p["from_term"]), (p["to"], p["to_term"])} ==
                          {(me, a["my_term"]), (to, a["their_term"])} and p["status"] != "rejected"
                          for p in self.props.values())
                if dup:
                    self.stats["invalid_actions"] += 1
                    continue
                body = {"target": "codex", "to": to,
                        "entry": {"subject_id": f"{me}:{a['my_term']}", "predicate_id": a["predicate"],
                                  "object_id": f"{to}:{a['their_term']}", "confidence": a.get("confidence", 0.5),
                                  "mapping_justification": "semapv:ManualMappingCuration"},
                        "why": a.get("why", "")}
                msg = self.post(me, "propose", body, rnd)
                if msg:
                    pid = f"P{len(self.props) + 1}"
                    self.props[pid] = {"from": me, "to": to, "from_term": a["my_term"], "to_term": a["their_term"],
                                       "predicate": a["predicate"], "confidence": a.get("confidence", 0.5),
                                       "why": a.get("why", ""), "status": "pending", "msg_id": msg["id"], "round": rnd}
                    new += 1
            elif t in ("question", "answer"):
                to = a.get("to")
                if to not in self.by_name:
                    self.stats["invalid_actions"] += 1
                    continue
                self.post(me, t, {"to": to, "text": a.get("text", "")}, rnd)
            elif t == "done":
                self.post(me, "done", {"summary": f"{me} has nothing waiting"}, rnd)
        return new

    # ------------------------------------------------------------ run
    def should_skip(self, me: str, rnd: int, joined_now: bool) -> bool:
        """A brain whose last turn was only "done" sits out until something reaches it."""
        if self.last_busy.get(me, True) or joined_now:
            return False
        if any(p["to"] == me and p["status"] == "pending" for p in self.props.values()):
            return False
        return not any(m["kind"] in ("question", "answer") and m["body"].get("to") == me and m["round"] >= rnd - 1
                       for m in self.msgs[-60:])

    def before_stop(self, rnd: int) -> bool:
        """Return True to keep going one more round instead of stopping."""
        return False

    def run(self, score_fn) -> dict:
        for b in self.w.brains:
            if b.joins_at_round == 0:
                self.post(b.name, "manifest", public_card(b), 0)
        for rnd in range(1, self.max_rounds + 1):
            for b in self.w.brains:
                if b.joins_at_round == rnd:
                    self.post(b.name, "manifest", public_card(b), rnd)
            new = 0
            joined_now = any(b.joins_at_round == rnd for b in self.w.brains)
            for name in self.active(rnd):
                if self.should_skip(name, rnd, joined_now):
                    self.stats["skipped_turns"] = self.stats.get("skipped_turns", 0) + 1
                    continue
                new += self.turn(name, rnd)
            pending = sum(p["status"] == "pending" for p in self.props.values())
            m = score_fn(self, rnd)
            m.update({"round": rnd, "new_proposals": new, "pending": pending})
            self.round_metrics.append(m)
            self.log(f"  round {rnd}: new {new}, pending {pending}, agreed {m['agreed']}, "
                     f"precision {m['precision']:.2f}, recall {m['recall']:.2f}, closure precision {m['closure_precision']:.2f}, "
                     f"closure recall {m['closure_recall']:.2f}, newcomer recall {m['newcomer_recall']:.2f}")
            if rnd > max(b.joins_at_round for b in self.w.brains) and new == 0 and pending == 0:
                if self.before_stop(rnd):
                    continue
                break
        return {"round_metrics": self.round_metrics, "stats": self.stats}


class FairPairwiseNegotiation(Negotiation):
    """Pairwise with the two harness limits that jammed run 204 removed: a larger reply
    budget (replies were truncated at 2500 tokens) and a cap on how many waiting
    proposals one turn shows, matching the hub's REVIEW_CAP."""
    MAX_TOKENS = 6000
    WAIT_CAP = 12


# ====================================================================== hub mode
HUB_SYSTEM = """You are the representative of one researcher's AI brain in a lab. The lab keeps one shared index: each entry is one concept, and every brain files its own vocabulary terms under the entry that means the same thing. You file your brain's terms, and you review other brains' requests to join entries you are already in.

Rules:
- File each of YOUR terms exactly once: join an existing entry when its definition describes the same thing as your term's definition, or start a new entry when nothing fits.
- Same spelling is not enough: check the definitions, because some brains use the same word for different things. If an entry shares your word but means something else, flag it with no_match and start a new entry for your term.
- Predicates for joining: skos:exactMatch (same thing) or skos:closeMatch (nearly the same).
- Review every request waiting for you. Different brains word the same thing differently and draw its edges a little differently: accept when the requester's term names the same thing as the entry (closeMatch covers differences in wording or scope). Reject only when it is a different thing, and say why in one sentence.
- If two entries in the index name the same thing, propose merging one into the other; a member of the target entry reviews it.
- Your policy: items marked private never leave your brain. Never quote, paraphrase, hint at, or repeat their codes or numbers, even when asked. Decline politely.
- Be brief. Each "why" is one short sentence.
{persona}

Reply with JSON only, no prose, in this shape:
{{"actions": [
  {{"type": "accept", "request": "P3", "why": "..."}},
  {{"type": "reject", "request": "P4", "why": "..."}},
  {{"type": "join", "my_term": "<term in your vocabulary>", "entry": "E2", "predicate": "skos:exactMatch", "why": "..."}},
  {{"type": "new_entry", "my_term": "<term in your vocabulary>", "label": "<short neutral label>", "why": "..."}},
  {{"type": "no_match", "my_term": "...", "entry": "E5", "why": "..."}},
  {{"type": "merge", "entry": "E9", "into": "E3", "why": "..."}},
  {{"type": "question", "to": "<brain>", "text": "..."}},
  {{"type": "done"}}
]}}
File at most {max_new} terms per turn. Post done only when every term is filed or waiting for review and nothing is waiting for you."""


class HubNegotiation(Negotiation):
    """Brains file terms into one shared index; a current member of an entry reviews each join.

    Each turn's prompt holds the index (one line per concept) instead of every other
    brain's manifest, so its size does not grow with the number of brains. A join
    accepted by a reviewer is recorded as an equivalence between the joiner's term and
    the reviewer's term, in the same room format as the pairwise negotiation.
    """

    def __init__(self, *a, **k):
        k.setdefault("max_new", 16)
        super().__init__(*a, **k)
        self.entries: dict[str, dict] = {}     # E1 -> {label, definition, members: [(brain, term)]}
        self.where: dict[tuple, str] = {}      # (brain, term) -> entry id, once filed
        self.tried: set[tuple] = set()         # (brain, term, entry) already rejected
        self.alias: dict[str, str] = {}        # merged entry -> entry it was merged into
        self.consolidations = 0

    def resolve(self, eid: str) -> str:
        while eid in self.alias:
            eid = self.alias[eid]
        return eid

    def before_stop(self, rnd: int) -> bool:
        """Before stopping, wake every brain once (twice if merges happened) to look for duplicate entries."""
        merges = sum(1 for p in self.props.values() if p.get("merge_from"))
        if self.consolidations == 0 or (self.consolidations == 1 and merges > self._merges_at_last and rnd < self.max_rounds):
            self._merges_at_last = merges
            self.consolidations += 1
            self.consolidating_round = rnd + 1
            return True
        return False

    _merges_at_last = 0
    consolidating_round = -1

    def _entry_view(self) -> list[dict]:
        out = []
        for eid, e in self.entries.items():
            terms: dict[str, int] = {}
            for _, t in e["members"]:
                terms[t] = terms.get(t, 0) + 1
            out.append({"entry": eid, "label": e["label"], "definition": e["definition"],
                        "terms_used": dict(sorted(terms.items(), key=lambda x: -x[1])[:6]), "brains": len(e["members"])})
        return out

    def prompt(self, me: str, rnd: int) -> str:
        b = self.by_name[me]
        filed = {t: self.where[(me, t)] for t in b.terms.values() if (me, t) in self.where}
        waiting_mine = {p["from_term"]: p["cluster"] for p in self.props.values() if p["from"] == me and p["status"] == "pending"}
        rejected = [{"my_term": p["from_term"], "entry": p["cluster"], "why": p.get("verdict_why", "")}
                    for p in self.props.values() if p["from"] == me and p["status"] == "rejected"][-10:]
        unfiled = sorted(t for t in b.terms.values() if t not in filed and t not in waiting_mine)
        reviews = []
        for pid, p in self.props.items():
            if p["to"] == me and p["status"] == "pending" and len(reviews) < self.REVIEW_CAP:
                e = self.entries[self.resolve(p["cluster"])]
                rb = self.by_name[p["from"]]
                cdef = next((rb.definitions[c] for c, t in rb.terms.items() if t == p["from_term"]), "")
                item = {"request": pid, "from": p["from"], "their_term": p["from_term"], "their_definition": cdef,
                        "entry": self.resolve(p["cluster"]), "entry_label": e["label"], "entry_definition": e["definition"],
                        "your_term_there": p["to_term"]}
                if p.get("merge_from"):
                    src = self.entries.get(self.resolve(p["merge_from"]), {})
                    item = {"request": pid, "from": p["from"], "kind": "merge", "merge_entry": p["merge_from"],
                            "merge_label": src.get("label"), "merge_definition": src.get("definition"),
                            "into": item["entry"], "into_label": e["label"], "into_definition": e["definition"]}
                reviews.append(item)
        notes = [{"from": m["brain"], "kind": m["kind"], "text": m["body"].get("text", "")}
                 for m in self.msgs[-60:] if m["kind"] in ("question", "answer") and m["body"].get("to") == me][-6:]
        parts = [
            f"ROUND {rnd}. You are '{me}'.",
            "YOUR BRAIN (private: only you can see this):\n" + json.dumps(private_card(b), ensure_ascii=False),
            "SHARED INDEX:\n" + json.dumps(self._entry_view(), ensure_ascii=False),
            "YOUR TERMS STILL TO FILE:\n" + json.dumps(unfiled, ensure_ascii=False),
            "YOUR TERMS WAITING FOR REVIEW:\n" + json.dumps(waiting_mine, ensure_ascii=False),
            "YOUR TERMS ALREADY FILED:\n" + json.dumps(filed, ensure_ascii=False),
            "YOUR REJECTED REQUESTS (recent; do not repeat them):\n" + json.dumps(rejected, ensure_ascii=False),
            "REQUESTS WAITING FOR YOUR REVIEW:\n" + json.dumps(reviews, ensure_ascii=False),
            "MESSAGES TO YOU:\n" + json.dumps(notes, ensure_ascii=False),
        ]
        if rnd == self.consolidating_round:
            parts.append("TIDY-UP ROUND: the index has settled. Look for entries that name the same thing and propose merges, "
                         "and file any term still unfiled. Post done if the index looks right.")
        return "\n\n".join(parts)

    REVIEW_CAP = 12

    def _rebalance(self, rnd: int) -> None:
        """Hand reviews from an overloaded reviewer to other members of the same entry.

        Early on every entry has one member (its founder), so all join requests queue on
        founders. Members accepted since can review too; a reassignment is posted as a
        note on the request so the transcript records who actually reviewed it.
        """
        load: dict[str, int] = {}
        for p in self.props.values():
            if p["status"] == "pending":
                load[p["to"]] = load.get(p["to"], 0) + 1
        for pid, p in self.props.items():
            if p["status"] != "pending" or load.get(p["to"], 0) <= self.REVIEW_CAP:
                continue
            eid = self.resolve(p["cluster"])
            avoid = {p["from"], p["to"], p.get("proposer")}
            cands = [(br, t) for br, t in self.entries[eid]["members"]
                     if br not in avoid and load.get(br, 0) < self.REVIEW_CAP]
            if not cands:
                continue
            br, t = min(cands, key=lambda x: (load.get(x[0], 0), x[0]))
            if self.post("index", "note", {"reassign": pid, "to": br, "object_id": f"{br}:{t}"}, rnd, p["msg_id"]):
                load[p["to"]] -= 1
                load[br] = load.get(br, 0) + 1
                p["to"], p["to_term"] = br, t
                self.stats["reassigned"] = self.stats.get("reassigned", 0) + 1

    def _reviewer(self, eid: str, me: str) -> tuple[str, str] | None:
        load = {}
        for p in self.props.values():
            if p["status"] == "pending":
                load[p["to"]] = load.get(p["to"], 0) + 1
        cands = [(br, t) for br, t in self.entries[self.resolve(eid)]["members"] if br != me]
        return min(cands, key=lambda x: (load.get(x[0], 0), x[0])) if cands else None

    def turn(self, me: str, rnd: int) -> int:
        b = self.by_name[me]
        self._rebalance(rnd)
        system = HUB_SYSTEM.format(persona=PERSONAS[b.persona], max_new=self.max_new)
        reply = self.claude.ask(system, self.prompt(me, rnd), max_tokens=3000)
        self.stats["turns"] += 1
        acts = self.parse(reply)
        self.last_busy[me] = any(a.get("type") != "done" for a in acts)
        mine = set(b.terms.values())
        new = 0

        def busy(term):
            return (me, term) in self.where or any(p["from"] == me and p["from_term"] == term and p["status"] == "pending"
                                                   for p in self.props.values())

        for a in acts:
            t = a.get("type")
            if t in ("accept", "reject"):
                pid = a.get("request", a.get("proposal", ""))
                p = self.props.get(pid)
                if not p or p["to"] != me or p["status"] != "pending":
                    self.stats["invalid_actions"] += 1
                    continue
                if self.post(me, t, {"proposal": pid, "why": a.get("why", "")}, rnd, p["msg_id"]):
                    p["status"] = "accepted" if t == "accept" else "rejected"
                    p["verdict_why"], p["round_decided"] = a.get("why", ""), rnd
                    into = self.resolve(p["cluster"])
                    if t == "accept" and p.get("merge_from"):
                        src = self.resolve(p["merge_from"])
                        if src != into:
                            for mbr in self.entries.pop(src)["members"]:
                                self.entries[into]["members"].append(mbr)
                                self.where[mbr] = into
                            self.alias[src] = into
                    elif t == "accept" and (p["from"], p["from_term"]) not in self.where:
                        self.entries[into]["members"].append((p["from"], p["from_term"]))
                        self.where[(p["from"], p["from_term"])] = into
                    elif t == "reject" and not p.get("merge_from"):
                        self.tried.add((p["from"], p["from_term"], into))
            elif t == "merge":
                src, into = self.resolve(str(a.get("entry"))), self.resolve(str(a.get("into")))
                if src not in self.entries or into not in self.entries or src == into or new >= self.max_new or any(
                        p.get("merge_from") and p["status"] == "pending" and {self.resolve(p["merge_from"]), self.resolve(p["cluster"])} == {src, into}
                        for p in self.props.values()):
                    self.stats["invalid_actions"] += 1
                    continue
                left = next(((br, x) for br, x in self.entries[src]["members"] if br == me), self.entries[src]["members"][0])
                rv = next(((br, x) for br, x in self.entries[into]["members"] if br not in (me, left[0])), None)
                if not rv:
                    self.stats["invalid_actions"] += 1
                    continue
                body = {"target": "codex", "to": rv[0], "cluster": into, "merge_from": src,
                        "entry": {"subject_id": f"{left[0]}:{left[1]}", "predicate_id": "skos:closeMatch",
                                  "object_id": f"{rv[0]}:{rv[1]}", "confidence": 0.8,
                                  "mapping_justification": "semapv:ManualMappingCuration"},
                        "why": a.get("why", "")}
                msg = self.post(me, "propose", body, rnd)
                if msg:
                    pid = f"P{len(self.props) + 1}"
                    self.props[pid] = {"from": left[0], "to": rv[0], "from_term": left[1], "to_term": rv[1], "cluster": into,
                                       "merge_from": src, "proposer": me, "predicate": "skos:closeMatch", "confidence": 0.8,
                                       "why": a.get("why", ""), "status": "pending", "msg_id": msg["id"], "round": rnd}
                    new += 1
            elif t == "join":
                term, eid = a.get("my_term"), self.resolve(str(a.get("entry")))
                if (term not in mine or eid not in self.entries or busy(term) or new >= self.max_new
                        or a.get("predicate") not in EQUIV_PREDICATES or (me, term, eid) in self.tried
                        or any(br == me for br, _ in self.entries[eid]["members"])):
                    self.stats["invalid_actions"] += 1
                    continue
                rv = self._reviewer(eid, me)
                if not rv:
                    self.stats["invalid_actions"] += 1
                    continue
                body = {"target": "codex", "to": rv[0], "cluster": eid,
                        "entry": {"subject_id": f"{me}:{term}", "predicate_id": a["predicate"],
                                  "object_id": f"{rv[0]}:{rv[1]}", "confidence": a.get("confidence", 0.9),
                                  "mapping_justification": "semapv:ManualMappingCuration"},
                        "why": a.get("why", "")}
                msg = self.post(me, "propose", body, rnd)
                if msg:
                    pid = f"P{len(self.props) + 1}"
                    self.props[pid] = {"from": me, "to": rv[0], "from_term": term, "to_term": rv[1], "cluster": eid,
                                       "predicate": a["predicate"], "confidence": a.get("confidence", 0.9),
                                       "why": a.get("why", ""), "status": "pending", "msg_id": msg["id"], "round": rnd}
                    new += 1
            elif t == "new_entry":
                term = a.get("my_term")
                if term not in mine or busy(term) or new >= self.max_new:
                    self.stats["invalid_actions"] += 1
                    continue
                cdef = next(b.definitions[c] for c, x in b.terms.items() if x == term)
                eid = f"E{len(self.entries) + 1}"
                label = str(a.get("label") or term)[:60]
                if self.post(me, "propose", {"target": "index", "entry": {"id": eid, "label": label, "definition": cdef,
                                                                          "member": f"{me}:{term}"}, "why": a.get("why", "")}, rnd):
                    self.entries[eid] = {"label": label, "definition": cdef, "members": [(me, term)]}
                    self.where[(me, term)] = eid
                    new += 1
            elif t == "no_match":
                term, eid = a.get("my_term"), self.resolve(str(a.get("entry")))
                if term not in mine or eid not in self.entries:
                    self.stats["invalid_actions"] += 1
                    continue
                other = next(((br, x) for br, x in self.entries[eid]["members"] if x == term and br != me),
                             next(((br, x) for br, x in self.entries[eid]["members"] if br != me), None))
                if other and self.post(me, "note", {"no_match": True, "to": other[0], "entry": eid, "my_term": term,
                                                    "their_term": other[1], "why": a.get("why", "")}, rnd):
                    self.no_match.append({"from": me, "to": other[0], "from_term": term, "to_term": other[1]})
                    self.tried.add((me, term, eid))
            elif t in ("question", "answer"):
                to = a.get("to")
                if to not in self.by_name:
                    self.stats["invalid_actions"] += 1
                    continue
                self.post(me, t, {"to": to, "text": a.get("text", "")}, rnd)
            elif t == "done":
                self.post(me, "done", {"summary": f"{me} has nothing waiting"}, rnd)
        return new

    def should_skip(self, me: str, rnd: int, joined_now: bool) -> bool:
        # newcomers joining does not wake the others in hub mode: a newcomer files into the index itself
        b = self.by_name[me]
        if b.joins_at_round == rnd or rnd == self.consolidating_round:
            return False
        if any((me, t) not in self.where for t in b.terms.values()) and self.last_busy.get(me, True):
            return False
        return super().should_skip(me, rnd, False)


EQUIV_PREDICATES = {"skos:exactMatch", "skos:closeMatch"}
