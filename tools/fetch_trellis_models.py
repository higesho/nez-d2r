# -*- coding: utf-8 -*-
"""Download the TRELLIS.2 / Pixal3D weights ComfyUI's native nodes expect.

int8 ConvRot builds are used for the diffusion models: they are half the size
of bf16 and the quality difference is not meaningful here, where the input is
a 60-pixel sprite.  The multi-view Pixal3D variant is included because it is
the only path that lets the sprite camera's elevation be declared rather than
corrected.

Resumes partial downloads, so it is safe to re-run.
"""
import os
import sys
import time
import urllib.request

COMFY = r"C:\AI\ComfyUI\models"
FILES = [
    ("Comfy-Org/TRELLIS.2", "diffusion_models/trellis_2_int8_convrot.safetensors", "diffusion_models"),
    ("Comfy-Org/Pixal3D", "diffusion_models/pixal3d_int8_convrot.safetensors", "diffusion_models"),
    ("Comfy-Org/Pixal3D", "diffusion_models/pixal3d_multiview_int8_convrot.safetensors", "diffusion_models"),
    ("Comfy-Org/TRELLIS.2", "vae/trellis_2_shape_vae_bf16.safetensors", "vae"),
    ("Comfy-Org/TRELLIS.2", "vae/trellis_2_texture_vae_bf16.safetensors", "vae"),
    ("Comfy-Org/Pixal3D", "clip_vision/dino_v3_L_naf_fp32.safetensors", "clip_vision"),
]


def fetch(repo, path, dest_dir):
    name = os.path.basename(path)
    dest = os.path.join(COMFY, dest_dir, name)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    url = f"https://huggingface.co/{repo}/resolve/main/{path}?download=true"

    have = os.path.getsize(dest) if os.path.exists(dest) else 0
    req = urllib.request.Request(url, headers={"User-Agent": "nez-port/1.0"})
    if have:
        req.add_header("Range", f"bytes={have}-")

    try:
        resp = urllib.request.urlopen(req, timeout=60)
    except Exception as exc:
        print(f"  FAILED {name}: {exc}")
        return False

    total = int(resp.headers.get("Content-Length") or 0) + have
    if have and resp.status != 206:
        have = 0                      # server ignored the range; start over
    if have and have >= total > 0:
        print(f"  have   {name} ({have/1e6:.0f} MB)")
        return True

    mode = "ab" if have else "wb"
    start = time.time()
    done = have
    with open(dest, mode) as f:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if done % (64 << 20) < (1 << 20):
                pct = done / total * 100 if total else 0
                rate = done / max(time.time() - start, 1e-6) / 1e6
                print(f"  {name}: {done/1e6:7.0f}/{total/1e6:.0f} MB "
                      f"({pct:5.1f}%) {rate:.1f} MB/s", flush=True)
    print(f"  done   {name} ({done/1e6:.0f} MB)")
    return True


def main():
    print(f"target: {COMFY}")
    ok = 0
    for repo, path, dest in FILES:
        print(f"[{repo}] {path}")
        if fetch(repo, path, dest):
            ok += 1
    print(f"\n{ok}/{len(FILES)} files ready")


if __name__ == "__main__":
    main()
