# -*- coding: utf-8 -*-
"""Build the triage page: each cut-content monster beside its donor candidates.

The decision this page exists to serve is per-creature: edit a shipped D2R
mesh, or generate a new one.  Shape scores alone cannot make that call, so
the page puts the candidates next to the subject and lets the eye decide.
"""
import base64
import html
import json
import os
import struct

CUT_DIR = "build/monster-catalog"
OFFICIAL_DIR = "build/official-monsters"
OUT = os.path.join(CUT_DIR, "triage.html")


def png_size(path):
    with open(path, "rb") as f:
        return struct.unpack(">II", f.read(24)[16:24])


def b64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def safe(token):
    return "".join(c if c.isalnum() else f"_{ord(c):02x}" for c in token)


DARK = """
  --ground:#12151b; --panel:#191d25; --plinth:#0d1015; --edge:#2a313d;
  --ink:#dfdbd0; --ink-dim:#9aa1ad; --ink-faint:#6b7280;
  --bronze:#b0813f; --bronze-lit:#d0a05a; --steel:#6f9fba; --good:#7fae6a;
"""


def build():
    matches = json.load(open(os.path.join(CUT_DIR, "donor_matches.json"), encoding="utf-8"))
    rows = []
    for token, info in sorted(matches.items(), key=lambda kv: kv[1]["candidates"][0]["score"]):
        subject = os.path.join(CUT_DIR, f"{safe(token)}.png")
        if not os.path.exists(subject):
            continue
        cands = []
        for c in info["candidates"]:
            p = os.path.join(OFFICIAL_DIR, c["file"])
            if os.path.exists(p):
                w, h = png_size(p)
                cands.append((c, b64(p), w, h))
        if not cands:
            continue
        sw, sh = png_size(subject)
        rows.append((token, b64(subject), sw, sh, info["size"], cands,
                     info.get("needs", [])))

    cells = []
    for token, data, sw, sh, size, cands, needs in rows:
        best = cands[0][0]["score"]
        needs = html.escape(",".join(needs))
        verdict = ("近い" if best < 0.30 else "要検討" if best < 0.40 else "遠い")
        cls = ("close" if best < 0.30 else "maybe" if best < 0.40 else "far")
        cand_html = "".join(
            f'<figure class="cand{" lacking" if c.get("missing") else ""}">'
            f'<div class="plinth">'
            f'<img src="data:image/png;base64,{d}" alt="{html.escape(c["token"])}"></div>'
            f'<figcaption><span class="tok">{html.escape(c["token"])}</span>'
            f'<span class="score">{c["score"]:.3f}</span>'
            f'<span class="model">{html.escape(c["models"][0] if c["models"] else "")}</span>'
            + (f'<span class="lack">不足: {html.escape(",".join(c["missing"]))}</span>'
               if c.get("missing") else '')
            + '</figcaption></figure>'
            for c, d, w, h in cands)
        cells.append(f'''<section class="row {cls}">
  <figure class="subject"><div class="plinth big">
    <img src="data:image/png;base64,{data}" alt="{html.escape(token)}"></div>
    <figcaption><span class="tok">{html.escape(token)}</span>
    <span class="dim">{size[0]}&times;{size[1]}</span>
    <span class="verdict">{verdict}</span>
    <span class="needs">要: {needs}</span></figcaption></figure>
  <div class="cands">{cand_html}</div>
</section>''')

    close = sum(1 for r in rows if r[5][0][0]["score"] < 0.30)
    maybe = sum(1 for r in rows if 0.30 <= r[5][0][0]["score"] < 0.40)
    far = len(rows) - close - maybe

    doc = f'''<title>Kitbash Triage</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cinzel:wght@500;700&family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@400;500;600&display=swap">
<style>
:root {{
  --ground:#e9e4d8; --panel:#f4f0e7; --plinth:#d8d1c0; --edge:#c9c1ad;
  --ink:#22252b; --ink-dim:#565b65; --ink-faint:#878c96;
  --bronze:#8a6224; --bronze-lit:#6d4d1b; --steel:#38637c; --good:#4d6b3c;
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{{DARK}}} }}
:root[data-theme="dark"] {{{DARK}}}
* {{ box-sizing:border-box; }}
body {{ background:var(--ground); color:var(--ink); margin:0;
  font-family:"IBM Plex Sans",system-ui,sans-serif; line-height:1.6;
  padding:clamp(24px,4vw,56px) clamp(16px,4vw,48px) 88px; }}
.wrap {{ max-width:1240px; margin:0 auto; display:flex; flex-direction:column; gap:40px; }}
header {{ display:flex; flex-direction:column; gap:16px;
  border-bottom:1px solid var(--edge); padding-bottom:28px; }}
.eyebrow {{ font-family:"IBM Plex Mono",monospace; font-size:11px; letter-spacing:.18em;
  text-transform:uppercase; color:var(--bronze); margin:0; }}
h1 {{ font-family:Cinzel,Georgia,serif; font-size:clamp(28px,4.5vw,42px); margin:0;
  font-weight:700; text-wrap:balance; }}
.lede {{ max-width:68ch; color:var(--ink-dim); margin:0; }}
.legend {{ display:flex; gap:1px; background:var(--edge); border:1px solid var(--edge); }}
.legend div {{ background:var(--panel); padding:12px 16px; flex:1;
  display:flex; flex-direction:column; gap:2px; }}
.legend dt {{ font-family:"IBM Plex Mono",monospace; font-size:10.5px;
  letter-spacing:.12em; text-transform:uppercase; color:var(--ink-faint); }}
.legend dd {{ margin:0; font-family:Cinzel,serif; font-size:24px; font-weight:700; }}
.rows {{ display:flex; flex-direction:column; gap:1px; background:var(--edge);
  border:1px solid var(--edge); }}
.row {{ background:var(--panel); display:grid; grid-template-columns:190px 1fr;
  gap:20px; padding:16px 18px; align-items:center; }}
.row.close {{ border-left:3px solid var(--good); }}
.row.maybe {{ border-left:3px solid var(--bronze); }}
.row.far {{ border-left:3px solid var(--edge); }}
.plinth {{ background:var(--plinth); height:120px; display:flex; align-items:center;
  justify-content:center; padding:8px; }}
.plinth.big {{ height:150px; }}
.plinth img {{ max-width:100%; max-height:100%; object-fit:contain;
  image-rendering:pixelated; }}
figure {{ margin:0; }}
figcaption {{ padding-top:7px; display:flex; flex-wrap:wrap; gap:3px 8px; align-items:baseline; }}
.tok {{ font-family:"IBM Plex Mono",monospace; font-weight:600; font-size:13px; }}
.dim, .score {{ font-family:"IBM Plex Mono",monospace; font-size:11px;
  color:var(--ink-faint); font-variant-numeric:tabular-nums; }}
.model {{ font-size:11px; color:var(--steel); flex-basis:100%; }}
.needs {{ font-family:"IBM Plex Mono",monospace; font-size:10px; color:var(--ink-faint);
  flex-basis:100%; }}
.lack {{ font-size:10.5px; color:#c2703f; flex-basis:100%; }}
.cand.lacking .plinth {{ opacity:.45; }}
.verdict {{ font-size:11px; color:var(--ink-dim); flex-basis:100%; }}
.cands {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(126px,1fr)); gap:14px; }}
footer {{ border-top:1px solid var(--edge); padding-top:20px; color:var(--ink-faint);
  font-size:13px; max-width:74ch; display:flex; flex-direction:column; gap:8px; }}
footer code {{ font-family:"IBM Plex Mono",monospace; font-size:12px; color:var(--ink-dim); }}
@media (max-width:720px) {{ .row {{ grid-template-columns:1fr; }} }}
</style>
<div class="wrap">
<header>
  <p class="eyebrow">Nezeramontias &rarr; D2R &middot; modelling triage</p>
  <h1>Edit, or Build From Nothing</h1>
  <p class="lede">Each cut-content creature sits beside the shipped monsters whose
  silhouette it most resembles. Where a match is close, editing that monster's
  existing D2R mesh will beat generating one &mdash; its skeleton is already being
  reused. <strong>Donors without an attack animation are excluded outright:</strong> a
  skeleton carries its animation set, so an NPC that only stands and walks cannot host
  a monster that fights, and a mode the game asks for but cannot find is a crash, not a
  missing effect. Candidates that still lack a needed mode are marked and ranked last.</p>
  <dl class="legend">
    <div><dt>Close match</dt><dd style="color:var(--good)">{close}</dd></div>
    <div><dt>Worth a look</dt><dd style="color:var(--bronze-lit)">{maybe}</dd></div>
    <div><dt>Distant</dt><dd>{far}</dd></div>
  </dl>
</header>
<div class="rows">
{chr(10).join(cells)}
</div>
<footer>
  <p>Subjects rendered from the mod's bundled art; candidates rendered from
  <code>Patch_D2.mpq / d2exp.mpq / d2data.mpq</code>, limited to the 191 monsters
  D2R ships an HD model for. Idle animation, front view, ACT&nbsp;1 palette.</p>
  <p>Distance combines a 16&times;16 normalised occupancy grid, aspect ratio, vertical
  mass distribution and fill ratio. It is a shortlist, not a verdict &mdash; a low score
  on a pose-mismatched frame can hide a good donor, and vice versa.</p>
  <p>Required modes come from each creature's own COF files; donor modes from the same
  files in the game archives. NU stand, WL walk, RN run, A1/A2 attack, SC/S1-S4 special,
  GH hit, DD/DT death.</p>
</footer>
</div>'''
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"{OUT} ({os.path.getsize(OUT)/1e6:.2f} MB) "
          f"close={close} maybe={maybe} far={far}")


if __name__ == "__main__":
    build()
