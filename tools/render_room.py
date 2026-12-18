#!/usr/bin/env python
"""Render a representatives' room as a self-contained, chat-style HTML page.

  python tools/render_room.py --room lab-founding                 # writes local/room-lab-founding.html
  python tools/render_room.py --room lab-founding --watch         # rebuild every 15 s; the page reloads itself
  python tools/render_room.py --from-dir path/to/messages -o x.html   # render JSON files from a folder (testing)

The page shows the conversation on the left and, on the right, the index and codex
as they stand after the messages shown so far. Replay controls step through the
conversation one message at a time, for presenting. Output goes to local/
(git-ignored) by default, because a room holds lab-private content.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import room  # noqa: E402

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
__REFRESH__
<title>Room __ROOM__ · Brain Federation</title>
<style>
  :root {
    --bg: #f6f7f9; --panel: #ffffff; --ink: #1d2433; --muted: #667085; --line: #e4e7ec;
    --ok: #1f8f4e; --ok-bg: #e7f6ec; --no: #c4320a; --no-bg: #fdeee8; --open: #8a6d00; --open-bg: #fdf6d8;
    --amend: #6941c6; --amend-bg: #f1ecfd;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font: 15px/1.45 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; color: var(--ink); background: var(--bg); }
  header { display: flex; align-items: center; gap: 16px; padding: 14px 24px; background: var(--panel); border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 2; }
  header h1 { font-size: 18px; margin: 0; font-weight: 650; }
  header .sub { color: var(--muted); font-size: 13px; }
  .who { display: flex; gap: 8px; margin-left: 8px; }
  .chip { display: inline-flex; align-items: center; gap: 6px; padding: 2px 10px; border-radius: 999px; font-size: 12.5px; font-weight: 600; border: 1px solid var(--line); background: var(--panel); }
  .dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
  .controls { margin-left: auto; display: flex; gap: 6px; align-items: center; }
  .controls button { font: inherit; font-size: 13px; padding: 5px 11px; border: 1px solid var(--line); background: var(--panel); border-radius: 7px; cursor: pointer; }
  .controls button:hover { background: #f0f2f5; }
  .controls .pos { color: var(--muted); font-size: 13px; min-width: 64px; text-align: right; font-variant-numeric: tabular-nums; }
  main { display: grid; grid-template-columns: minmax(0, 1fr) 420px; gap: 20px; padding: 20px 24px; max-width: 1500px; margin: 0 auto; }
  #chat { display: flex; flex-direction: column; gap: 14px; padding-bottom: 40vh; }
  .msg { max-width: 78%; display: flex; flex-direction: column; gap: 4px; animation: in .35s ease; }
  .msg.right { align-self: flex-end; align-items: flex-end; }
  @keyframes in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
  .meta { font-size: 12px; color: var(--muted); display: flex; gap: 8px; align-items: center; }
  .meta b { color: var(--ink); }
  .kind { font-size: 11px; text-transform: uppercase; letter-spacing: .04em; font-weight: 700; padding: 1px 7px; border-radius: 5px; background: #eef0f4; color: #475467; }
  .bubble { background: var(--panel); border: 1px solid var(--line); border-left: 4px solid var(--c); border-radius: 12px; padding: 12px 14px; width: 100%; box-shadow: 0 1px 2px rgba(16,24,40,.04); }
  .msg.right .bubble { border-left: 1px solid var(--line); border-right: 4px solid var(--c); }
  .bubble p { margin: 0 0 6px; } .bubble p:last-child { margin: 0; }
  .why { color: #344054; font-style: italic; }
  .ref { font-size: 13px; color: var(--muted); border-left: 3px solid var(--line); padding-left: 8px; margin-bottom: 6px; }
  .status { font-size: 11.5px; font-weight: 700; padding: 2px 8px; border-radius: 999px; }
  .status.accepted { color: var(--ok); background: var(--ok-bg); } .status.rejected { color: var(--no); background: var(--no-bg); }
  .status.open { color: var(--open); background: var(--open-bg); } .status.amended { color: var(--amend); background: var(--amend-bg); }
  .mapping { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 14px; margin: 4px 0 8px; }
  .term { background: #f4f5f7; border: 1px solid var(--line); border-radius: 7px; padding: 3px 8px; }
  .term code { font-size: 12px; color: var(--muted); display: block; }
  .pred { font-weight: 700; color: #344054; white-space: nowrap; }
  table { border-collapse: collapse; width: 100%; font-size: 13px; }
  th, td { text-align: left; padding: 5px 6px; border-bottom: 1px solid var(--line); vertical-align: top; }
  th { color: var(--muted); font-weight: 600; font-size: 12px; }
  code { font-family: ui-monospace, "Cascadia Code", Consolas, monospace; font-size: 12.5px; }
  pre { margin: 0; white-space: pre-wrap; word-break: break-word; font-size: 12.5px; max-height: 260px; overflow: auto; }
  details summary { cursor: pointer; color: var(--muted); font-size: 13px; }
  aside { display: flex; flex-direction: column; gap: 16px; position: sticky; top: 78px; align-self: start; max-height: calc(100vh - 98px); overflow: auto; }
  .card { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; }
  .card h2 { font-size: 14px; margin: 0 0 10px; display: flex; justify-content: space-between; }
  .card h2 span { color: var(--muted); font-weight: 500; }
  .stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; text-align: center; }
  .stats div { background: #f8f9fb; border-radius: 8px; padding: 8px 4px; }
  .stats b { display: block; font-size: 20px; font-variant-numeric: tabular-nums; }
  .stats small { color: var(--muted); font-size: 11.5px; }
  .empty { color: var(--muted); font-size: 13px; }
  .fresh { animation: flash 1.6s ease; }
  @keyframes flash { from { background: #fff4c2; } to { background: transparent; } }
</style>
</head>
<body>
<header>
  <div><h1>Room <code>__ROOM__</code></h1><div class="sub" id="sub"></div></div>
  <div class="who" id="who"></div>
  <div class="controls">
    <button id="first" title="Start of replay">⏮</button>
    <button id="prev" title="Previous message">◀</button>
    <button id="play" title="Play / pause replay">▶ Replay</button>
    <button id="next" title="Next message">▶︎</button>
    <button id="all" title="Show everything">All</button>
    <span class="pos" id="pos"></span>
  </div>
</header>
<main>
  <section id="chat"></section>
  <aside>
    <div class="card"><h2>Negotiation</h2><div class="stats" id="stats"></div></div>
    <div class="card"><h2>Codex <span id="codex-n"></span></h2><div id="codex"></div></div>
    <div class="card"><h2>Index <span id="index-n"></span></h2><div id="index"></div></div>
  </aside>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const DATA = JSON.parse(document.getElementById('data').textContent);
const MSGS = DATA.messages;
const PALETTE = ['#2e6be6', '#159a6c', '#c2410c', '#7c3aed', '#be185d', '#0e7490'];
const brains = [...new Set(MSGS.map(m => m.brain))];
const color = b => PALETTE[Math.max(0, brains.indexOf(b)) % PALETTE.length];
const side = b => brains.indexOf(b) % 2 === 1 ? 'right' : 'left';
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const byId = Object.fromEntries(MSGS.map(m => [m.id, m]));
const body = m => (m.body && typeof m.body === 'object') ? m.body : {text: m.body};
const target = m => body(m).proposal || m.in_reply_to;
const time = m => (m.created || '').replace('T', ' ').replace(/\+00:00$/, ' UTC');

function verdicts(upto) {            // proposal id -> {status, by}
  const v = {};
  for (const m of MSGS.slice(0, upto)) {
    const t = target(m), p = byId[t];
    if (!p || !['propose', 'amend'].includes(p.kind) || p.brain === m.brain) continue;
    if (m.kind === 'accept') v[t] = {status: 'accepted', by: m.id};
    else if (m.kind === 'reject') v[t] = {status: 'rejected', by: m.id};
    else if (m.kind === 'amend') v[t] = {status: 'amended', by: m.id};
  }
  return v;
}

function termHTML(id, label) {
  return `<span class="term">${esc(label || id)}${label ? `<code>${esc(id)}</code>` : ''}</span>`;
}
function entryHTML(target, e) {
  if (target === 'codex') {
    const pred = (e.predicate_id || '').replace('skos:', '');
    return `<div class="mapping">${termHTML(e.subject_id, e.subject_label)}<span class="pred">— ${esc(pred)} →</span>${termHTML(e.object_id, e.object_label)}</div>` +
      `<div class="meta">confidence ${esc(e.confidence ?? '–')} · ${esc((e.mapping_justification || '').replace('semapv:', ''))}${e.comment ? ' · ' + esc(e.comment) : ''}</div>`;
  }
  return `<table><tr><th>brain</th><td>${esc(e.brain)}</td></tr><tr><th>kind</th><td><b>${esc(e.kind)}</b></td></tr>` +
    (e.description ? `<tr><th>what</th><td>${esc(e.description)}</td></tr>` : '') +
    (e.count != null ? `<tr><th>count</th><td>${esc(e.count)}</td></tr>` : '') +
    (e.id_pattern ? `<tr><th>ids</th><td><code>${esc(e.id_pattern)}</code>${e.example_id ? ` e.g. <code>${esc(e.example_id)}</code>` : ''}</td></tr>` : '') + `</table>`;
}
function summary(p) {
  const b = body(p), e = b.entry || {};
  if (b.target === 'codex') return `${e.subject_label || e.subject_id} ${(e.predicate_id || '').replace('skos:', '')} ${e.object_label || e.object_id}`;
  if (b.target === 'index') return `index: ${e.brain || p.brain} supplies ${e.kind || '?'}`;
  return p.kind + ' ' + p.id;
}

function render(m, v) {
  const b = body(m);
  let inner = '';
  if (m.kind === 'manifest') {
    inner = `<p>${esc(b.summary || '')}</p>` + (b.kinds ? `<table><tr><th>kind</th><th>count</th><th>ids</th><th>shared at</th></tr>` +
      b.kinds.map(k => `<tr><td><b>${esc(k.name)}</b></td><td>${esc(k.count ?? '')}</td><td><code>${esc(k.example_id || k.id_pattern || '')}</code></td><td>${esc(k.default_visibility || '')}</td></tr>`).join('') + `</table>` : '') +
      (b.vocabularies ? `<p class="meta" style="margin-top:8px">vocabularies: ${b.vocabularies.map(esc).join(', ')}</p>` : '');
  } else if (m.kind === 'propose' || m.kind === 'amend') {
    const st = v[m.id] ? v[m.id].status : 'open';
    if (m.kind === 'amend' && byId[target(m)]) inner += `<div class="ref">amends: ${esc(summary(byId[target(m)]))}</div>`;
    inner += `<p><span class="status ${st}">${st}</span> &nbsp;<span class="meta">${esc(b.target || '')}</span></p>` + entryHTML(b.target, b.entry || {});
    if (b.why) inner += `<p class="why" style="margin-top:8px">${esc(b.why)}</p>`;
  } else if (m.kind === 'accept' || m.kind === 'reject') {
    const p = byId[target(m)];
    if (p) inner += `<div class="ref">${esc(summary(p))}</div>`;
    inner += `<p><span class="status ${m.kind === 'accept' ? 'accepted' : 'rejected'}">${m.kind === 'accept' ? '✓ accepted' : '✗ rejected'}</span></p>`;
    if (b.why || b.text) inner += `<p class="why">${esc(b.why || b.text)}</p>`;
  } else if (m.kind === 'contribute') {
    inner = `<p>${esc(b.summary || b.text || '')}</p>` + (b.items ? `<p class="meta">${b.items.length} items</p>` : '');
  } else {
    const t = b.text ?? b.summary ?? (typeof m.body === 'string' ? m.body : null);
    inner = t != null ? `<p>${esc(t)}</p>` : '';
    const rest = Object.fromEntries(Object.entries(b).filter(([k]) => !['text', 'summary'].includes(k)));
    if (Object.keys(rest).length) inner += `<details><summary>details</summary><pre>${esc(JSON.stringify(rest, null, 2))}</pre></details>`;
  }
  return `<div class="msg ${side(m.brain)}" id="m-${esc(m.id)}" style="--c:${color(m.brain)}">
    <div class="meta"><span class="dot" style="background:${color(m.brain)}"></span><b>${esc(m.brain)}</b><span class="kind">${esc(m.kind)}</span><span>${esc(time(m))}</span></div>
    <div class="bubble">${inner}</div></div>`;
}

function sidebar(upto) {
  const v = verdicts(upto);
  const shown = MSGS.slice(0, upto);
  const props = shown.filter(m => m.kind === 'propose' || m.kind === 'amend');
  const acc = props.filter(p => v[p.id]?.status === 'accepted');
  const codex = acc.filter(p => body(p).target === 'codex'), index = acc.filter(p => body(p).target === 'index');
  const count = s => props.filter(p => (v[p.id]?.status || 'open') === s).length;
  document.getElementById('stats').innerHTML =
    [['messages', shown.length], ['accepted', count('accepted')], ['open', count('open')], ['amended or rejected', count('rejected') + count('amended')]]
      .map(([k, n]) => `<div><b>${n}</b><small>${k}</small></div>`).join('');
  document.getElementById('codex-n').textContent = codex.length ? codex.length + (codex.length === 1 ? ' mapping' : ' mappings') : '';
  document.getElementById('index-n').textContent = index.length ? index.length + (index.length === 1 ? ' entry' : ' entries') : '';
  document.getElementById('codex').innerHTML = codex.length ? `<table><tr><th>${esc(brains[0] || '')}</th><th></th><th>${esc(brains[1] || '')}</th></tr>` +
    codex.map(p => { const e = body(p).entry || {}; return `<tr class="${p === props[props.length - 1] ? 'fresh' : ''}"><td>${esc(e.subject_label || e.subject_id)}<br><code>${esc(e.subject_id)}</code></td><td class="pred">${esc((e.predicate_id || '').replace('skos:', ''))}</td><td>${esc(e.object_label || e.object_id)}<br><code>${esc(e.object_id)}</code></td></tr>`; }).join('') + `</table>`
    : '<div class="empty">No agreed mappings yet.</div>';
  document.getElementById('index').innerHTML = index.length ? `<table><tr><th>brain</th><th>supplies</th><th>count</th></tr>` +
    index.map(p => { const e = body(p).entry || {}; return `<tr><td>${esc(e.brain || p.brain)}</td><td><b>${esc(e.kind)}</b><br><span class="meta">${esc((e.description || '').slice(0, 90))}</span></td><td>${esc(e.count ?? '')}</td></tr>`; }).join('') + `</table>`
    : '<div class="empty">No agreed index entries yet.</div>';
}

let shownN = MSGS.length, timer = null;
function show(n, scroll) {
  shownN = Math.max(0, Math.min(MSGS.length, n));
  const v = verdicts(shownN);
  document.getElementById('chat').innerHTML = MSGS.slice(0, shownN).map(m => render(m, v)).join('') ||
    '<div class="empty">The room is empty.</div>';
  sidebar(shownN);
  document.getElementById('pos').textContent = `${shownN} / ${MSGS.length}`;
  if (scroll && shownN) document.getElementById('m-' + MSGS[shownN - 1].id)?.scrollIntoView({behavior: 'smooth', block: 'center'});
}
function stop() { clearInterval(timer); timer = null; document.getElementById('play').textContent = '▶ Replay'; }
document.getElementById('first').onclick = () => { stop(); show(0); window.scrollTo(0, 0); };
document.getElementById('prev').onclick = () => { stop(); show(shownN - 1, true); };
document.getElementById('next').onclick = () => { stop(); show(shownN + 1, true); };
document.getElementById('all').onclick = () => { stop(); show(MSGS.length, true); };
document.getElementById('play').onclick = () => {
  if (timer) return stop();
  if (shownN >= MSGS.length) show(0);
  document.getElementById('play').textContent = '⏸ Pause';
  timer = setInterval(() => { if (shownN >= MSGS.length) return stop(); show(shownN + 1, true); }, 2200);
};
document.addEventListener('keydown', e => {
  if (e.key === 'ArrowRight' || e.key === ' ') { e.preventDefault(); document.getElementById('next').click(); }
  if (e.key === 'ArrowLeft') document.getElementById('prev').click();
});
document.getElementById('who').innerHTML = brains.map(b => `<span class="chip"><span class="dot" style="background:${color(b)}"></span>${esc(b)}</span>`).join('');
document.getElementById('sub').textContent = `${MSGS.length} messages · rendered ${DATA.rendered}${DATA.live ? ' · live, refreshing' : ''}`;
show(MSGS.length, DATA.live);
</script>
</body>
</html>
"""


