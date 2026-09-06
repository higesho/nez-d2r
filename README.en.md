[日本語](README.md) | English

# Nezeramontias → Diablo II: Resurrected port

A port of **Nezeramontias (Nez) 1.09**, a Japanese mod for Diablo II 1.10,
to Diablo II: Resurrected 3.3.93787.

D2R ships an official mod mechanism (the `mods/` folder and the `-mod` launch
option); this repository produces a build that uses it.

The mod's in-game text is Japanese, since that is what the original mod is.
The tooling and documentation here are bilingual.

## Status

Core gameplay runs on real hardware. The D2R behaviours discovered during the
port, and how they were handled, are recorded under `docs/`.

**What changed relative to the original Nez, and what D2R's limits make
impossible, is documented in
[docs/PORTING_NOTES.en.md](docs/PORTING_NOTES.en.md).** If something behaves
differently from the original, check there first.

Under verification or not yet handled:

- Elixir / Book of Learning / Bag of Experience (the `pSpell 3` stat limit)
- Tooltip body text for Nez's added skills (descline renumbering)
- Entering Pit Level 2 (whether D2R reads the bundled DS1)
- The Horadric Cube is fixed at 3×4, so 48 of Nez's recipes cannot run
- `Harem1.ds1` is missing

## Installing

Grab the zip from [Releases](../../releases).

1. Extract the zip
2. Copy the resulting `nez` folder into your D2R installation's `mods` folder
   (create `mods` if it does not exist)

   ```
   ...\Diablo II Resurrected\mods\nez\nez.mpq\data\...
   ```

   That layout means it is placed correctly.

3. In the Steam library, right-click D2R → Properties → Launch Options, and set
   `-mod nez -txt`

   From a shortcut instead:

   ```
   steam.exe -applaunch 2536520 -mod nez -txt
   ```

Saves use the mod's own area (`savepath: nez/`), so they stay separate from
your normal characters. Delete `mods\nez` to go back to stock D2R.

## Building it yourself

You need your own copy of the original `nez109.mpq` and a D2R 3.3.93787
installation. Neither is included in this repository.

### Repository layout

| Path | Contents |
|---|---|
| `extracted/redecoded/` | **The port's primary data.** 86 tables / 37,335 records re-decoded from Nez's compiled BIN files (`<table>.txt` plus `<table>.layout.json` column definitions) |
| `tools/` | Decoder, builder, static verifier, crash analysis |
| `hd_overrides/` | Hand-written data that overrides D2R-side definitions |
| `dist_docs/` | Read-me text bundled into the release zip (Japanese and English) |
| `docs/` | Technical records and audits of the port |

Because `extracted/redecoded/` is published, you can inspect the port's data and
track its diffs without owning `nez109.mpq`. **Building, however, needs the
artwork**, so `nez109.mpq` (expanded into `extracted/data/global/`) is still
required.

### Data you must retrieve from D2R

No Blizzard content is included in this repository. **Extract it yourself from
your own D2R installation**, into these two places.

| Destination | Source inside CASC | Approx. | Used for |
|---|---|---|---|
| `vanilla/D2R-3.3.93787/data/data/` | all of `data/data/global/excel/` | 43MB | The official txt that forms the base of the three-way merge |
| `d2r_data/data/data/hd/` | `data/hd/items/`, `data/hd/global/ui/Items/` | 4.8GB (incl. `hd/character/`) | Cross-checking HD item definitions and model names |

#### How to retrieve it

1. Get [CascView](http://www.zezula.net/en/casc/main.html) (download it
   yourself; it is not redistributable)
2. Open your D2R installation folder in CascView
3. Select the CASC paths in the table above and `Extract` them to the
   destinations in the table above
4. Confirm the `data/data/...` hierarchy is reproduced as-is

The mod side can be expanded with the bundled tool:

```bash
python tools/extract.py    # "Nez mod 1.10/nez109.mpq" → extracted/data/
```

#### How to verify it

You can reproduce the published data locally to confirm it really came from the
original BIN files. All of these take no arguments.

