# hd_overrides

Files here are copied verbatim into the build under `data/hd/` (build_d2r33.py, `copy_hd_overrides()`),
after every generated HD file, so they win. Use it for HD files the mod must ship itself.

## Experiments on quillbear1 (official definition with no mesh), 2026-09-05

- PoC A (zip 1449, FAILED - unit stayed invisible): quillrat1's torso_lod*.model, skeleton (renamed),
  combined animations and textures copied to the paths quillbear1.json references. So either D2R does not
  load mod-supplied HD binaries at new paths, or the renamed skeleton broke internal references.
- PoC B (current): no binaries. Only `enemy/quillbear1.json` is overridden with quillrat1's definition
  (name changed), i.e. it points at quillrat1's *existing* assets. Renders -> JSON definitions are read from
  the mod and only binaries are the problem. Invisible -> character definitions are not read from the mod.
  See CURRENT_STATUS 11.31.
