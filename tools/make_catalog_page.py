# -*- coding: utf-8 -*-
"""Build the monster catalog page from the rendered sprites."""
import html
import json
import os
import sys

OUT = "build/monster-catalog"
KNOWN = {"0A": "Act 5 Barbarian", "13": "Trapped Soul",
         "BK": "Foul Crow", "GO": "Gorgon"}


def card(item, idx=None):
    tok = html.escape(item["token"])
    origin = f'<span class="origin">{html.escape(item["known"])}</span>' if item["known"] else ""
    num = f'<span class="idx">{idx:02d}</span>' if idx else ""
    return (
        '<figure class="cell">'
        f'<div class="plinth"><img src="data:image/png;base64,{item["b64"]}"'
        f' alt="Sprite for token {tok}" loading="lazy"></div>'
        f'<figcaption><span class="tok">{tok}</span>{num}'
        f'<span class="dim">{item["w"]}&times;{item["h"]}</span>{origin}</figcaption>'
        '</figure>'
    )


CSS_TOKENS_DARK = """
  --ground:#12151b; --panel:#191d25; --plinth:#0d1015; --edge:#2a313d;
  --ink:#dfdbd0; --ink-dim:#9aa1ad; --ink-faint:#6b7280;
  --bronze:#b0813f; --bronze-lit:#d0a05a; --steel:#6f9fba;
  --shadow:rgba(0,0,0,.55);
"""