```bash
# 1. Regenerate the primary data from the original BIN (overwrites
#    extracted/redecoded/)
python tools/authoritative_bindec.py

# 2. Check the integrity of the decode: that every record was emitted at the
#    original's exact fixed size, and that no unresolved reference or
#    calculation placeholder leaked into the recovered TXT
python tools/verify_authoritative_redecode.py

# 3. An empty diff means the published data is reproducible, i.e. faithful
git diff --stat extracted/redecoded/
```

If step 3 shows a diff, either the published data or the decoder is wrong.
Please open an issue.

### Build and verify

```bash
python tools/build_d2r33.py        # produces build/d2r33/nez/nez.mpq
python tools/verify_d2r33_build.py # static checks (item code length, icon
                                   # counts, skill references, TC names, ...)
python tools/package_mod.py        # produces dist/nez-mod-<timestamp>.zip
```

No build that fails `verify_d2r33_build.py` is released. Passing it does not
guarantee the game will not Halt, though — see
[docs/PORTING_NOTES.en.md](docs/PORTING_NOTES.en.md) for D2R's Halt conditions.

Note that `tools/` also contains throwaway analysis scripts written during the
port. Anything not named in the steps above still has hardcoded paths and has
not been tidied up.

External projects used as reference:

- [D2MOO](https://github.com/ThePhrozenKeep/D2MOO) — reference for 1.10 runtime
  behaviour (MIT)

## Reporting a bug

Please open an issue. These make diagnosis dramatically faster:

1. **`blz-log.txt`** — in the root of your D2R installation. It is
   **overwritten on every run**, so save a copy right after the symptom
   appears. Failed asset lookups show up there as `File not found "..."`
2. The kind of symptom — will not launch / crashes at character select /
   crashes in a specific place / freezes / missing or invisible artwork /
   wrong numbers
3. Where it happened, the class and skills in use, and the item involved
4. The build timestamp of your zip (at the top of the bundled `README_EN.txt`)

Before reporting, please check "Not yet handled / known issues" and "Changes
from the original Nez" in
[docs/PORTING_NOTES.en.md](docs/PORTING_NOTES.en.md). A difference from the
original is often a deliberate change forced by a D2R limit.

## Technical notes

The substance of the port is in `docs/` and `CURRENT_STATUS.md`. If you write
D2R mods, these are the useful parts.

| Document | Contents |
|---|---|
| `docs/PORTING_NOTES.en.md` | **Changes, D2R limits, and how each was handled** (for players) |
| `docs/NEZ_BIN_AUTHORITATIVE_REDECODE.md` | Re-decoding from compiled BIN (the shipped TXT files are decoys) |
| `docs/D2R33_BUILD_IMPLEMENTATION.md` | The three-way merge build method |
| `docs/D2R33_MOD_STRUCTURE_AUDIT.md` | File structure of a D2R mod |
| `docs/NEZ_MONSTER_3D_PIPELINE.md` | How the unimplemented monsters' appearance was handled |
| `docs/AUDIT_*.md` | Audit records of the port |

D2R-specific behaviour established during this port, for other mod authors:

- D2R ignores a mod's bundled legacy DS1 files and reads its own level
  definitions. If the sizes disagree, it Halts on the room-construction width
  check
- On game creation it opens the COF for **every mode** of each monster placed
  in the level. Unlike 1.10, a missing one is a Halt
- HD animation sync needs an animdata record keyed on "alias target token +
  mode + that unit's BaseW". Without it, even the corpse freezes
- A mod's bundled `data/global` assets replace the D2R versions wholesale and
  erase 3.x additions — even when the file is byte-identical to 1.10

## Rights

- This project contains work by the original author of Nezeramontias. The mod
  has been unavailable for over ten years and no means of contact could be
  found, which is why it is published in this form. If the original author
  gets in touch, we will act on it.
- Diablo II and Diablo II: Resurrected are the property of Blizzard
  Entertainment. If they get in touch, we will act on it.
- The contents of `tools/`, `docs/`, and the decode results in
  `extracted/redecoded/` are this project's own work and are published under
  the **MIT License** ([LICENSE](LICENSE)). Copyright in the underlying data
  that was decoded remains with its original author.

Contact: please use Issues.