def load(args) -> list[dict]:
    if args.from_dir:
        files = sorted(Path(args.from_dir).glob("*.json"))
        return [json.loads(f.read_text(encoding="utf-8")) for f in files]
    room.fetch()
    return room.list_messages(room.check_room(args.room))


def build(args, out: Path) -> int:
    msgs = load(args)
    data = {"room": args.room or Path(args.from_dir).name, "messages": msgs, "live": bool(args.watch),
            "rendered": time.strftime("%Y-%m-%d %H:%M")}
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (TEMPLATE.replace("__DATA__", payload)
            .replace("__ROOM__", data["room"])
            .replace("__REFRESH__", f'<meta http-equiv="refresh" content="{args.interval}">' if args.watch else ""))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return len(msgs)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--room")
    ap.add_argument("--from-dir", help="render the JSON messages in this folder instead of a room")
    ap.add_argument("-o", "--out", help="output HTML (default local/room-<room>.html)")
    ap.add_argument("--watch", action="store_true", help="keep rebuilding; the page reloads itself")
    ap.add_argument("--interval", type=int, default=15)
    a = ap.parse_args()
    if not (a.room or a.from_dir):
        sys.exit("Give --room or --from-dir.")
    out = Path(a.out) if a.out else room.ROOT / "local" / f"room-{a.room or Path(a.from_dir).name}.html"
    n = build(a, out)
    print(f"{n} messages -> {out}")
    while a.watch:
        time.sleep(a.interval)
        build(a, out)


if __name__ == "__main__":
    main()
