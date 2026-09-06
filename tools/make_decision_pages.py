# -*- coding: utf-8 -*-
"""Build the two look-alike decision pages: cut-content monsters and Nez item
art, each beside its shortlisted official D2R models (front views).

The pages exist so the assignment can be decided by eye, row by row.  Each
row has radio buttons (a candidate, keep the current model, or a typed-in
model) and a note.  Choices persist in the browser (localStorage) and, when
the page is published as a claude.ai Artifact with the `db` capability, in
the artifact's shared database (collection `decisions`, one document per
subject) so the build can read them back without a copy-paste step.  The
header can also export them as JSON.

Usage: python make_decision_pages.py            -> local pages (images by path)
       python make_decision_pages.py --embed DIR -> self-contained pages for
                                                    publishing (images inlined,
                                                    no document skeleton)
Writes build/monster-catalog/decide-monsters.html and
       build/item-catalog/decide-items.html (or DIR/nez-monsters.html,
       DIR/nez-items.html with --embed).
"""
import argparse
import base64
import csv
import html
import json
import os
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build", "d2r33", "nez", "nez.mpq")
CUT_DIR = os.path.join(ROOT, "build", "monster-catalog")
OFFICIAL_DIR = os.path.join(ROOT, "build", "official-monsters")
ITEM_DIR = os.path.join(ROOT, "build", "item-catalog")
MOD_STRINGS = os.path.join(ROOT, "tools", "mod-strings.json")
REPORT = os.path.join(ROOT, "build", "d2r33", "nez", "build-report.json")
OFFICIAL_STRINGS = os.path.join(ROOT, "vanilla", "D2R-3.3.93787", "data", "data", "local", "lng", "strings")

EMBED = False