def build():
    items = json.load(open(os.path.join(OUT, "catalog.json"), encoding="utf-8"))
    for it in items:
        it["known"] = KNOWN.get(it["token"])
    known = [i for i in items if i["known"]]
    cut = sorted([i for i in items if not i["known"]], key=lambda x: -x["area"])
    biggest = cut[0]

    head = """<title>The Bestiary Blizzard Cut</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cinzel:wght@500;700&family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@400;500;600&display=swap">
<style>
:root {
  --ground:#e9e4d8; --panel:#f4f0e7; --plinth:#d8d1c0; --edge:#c9c1ad;
  --ink:#22252b; --ink-dim:#565b65; --ink-faint:#878c96;
  --bronze:#8a6224; --bronze-lit:#6d4d1b; --steel:#38637c;
  --shadow:rgba(60,50,30,.22);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {__DARK__}
}
:root[data-theme="dark"] {__DARK__}
* { box-sizing:border-box; }
body { background:var(--ground); color:var(--ink);
  font-family:"IBM Plex Sans",system-ui,sans-serif; line-height:1.6;
  margin:0; padding:clamp(24px,5vw,60px) clamp(16px,4vw,52px) 88px; }
.wrap { max-width:1180px; margin:0 auto; display:flex; flex-direction:column; gap:54px; }
header { display:flex; flex-direction:column; gap:18px;
  border-bottom:1px solid var(--edge); padding-bottom:30px; }
.eyebrow { font-family:"IBM Plex Mono",monospace; font-size:11px; letter-spacing:.18em;
  text-transform:uppercase; color:var(--bronze); margin:0; }
h1 { font-family:Cinzel,Georgia,serif; font-weight:700; font-size:clamp(30px,5vw,46px);
  line-height:1.14; margin:0; text-wrap:balance; }
.lede { max-width:66ch; color:var(--ink-dim); font-size:16px; margin:0; }
.lede strong { color:var(--ink); font-weight:600; }
.facts { display:grid; grid-template-columns:repeat(auto-fit,minmax(148px,1fr));
  gap:1px; background:var(--edge); border:1px solid var(--edge); margin:4px 0 0; }
.fact { background:var(--panel); padding:15px 18px; display:flex; flex-direction:column; gap:3px; }
.fact dt { font-family:"IBM Plex Mono",monospace; font-size:10.5px; letter-spacing:.14em;
  text-transform:uppercase; color:var(--ink-faint); }
.fact dd { margin:0; font-family:Cinzel,Georgia,serif; font-size:25px; font-weight:700;
  color:var(--bronze-lit); font-variant-numeric:tabular-nums; }
.fact .unit { font-family:"IBM Plex Sans",sans-serif; font-size:12px; font-weight:400;
  color:var(--ink-dim); }
section { display:flex; flex-direction:column; gap:18px; }
.head { display:flex; flex-direction:column; gap:6px; }
h2 { font-family:Cinzel,Georgia,serif; font-weight:500; font-size:21px; margin:0;
  display:flex; align-items:baseline; gap:12px; flex-wrap:wrap; }
h2 .count { font-family:"IBM Plex Mono",monospace; font-size:12px; color:var(--bronze);
  letter-spacing:.07em; }
.note { color:var(--ink-dim); font-size:14px; max-width:70ch; margin:0; }
.note code { font-family:"IBM Plex Mono",monospace; font-size:12.5px; color:var(--ink); }
.grid { display:grid; gap:1px; background:var(--edge); border:1px solid var(--edge);
  grid-template-columns:repeat(auto-fill,minmax(146px,1fr)); }
.cell { margin:0; background:var(--panel); display:flex; flex-direction:column; }
.plinth { background:var(--plinth); height:148px; display:flex; align-items:center;
  justify-content:center; padding:10px; overflow:hidden; }
.plinth img { max-width:100%; max-height:100%; object-fit:contain;
  image-rendering:pixelated; filter:drop-shadow(0 3px 6px var(--shadow)); }
figcaption { padding:9px 11px 11px; display:flex; flex-wrap:wrap; align-items:baseline;
  gap:3px 8px; border-top:1px solid var(--edge); }
.tok { font-family:"IBM Plex Mono",monospace; font-weight:600; font-size:14px; color:var(--ink); }
.idx { font-family:"IBM Plex Mono",monospace; font-size:10px; color:var(--ink-faint);
  margin-left:auto; font-variant-numeric:tabular-nums; }
.dim { font-family:"IBM Plex Mono",monospace; font-size:11px; color:var(--ink-faint);
  flex-basis:100%; font-variant-numeric:tabular-nums; }
.origin { font-size:11.5px; color:var(--steel); flex-basis:100%; }
footer { border-top:1px solid var(--edge); padding-top:22px; color:var(--ink-faint);
  font-size:13px; max-width:74ch; display:flex; flex-direction:column; gap:8px; }
footer code { font-family:"IBM Plex Mono",monospace; color:var(--ink-dim); font-size:12px; }
@media (prefers-reduced-motion:reduce) { *,*::before,*::after { animation:none!important; transition:none!important; } }
</style>
""".replace("__DARK__", CSS_TOKENS_DARK)

    body = f"""<div class="wrap">
<header>
  <p class="eyebrow">Nezeramontias 1.09 &rarr; D2R 3.3 &middot; asset audit</p>
  <h1>The Bestiary Blizzard Cut</h1>
  <p class="lede">Every monster sprite bundled in the Nez mod turned out to be a
  byte-identical copy of official Diablo&nbsp;II 1.10 art &mdash; not a recolor, not a
  resize. <strong>Fifty-six of the sixty tokens are art Blizzard shipped but never
  assigned to any monster.</strong> The mod's author found that unused art and built
  custom monsters on it. Because D2R only remastered what the game actually used,
  none of these have an HD model &mdash; they are the whole of the modelling job.</p>
  <dl class="facts">
    <div class="fact"><dt>Art tokens</dt><dd>60</dd></div>
    <div class="fact"><dt>Cut content</dt><dd>56 <span class="unit">need models</span></dd></div>
    <div class="fact"><dt>Already in D2R</dt><dd>4</dd></div>
    <div class="fact"><dt>Sprite frames</dt><dd>64,714</dd></div>
  </dl>
</header>

<section>
  <div class="head">
    <h2>Cut content <span class="count">56 tokens &middot; no D2R model</span></h2>
    <p class="note">Ordered by sprite area, largest first &mdash; a rough proxy for how much
    presence a creature has on screen, and for modelling effort. Idle (NU) animation,
    direction&nbsp;0, ACT&nbsp;1 palette. Dimensions are the direction's full frame buffer
    in pixels; the largest, <code>{html.escape(biggest['token'])}</code>, is
    {biggest['w']}&times;{biggest['h']}.</p>
  </div>
  <div class="grid">{chr(10).join(card(i, n) for n, i in enumerate(cut, 1))}</div>
</section>

<section>
  <div class="head">
    <h2>Shipped monsters <span class="count">4 tokens &middot; D2R model exists</span></h2>
    <p class="note">These four belong to monsters that made it into the game, so the port
    only has to point its rows at the model D2R already ships.</p>
  </div>
  <div class="grid">{chr(10).join(card(i) for i in known)}</div>
</section>

<footer>
  <p>Rendered from <code>extracted/data/global/monsters</code> with a DCC decoder ported from
  the OpenDiablo2 reference implementation; palette from
  <code>d2data.mpq &rsaquo; data/global/palette/ACT1/pal.dat</code>.</p>
  <p>Tokens are the two-character prefixes D2 uses on disk
  (<code>&lt;token&gt;&lt;component&gt;&lt;quality&gt;&lt;mode&gt;&lt;class&gt;.dcc</code>).
  Where a token carries several component layers, the render composites them.</p>
</footer>
</div>"""

    path = os.path.join(OUT, "index.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + body)
    print(f"written {path} ({os.path.getsize(path)/1e6:.2f} MB), "
          f"{len(cut)} cut + {len(known)} shipped")


if __name__ == "__main__":
    build()
