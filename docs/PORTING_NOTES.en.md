[日本語](PORTING_NOTES.md) | English

# Changes in the port, and D2R's limits

This page describes what differs in this D2R build from the original
Nezeramontias 1.09 (for Diablo II 1.10). Please check here before reporting a
bug — a difference is often deliberate.

Section numbers (§) refer to the corresponding sections of
`CURRENT_STATUS.md`, which carries the full technical history (in Japanese).

---

## 1. The governing rule: you can add data, but not art or models

D2R's constraint is not "narrow everywhere". It is asymmetric: **the txt side
(data) is as free as 1.10, while the HD presentation side (assets) is fixed to
the official catalogue.**

This build runs with 2,821 items and 969 skills, far beyond stock D2R's 692 and
429. What cannot grow is the art and the models.

Consequently **every appearance Nez added is implemented as an alias onto an
existing official asset.** There are no free slots to register new ones.

---

## 2. D2R's limits and how each was handled

| Subject | In 1.10 | D2R's limit | How this port handles it | § |
|---|---|---|---|---|
| Item codes | 4 characters allowed | **3 characters only.** A 4-character code cannot resolve in the HD manifest, so neither its icon nor its dropped model appears | 1,365 four-character codes renumbered to three, rewriting 11,600 references | 11.24 |
| Character stats | Extensible | **ItemStatCost caps at 508 rows** (509 hangs at the connection screen). Currently exactly full | 12 Nez stats and 11 properties dropped (ones nothing else references) | 2 |
| Skill icons | Add DC6 freely | One sheet is **a single horizontal row**, max texture width 16,384px. Icons from different sheets appear side by side in places, so **all sheets must share one frame size** | Removed 32 icons for unobtainable skills to compress the shared sheet to 157 frames, then unified all 8 sheets at 102px (official is 130px) | 11.23 |
| Monster models | Add DCC to extend | `data/hd/character` is **fixed at 215 folders**; only 2 are unreferenced and neither is usable | All 56 unimplemented monsters aliased onto existing official models | 11.21 / 11.27 |
| Dropped item models | COF/DCC combined freely | A model is inseparable from its own skeleton and state machine. Hand-assembling one bursts the vertices | 244 hand-written unit definitions replaced with copies of official ones | 11.25 |
| Inventory | Extensible via inventory.txt | The HD panel is **fixed at the stock size** | Pinned to the stock layout (see "not yet handled" below) | 11.17 |
| Level presets | The bundled DS1 is used | **A mod's bundled legacy DS1 is ignored**; D2R reads its own definition. If the sizes disagree it Halts | Levels ID 13/73/93 pinned to official sizes. DS1/DT1 files that share a name with an official one are not bundled | 11.29 |
| Monster placement | Only the needed modes must exist | On game creation D2R opens the COF for **every mode**. A missing one Halts | MonStats2 mode flags reconciled against which COFs actually exist | 11.12 |
| HD animation | — | Needs an animdata record keyed on "alias target token + mode + that unit's BaseW". Without it **even the corpse freezes** | Missing records synthesised by duplication | 11.32 |
| Some official HD models | — | 80 models are **defined but have no mesh** (they render invisible) | Substituted with a related model | 11.30 |

---

## 3. Changes from the original Nez

### 3.1 Forced by D2R's limits

The table above is the list of those changes. In addition:

- Nez's **4,285 added strings** are converted to short unique keys, to stay
  within D2R's string memory limit. The displayed text is unchanged.
- **12 custom missile CelFiles** and **27 overlays** are replaced with the
  nearest official equivalents. Nez's skill effects are *close*, not identical
  (§11.28).
- **Item artwork** is Nez's DC6 upscaled 3.5× (nearest neighbour) for HD. That
  ratio matches official HD exactly: 98px per inventory cell ÷ 28px in
  classic (§11.22).

### 3.2 Deliberate design changes

The **soul counter** is the significant one.

The original incremented `unused186` through an on-kill aura, and that
increment does not work in D2R (confirmed on real hardware and by an
independent audit, §11.19–11.20). It was reimplemented on `nez_stat389b`, a
duplicate of a stat with a working track record, as a **per-kill counter**
(displayed as "Kill Count"; one shard = +1024, §11.35).

Alongside this, the raw material **Soul Shard** (`nezSoulShard`) now drops from
every monster at 1/1024. That is an addition, not present in the original
(§11.26).

**Monster souls themselves follow the original design**, dropping at 1/376 to
1/426 from each monster's TC wrapper. An earlier stage of the port concluded
"there is no drop path"; that was wrong — a 161-row offset in the decoder — and
has been fixed (§11.33).

Also:

- **Warlock**, the class added in D2R 3.3 and absent from Nez, receives the
  starting items Nez gives every class (1 Horadric Cube, 2 Medallion Shards,
  §11.15).

### 3.3 A side effect of the three-way merge (important)

This build takes official D2R 3.3 as the base and overlays Nez's changes onto
it. Any cell where Nez's value equals stock 1.10 keeps the official 3.3 value.

That means **cases where Nez deliberately preserved a 1.10 value end up at the
3.3 value instead.** The two are indistinguishable in principle. If you find a
balance difference that looks wrong, suspect this first.

---

## 4. Not yet handled / known issues

| Item | Detail |
|---|---|
| Horadric Cube fixed at 3×4 | Nez extends it to 10×8, so **48 recipes cannot be run.** Needs an HD panel definition |
| `Harem1.ds1` missing | One file for the Act 2 palace is not included |
| Tooltip text for Nez skills | descline numbers may still be the old ones; under verification |
| Elixir / Book of Learning / Bag of Experience | May be affected by the `pSpell 3` stat limit; under verification |
| Entering Pit Level 2 | Waiting on whether D2R reads the bundled DS1 |
| `cro` and `cr2` icons | They share the asset `nez/invcross`, so two of `cr2`'s icons show `cro`'s art |

Reports on the items still under verification are welcome. See "Reporting a
bug" in the README for what to include.