def img_src(abs_path, rel_path):
    if not EMBED:
        return rel_path
    with open(abs_path, "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


def png_size(path):
    with open(path, "rb") as f:
        return struct.unpack(">II", f.read(24)[16:24])


def safe(token):
    return "".join(c if c.isalnum() else f"_{ord(c):02x}" for c in token)


def read_tsv(path):
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        rows = list(csv.reader(f, delimiter="\t"))
    return rows[0], rows[1:]


def resolver():
    mod = {k.lower(): v for k, v in json.load(open(MOD_STRINGS, encoding="utf-8")).items()}
    aliases = {k.lower(): v.lower() for k, v in
               json.load(open(REPORT, encoding="utf-8")).get("namespaced_string_aliases", {}).items()}
    official = {}
    for fn in sorted(os.listdir(OFFICIAL_STRINGS)):
        if fn.endswith(".json"):
            data = json.load(open(os.path.join(OFFICIAL_STRINGS, fn), encoding="utf-8-sig"))
            if isinstance(data, list):
                for e in data:
                    official.setdefault(str(e.get("Key", "")).lower(), e.get("enUS", ""))

    def resolve(key):
        k = key.lower()
        k = aliases.get(k, k)
        return (mod.get(k) or official.get(k) or key).replace("Ã¿", "ÿ").split("\n")[0]
    return resolve


CSS = """
:root { --bg:#e9e4d8; --panel:#f4f0e7; --plinth:#d8d1c0; --edge:#c9c1ad; --ink:#22252b;
  --dim:#565b65; --faint:#878c96; --accent:#8a6224; --pick:#2f6f3e; --pickbg:#dcecdd; --warn:#a33a2e; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg:#12151b; --panel:#191d25;
  --plinth:#0d1015; --edge:#2a313d; --ink:#dfdbd0; --dim:#9aa1ad; --faint:#6b7280; --accent:#d0a05a;
  --pick:#8fd08a; --pickbg:#1f3a24; --warn:#e07070; } }
:root[data-theme="dark"] { --bg:#12151b; --panel:#191d25; --plinth:#0d1015; --edge:#2a313d; --ink:#dfdbd0;
  --dim:#9aa1ad; --faint:#6b7280; --accent:#d0a05a; --pick:#8fd08a; --pickbg:#1f3a24; --warn:#e07070; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--ink); font:14px/1.45 "IBM Plex Sans", system-ui, "Segoe UI", sans-serif; }
header { position:sticky; top:0; z-index:5; background:var(--panel); border-bottom:1px solid var(--edge);
  padding:8px 12px; display:flex; flex-wrap:wrap; gap:6px 14px; align-items:center; }
header h1 { font-size:16px; margin:0; letter-spacing:.01em; }
header .stat { color:var(--dim); font-variant-numeric: tabular-nums; }
header .sync { color:var(--faint); font-size:12px; }
header .sync.cloud { color:var(--pick); }
header input[type=search] { padding:6px 8px; border:1px solid var(--edge); border-radius:6px; background:var(--bg); color:var(--ink); min-width:160px; flex:1 1 160px; font-size:14px; }
header button { padding:6px 10px; border:1px solid var(--edge); border-radius:6px; background:var(--bg); color:var(--ink); cursor:pointer; font-size:13px; }
header label { color:var(--dim); white-space:nowrap; }
header .intro { flex-basis:100%; color:var(--dim); font-size:12.5px; }
main { padding: 10px 12px 60px; }
.row { display:grid; grid-template-columns: 240px 1fr; gap:12px; background:var(--panel); border:1px solid var(--edge);
  border-radius:10px; padding:10px; margin-bottom:10px; }
.row.decided { border-color:var(--pick); }
.subject { border-right:1px solid var(--edge); padding-right:12px; }
.plinth { background:var(--plinth); border-radius:8px; display:flex; align-items:center; justify-content:center; min-height:110px; padding:8px; }
.plinth img { image-rendering: pixelated; max-width:100%; max-height:200px; }
.tok { font-family: "IBM Plex Mono", ui-monospace, Consolas, monospace; font-weight:600; color:var(--accent); }
.dim { color:var(--dim); font-size:12.5px; }
.names { margin:6px 0 0; padding:0; list-style:none; font-size:13px; max-height:8.5em; overflow:auto; }
.names li { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.cands { display:grid; grid-template-columns: repeat(auto-fill, minmax(128px, 1fr)); gap:8px; align-content:start; }
.cand { border:1px solid var(--edge); border-radius:8px; padding:7px; cursor:pointer; background:var(--bg); display:flex; flex-direction:column; min-width:0; }
.cand:hover { border-color:var(--accent); }
.cand:focus-within, .cand:focus { outline:2px solid var(--accent); outline-offset:1px; }
.cand.on { border-color:var(--pick); background:var(--pickbg); box-shadow:0 0 0 1px var(--pick) inset; }
.cand .plinth { min-height:90px; }
.cand .plinth img { max-height:140px; }
.cand .lbl { font-size:12.5px; margin-top:6px; }
.cand .model { font-family: "IBM Plex Mono", ui-monospace, Consolas, monospace; font-size:11px; color:var(--dim); word-break:break-all; }
.cand .score { color:var(--faint); font-size:11px; font-variant-numeric: tabular-nums; }
.cand .miss { color:var(--warn); font-size:11px; }
.cand input[type=radio] { position:absolute; opacity:0; width:0; height:0; }
.other { display:flex; flex-direction:column; gap:6px; grid-column: span 2; }
.other input[type=text], .note { padding:6px 7px; border:1px solid var(--edge); border-radius:6px; background:var(--bg); color:var(--ink); width:100%; font-size:13px; }
.badge { display:inline-block; font-size:11px; font-weight:600; letter-spacing:.04em; text-transform:uppercase;
  padding:2px 8px; border-radius:4px; margin-bottom:6px; }
.badge.nez { background:var(--accent); color:var(--panel); }
.badge.d2r { background:var(--plinth); color:var(--dim); border:1px solid var(--edge); }
.pill { display:inline-block; font-size:10.5px; padding:0 6px; border-radius:9px; background:var(--plinth); color:var(--dim); margin-right:5px; vertical-align:1px; }
.pill.same { background:var(--pickbg); color:var(--pick); }
.cands-head { grid-column: 1 / -1; font-size:12.5px; color:var(--dim); display:flex; align-items:center; gap:8px; }
.cands-head .badge { margin:0; }
.subject .plinth { border:2px solid var(--accent); }
.current { font-size:12px; margin-top:6px; }
.current .model { font-family: "IBM Plex Mono", ui-monospace, Consolas, monospace; color:var(--dim); word-break:break-all; }
dialog { background:var(--panel); color:var(--ink); border:1px solid var(--edge); border-radius:10px; max-width:720px; width:92vw; }
textarea { width:100%; height:280px; font:12px "IBM Plex Mono", ui-monospace, Consolas, monospace; background:var(--bg); color:var(--ink); border:1px solid var(--edge); }
.hidden { display:none !important; }
@media (max-width: 720px) {
  .row { grid-template-columns: 1fr; }
  .subject { border-right:0; border-bottom:1px solid var(--edge); padding-right:0; padding-bottom:10px; display:grid; grid-template-columns: 120px 1fr; gap:10px; }
  .subject .badge { grid-column: 1 / -1; justify-self:start; }
  .subject .plinth { min-height:90px; grid-row: span 3; }
  .subject .plinth img { max-height:150px; }
  .cands { grid-template-columns: repeat(2, 1fr); }
  .other { grid-column: span 2; }
}
"""

JS = """
const KEY = document.body.dataset.key;
let state = {};
try { state = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { state = {}; }
let cloud = null;            // db collection when the artifact runtime grants it
const docId = id => Array.from(id).map(c => /[A-Za-z0-9_.~:@+-]/.test(c) ? c : '_' + c.charCodeAt(0).toString(16).padStart(2, '0')).join('');
function saveLocal() { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) {} refreshStat(); }
function pushCloud(id) {
  if (!cloud) return;
  const s = state[id] || {};
  cloud.doc(docId(id)).set({ subject: id, choice: s.choice || '', model: s.model || '', note: s.note || '', updated: Date.now() })
    .catch(() => setSync(false));
}
function setChoice(id, choice) {
  state[id] = Object.assign(state[id] || {}, choice);
  saveLocal(); pushCloud(id);
  paint(document.getElementById('r-' + docId(id)));
}
function paint(row) {
  if (!row) return;
  const id = row.dataset.id, s = state[id] || {};
  row.querySelectorAll('.cand').forEach(c => c.classList.toggle('on', s.choice === c.dataset.value));
  row.classList.toggle('decided', !!s.choice);
  const other = row.querySelector('.other input[type=text]');
  if (other && s.choice === 'other' && s.model != null && other.value !== s.model) other.value = s.model;
  const note = row.querySelector('.note');
  if (note && s.note != null && note.value !== s.note) note.value = s.note;
}
function refreshStat() {
  const rows = document.querySelectorAll('.row');
  let done = 0; rows.forEach(r => { if ((state[r.dataset.id] || {}).choice) done++; });
  document.getElementById('stat').textContent = done + ' / ' + rows.length + ' 決定';
}
function setSync(ok) {
  const el = document.getElementById('sync');
  el.textContent = ok ? '保存先: 共有（Claudeが読めます）' : '保存先: この端末のみ';
  el.classList.toggle('cloud', !!ok);
}
function applyFilter() {
  const q = document.getElementById('q').value.trim().toLowerCase();
  const undecided = document.getElementById('undecided').checked;
  document.querySelectorAll('.row').forEach(r => {
    const hit = !q || r.dataset.search.includes(q);
    const und = !undecided || !(state[r.dataset.id] || {}).choice;
    r.classList.toggle('hidden', !(hit && und));
  });
}
function exportJson() {
  const out = {};
  document.querySelectorAll('.row').forEach(r => {
    const id = r.dataset.id, s = state[id]; if (!s || !s.choice) return;
    const e = { choice: s.choice };
    if (s.choice === 'other') e.model = s.model || '';
    if (s.note) e.note = s.note;
    out[id] = e;
  });
  const dlg = document.getElementById('dlg'), ta = document.getElementById('ta');
  ta.value = JSON.stringify(out, null, 1);
  dlg.showModal(); ta.select();
}
function importJson() {
  const ta = document.getElementById('ta');
  try { const data = JSON.parse(ta.value); Object.assign(state, data); saveLocal();
    Object.keys(data).forEach(pushCloud);
    document.querySelectorAll('.row').forEach(paint); document.getElementById('dlg').close(); }
  catch (e) { alert('JSONとして読めませんでした: ' + e); }
}
function upscale(img) {
  // Classic sprites are 30-120 px; show the small ones at 2x (pixelated) so
  // silhouettes can be compared without leaning in.
  if (img.naturalHeight && img.naturalHeight < 110 && img.naturalWidth < 110) {
    img.style.width = (img.naturalWidth * 2) + 'px'; img.style.height = (img.naturalHeight * 2) + 'px';
  }
}
async function connectCloud() {
  setSync(false);
  if (!window.claude || typeof window.claude.use !== 'function') return;
  let db = null;
  try { db = await window.claude.use('db'); } catch (e) { db = null; }
  if (!db) return;
  try {
    cloud = db.collection('decisions');
    cloud.onSnapshot(snap => {
      // The shared record wins over this browser's copy: it is what the
      // build reads, and other devices may have moved on.
      snap.docs.forEach(d => {
        const v = d.data(); if (!v || !v.subject) return;
        const cur = state[v.subject] || {};
        if ((v.updated || 0) >= (cur.updated || 0)) {
          state[v.subject] = { choice: v.choice || undefined, model: v.model || undefined, note: v.note || undefined, updated: v.updated || 0 };
        }
      });
      saveLocal();
      document.querySelectorAll('.row').forEach(paint);
      setSync(true);
    }, () => setSync(false));
  } catch (e) { cloud = null; setSync(false); }
}
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('img').forEach(img => { if (img.complete) upscale(img); else img.addEventListener('load', () => upscale(img)); });
  document.querySelectorAll('.row').forEach(row => {
    const id = row.dataset.id;
    row.querySelectorAll('.cand').forEach(c => {
      const pick = () => {
        const v = c.dataset.value;
        if (v === 'other') { const inp = row.querySelector('.other input[type=text]'); setChoice(id, {choice:'other', model: inp.value, updated: Date.now()}); inp.focus(); }
        else setChoice(id, {choice: v, updated: Date.now()});
      };
      c.addEventListener('click', pick);
      c.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
    });
    const other = row.querySelector('.other input[type=text]');
    if (other) other.addEventListener('input', () => setChoice(id, {choice:'other', model: other.value, updated: Date.now()}));
    const note = row.querySelector('.note');
    if (note) note.addEventListener('change', () => { state[id] = Object.assign(state[id] || {}, {note: note.value, updated: Date.now()}); saveLocal(); pushCloud(id); });
    paint(row);
  });
  document.getElementById('q').addEventListener('input', applyFilter);
  document.getElementById('undecided').addEventListener('change', applyFilter);
  document.getElementById('export').addEventListener('click', exportJson);
  document.getElementById('import').addEventListener('click', importJson);
  document.getElementById('clear').addEventListener('click', () => {
    if (!confirm('この端末に保存した決定を全て消しますか？（共有の記録は残ります）')) return;
    state = {}; saveLocal(); document.querySelectorAll('.row').forEach(paint);
  });
  refreshStat();
  connectCloud();
});
"""

FONT_LINK = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@400;500;600&display=swap">'


def page(title, key, intro, rows_html):
    body = f"""<header><h1>{html.escape(title)}</h1><span class="stat" id="stat"></span><span class="sync" id="sync"></span>
<input type="search" id="q" placeholder="名前・トークン・モデル名で絞り込み">
<label><input type="checkbox" id="undecided"> 未決定のみ</label>
<button id="export">JSON 書き出し / 読み込み</button>
<button id="clear">この端末の記録を消す</button>
<span class="intro">{html.escape(intro)}</span></header>
<main>{rows_html}</main>
<dialog id="dlg"><p>下のJSONをコピーして渡してください（貼り付けて「読み込み」で復元もできます）。</p>
<textarea id="ta"></textarea><p><button id="import">読み込み</button> <button onclick="document.getElementById('dlg').close()">閉じる</button></p></dialog>
<script>{JS}</script>"""
    head = f"<title>{html.escape(title)}</title>{FONT_LINK}<style>{CSS}</style>"
    if EMBED:
        # The Artifact tool wraps the file in its own document skeleton; the
        # body dataset is set from script since there is no <body> tag of ours.
        return head + f"<script>document.body.dataset.key={json.dumps(key)};</script>" + body
    return (f'<!doctype html><html lang="ja"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">{head}</head>'
            f'<body data-key="{html.escape(key)}">{body}</body></html>')


def cand_card(value, img, label, model, score=None, missing=None, kind=None):
    miss = f'<div class="miss">不足モード: {html.escape(", ".join(missing))}</div>' if missing else ""
    sc = f'<div class="score">距離 {score:.3f}</div>' if score is not None else ""
    if kind is True:
        label = '<span class="pill same">同種</span>' + label
    elif kind is False:
        label = '<span class="pill">別種</span>' + label
    return (f'<label class="cand" tabindex="0" data-value="{html.escape(value)}">'
            f'<div class="plinth"><img src="{img}" loading="lazy" alt=""></div>'
            f'<div class="lbl">{label}</div><div class="model">{html.escape(model)}</div>{sc}{miss}</label>')


def other_block(current_label):
    return (f'<div class="other"><label class="cand" tabindex="0" data-value="keep"><div class="lbl">現状維持</div>'
            f'<div class="model">{html.escape(current_label)}</div></label>'
            f'<label class="cand" tabindex="0" data-value="other"><div class="lbl">その他（モデル名を入力）</div>'
            f'<input type="text" placeholder="例: fallen1 / misc/ring/ring"></label>'
            f'<input class="note" type="text" placeholder="メモ"></div>')


def monsters_page(out_path, gaps_only=False, rejected_only=False):
    matches = json.load(open(os.path.join(CUT_DIR, "donor_matches.json"), encoding="utf-8"))
    index = json.load(open(os.path.join(OFFICIAL_DIR, "index.json"), encoding="utf-8"))
    body = json.load(open(os.path.join(ROOT, "tools", "body_plan.json"), encoding="utf-8"))
    labels = body["classes"]
    decided_path = os.path.join(CUT_DIR, "db_decisions.json")
    decided = json.load(open(decided_path, encoding="utf-8")) if os.path.exists(decided_path) else {}
    imported_path = os.path.join(ROOT, "tools", "decisions", "monsters.json")
    rejected = json.load(open(imported_path, encoding="utf-8")).get("rejected", {}) if os.path.exists(imported_path) else {}
    monsters = json.load(open(os.path.join(BUILD, "data", "hd", "character", "monsters.json"), encoding="utf-8-sig"))
    low = {k.lower(): v for k, v in monsters.items()}
    resolve = resolver()
    header, rows = read_tsv(os.path.join(BUILD, "data", "global", "excel", "MonStats.txt"))
    hm = {h.lower(): i for i, h in enumerate(header)}
    by_token = {}
    for r in rows:
        tok = r[hm["code"]].strip().upper() if hm["code"] < len(r) else ""
        if tok in matches:
            mid = r[hm["id"]].strip()
            by_token.setdefault(tok, []).append((mid, resolve(r[hm["namestr"]].strip()), low.get(mid.lower(), "?")))
    out = []
    order = sorted(matches, key=lambda t: -len(by_token.get(t, [])))
    for tok in order:
        info = matches[tok]
        subject = os.path.join(CUT_DIR, f"{safe(tok)}.png")
        if not os.path.exists(subject):
            continue
        if gaps_only and not any(c.get("missing") for c in info["candidates"]):
            continue
        if rejected_only and tok not in rejected:
            continue
        mons = by_token.get(tok, [])
        current = sorted({m[2] for m in mons})
        names = "".join(f"<li title=\"{html.escape(m[0])}\">{html.escape(m[1])} <span class=\"dim\">({html.escape(m[2])})</span></li>" for m in mons) or "<li class=\"dim\">（このトークンを使うモンスター行なし）</li>"
        cands = []
        for c in info["candidates"]:
            meta = index.get(c["token"])
            if not meta:
                continue
            models = meta["models"]
            label = html.escape(models[0]) + (f' <span class="dim">+{len(models) - 1}</span>' if len(models) > 1 else "")
            cls = labels.get(c.get("body", ""), c.get("body", ""))
            cands.append(cand_card(models[0], img_src(os.path.join(OFFICIAL_DIR, meta["file"]), f"../official-monsters/{meta['file']}"),
                                   f'<span class="tok">{html.escape(c["token"])}</span> {label} <span class="dim">{html.escape(cls)}</span>',
                                   ", ".join(models[:4]), c["score"], c.get("missing") or None, kind=c.get("same_body")))
        d = decided.get(tok, {})
        chosen = d.get("model") if d.get("choice") == "other" else d.get("choice")
        rej = rejected.get(tok)
        if rej:
            decided_note = (f'<div class="current" style="color:var(--warn)">前回の決定 {html.escape(rej["model"])} は取り込み不可'
                            f'（{html.escape(rej["reason"])}）。選び直してください。</div>')
        else:
            decided_note = (f'<div class="current">前回の決定: <span class="model">{html.escape(chosen)}</span></div>'
                            if chosen and not tok.startswith("_") else "")
        wanted = [labels.get(b, b) for b in info.get("body", [])]
        body_note = ("体型: " + " › ".join(wanted)) if wanted else "体型: 未分類"
        if gaps_only:
            kind_note = "同じ体型の公式モデルを形が近い順に（レガシーのモードが無いものも含む。赤字はそのモード。HD側は全状態を持つので動作上の支障は無い見込み）"
        else:
            kind_note = ("同じ体型で、必要モードを全て持つ公式モデルを形が近い順に" if any(c.get("same_body") for c in info["candidates"])
                         else "同じ体型で必要モードを満たす公式モデルなし。必要モードを満たす他の体型を形が近い順に")
        search = " ".join([tok] + [m[1] for m in mons] + [m[2] for m in mons] + [c["token"] for c in info["candidates"]]).lower()
        out.append(
            f'<section class="row" id="r-{html.escape(safe(tok))}" data-id="{html.escape(tok)}" data-search="{html.escape(search)}">'
            f'<div class="subject"><span class="badge nez">Nez 元絵（没データ）</span><div class="plinth"><img src="{img_src(subject, safe(tok) + ".png")}" alt=""></div>'
            f'<div><span class="tok">{html.escape(tok)}</span> <span class="dim">{info["size"][0]}×{info["size"][1]} · {len(mons)}体</span>'
            f'<div class="dim">必要モード: {html.escape(" ".join(info.get("needs", [])))}</div>'
            f'<div class="dim">{html.escape(body_note)}</div></div>'
            f'<ul class="names">{names}</ul>'
            f'<div class="current">現在の割当: <span class="model">{html.escape(", ".join(current) or "-")}</span></div>'
            f'{decided_note}</div>'
            f'<div class="cands"><div class="cands-head"><span class="badge d2r">D2R 候補</span>{kind_note}（公式のクラシック元絵で表示）</div>'
            f'{"".join(cands)}{other_block(", ".join(current) or "-")}</div></section>')
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page("Nez Bestiary Lookalikes", "nez-monster-decisions-v2",
                     "橙枠＝Nezの元絵（クラシック没データ、正面）。候補は、そのモンスターが使う全モードのアニメを持つ公式モデルに限り、体型（人型・獣型・虫型…）が同じものを形が近い順に並べる。",
                     "".join(out)))
    return len(out)


def resolve_typed_model(text, pool):
    """A model typed by hand ('ring', 'misc/ring/ring') -> an official model
    path from the pool, or None when nothing official matches."""
    t = (text or "").strip().lower()
    if not t:
        return None
    for o in pool:
        m = o["model"].lower()
        if t == m or m.endswith("/" + t + ".model") or t == o["asset"].lower() or o["asset"].lower().endswith("/" + t) \
                or t == o["name"].lower() or t == o["code"].lower():
            return o["model"]
    return None


def items_page(out_path):
    data = json.load(open(os.path.join(ITEM_DIR, "item_matches.json"), encoding="utf-8"))
    pool = data["pool"]
    db_path = os.path.join(ITEM_DIR, "db_decisions.json")
    user = json.load(open(db_path, encoding="utf-8")) if os.path.exists(db_path) else {}
    user = {k: v for k, v in user.items() if not k.startswith("_")}
    # Standing instructions from the user, applied as decisions:
    #   "同種があればその最有力で決定" -> best same-kind candidate is final;
    #   a note asking for a specific kind is honoured by hand below.
    manual = {"dd_leg_guards1": ("dropped_items/gloves_l.model", "ユーザー指示: グローブを割り当てる")}
    # The two soul pictures already have purpose-built dropped units (small
    # charm plus the gold glow, add_soul_item_units); they are not up for
    # assignment.
    SOUL_ASSETS = {"redgem", "gem_greenprism"}
    HERB_MODEL = "misc/herb/herb/herb.model"
    decisions, listed = {}, []
    for g in data["groups"]:
        asset = g["asset"]
        if asset in SOUL_ASSETS:
            continue
        u = user.get(asset, {})
        chosen, source, note = None, None, u.get("note", "")
        if asset in manual:
            chosen, source = manual[asset][0], "user"
            note = manual[asset][1]
        elif u.get("choice") == "other":
            chosen = resolve_typed_model(u.get("model"), pool)
            source = "user"
            if not chosen:
                note = (note + " " if note else "") + f"入力 '{u.get('model')}' に該当する公式モデルなし"
        elif u.get("choice") and u["choice"] != "keep":
            chosen, source = u["choice"], "user"
        elif u.get("choice") == "keep":
            chosen, source = g["current_model"], "user"
        if not chosen and g.get("same_kind_available"):
            best = next(c for c in g["candidates"] if c.get("same_kind"))
            chosen, source = best["model"], "auto-same-kind"
        if not chosen:
            # User instruction (2026-09-05): everything with no same-kind
            # official model falls back to the herb.
            chosen, source = HERB_MODEL, "default-herb"
        if chosen:
            decisions[asset] = {"model": chosen, "source": source, "items": [i["code"] for i in g["items"]],
                                "names": [i["name"] for i in g["items"][:3]], "note": note}
        else:
            listed.append((g, note))
    json.dump({"_comment": "Dropped-model assignment per Nez art asset. source=user: chosen on the decision page; "
                           "auto-same-kind: best official model of the same item-type family. "
                           "Assets missing here are still undecided (see decide-items.html).",
               "decisions": decisions},
              open(os.path.join(ITEM_DIR, "item_decisions.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    out = []
    for g, note in listed:
        names = "".join(f'<li title="{html.escape(i["code"])}">{html.escape(i["name"])} <span class="dim">{html.escape(i["type"])}</span></li>' for i in g["items"][:40])
        if len(g["items"]) > 40:
            names += f'<li class="dim">…他 {len(g["items"]) - 40} 件</li>'
        cands = "".join(cand_card(c["model"], img_src(os.path.join(ITEM_DIR, c["png"]), c["png"]),
                                  f'{html.escape(c["name"])} <span class="dim">{c["w"]}×{c["h"]}</span>',
                                  c["model"], c["score"], kind=c.get("same_kind")) for c in g["candidates"])
        cur = g["current_model"] or "（定義なし → default unit）"
        note_html = f'<div class="dim">メモ: {html.escape(note)}</div>' if note else ""
        search = " ".join([g["asset"], g["cls"], cur] + [i["name"] for i in g["items"]] + [i["type"] for i in g["items"]] + [c["name"] for c in g["candidates"]] + [c["model"] for c in g["candidates"]]).lower()
        out.append(
            f'<section class="row" id="r-{html.escape(g["asset"])}" data-id="{html.escape(g["asset"])}" data-search="{html.escape(search)}">'
            f'<div class="subject"><span class="badge nez">Nez 元絵</span><div class="plinth"><img src="{img_src(os.path.join(ITEM_DIR, g["png"]), g["png"])}" alt=""></div>'
            f'<div><span class="tok">{html.escape(g["invfile"])}</span> <span class="dim">{g["w"]}×{g["h"]} · {html.escape(g["cls"])} · {len(g["items"])}種</span></div>'
            f'<ul class="names">{names}</ul>'
            f'<div class="current">現在の落下モデル: <span class="model">{html.escape(cur)}</span></div>{note_html}</div>'
            f'<div class="cands"><div class="cands-head"><span class="badge d2r">D2R 候補</span>同種の公式モデルなし。形が近いものを選出（公式のクラシック元絵で表示）</div>'
            f'{cands}{other_block(cur)}</div></section>')
    auto = sum(1 for d in decisions.values() if d["source"] == "auto-same-kind")
    byuser = sum(1 for d in decisions.values() if d["source"] == "user")
    herb = sum(1 for d in decisions.values() if d["source"] == "default-herb")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page("Nez Item Lookalikes", "nez-item-decisions-v2",
                     f"決めるのは地面に落ちたときの3Dモデル（インベントリ絵はNezのまま）。全{len(data['groups'])}枚のうち、同種の公式モデルがある{auto}枚は最有力で自動確定、"
                     f"{byuser}枚はページ上の選択で確定済み、同種の無い{herb}枚は指示により薬草（herb）で確定。残り{len(out)}枚。",
                     "".join(out) or '<p class="dim" style="padding:24px">全て確定済みです。決定は build/item-catalog/item_decisions.json にあります。</p>'))
    return len(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--embed", metavar="DIR", help="write self-contained pages for publishing into DIR")
    ap.add_argument("--gaps-only", action="store_true",
                    help="monsters page: only tokens whose candidate list gained donors once legacy-mode gaps were allowed")
    ap.add_argument("--rejected-only", action="store_true",
                    help="monsters page: only tokens whose imported decision was refused (tools/decisions/monsters.json rejected)")
    args = ap.parse_args()
    if args.embed:
        EMBED = True
        os.makedirs(args.embed, exist_ok=True)
        targets = ((lambda p: monsters_page(p, args.gaps_only, args.rejected_only), os.path.join(args.embed, "nez-monsters.html")),
                   (items_page, os.path.join(args.embed, "nez-items.html")))
    else:
        targets = ((lambda p: monsters_page(p, args.gaps_only, args.rejected_only), os.path.join(CUT_DIR, "decide-monsters.html")),
                   (items_page, os.path.join(ITEM_DIR, "decide-items.html")))
    for fn, path in targets:
        n = fn(path)
        print(f"{n} rows -> {path} ({os.path.getsize(path) // 1024} KB)")
