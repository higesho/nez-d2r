# -*- coding: utf-8 -*-
"""Repaint a sprite reference into a shaded, detailed concept-art image.

The sprite is now treated as inspiration, not ground truth: the goal is a
readable image with real volumetric shading and material detail for a 3D
generator to read, not a pixel-faithful upscale.  FLUX.1-dev img2img at a
moderate denoise keeps the rough pose and silhouette from the source while
letting the model invent plausible surface detail.

Usage: python gen2d_flux.py IMAGE --prompt "..." [--denoise 0.6] [--seed N]
"""
import argparse
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen3d import COMFY_ROOT, get, post, wait

CHECKPOINT = "flux1-dev-fp8.safetensors"
NEGATIVE_HINT = ("pixelated, flat shading, sprite, blurry, low detail, "
                 "text, watermark")


def build(image_name, prompt, denoise, seed, steps, guidance, name):
    return {
        "ckpt": {"class_type": "CheckpointLoaderSimple",
                "inputs": {"ckpt_name": CHECKPOINT}},
        "img": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "encode": {"class_type": "VAEEncode",
                  "inputs": {"pixels": ["img", 0], "vae": ["ckpt", 2]}},
        "pos_text": {"class_type": "CLIPTextEncodeFlux",
                    "inputs": {"clip": ["ckpt", 1], "clip_l": prompt,
                               "t5xxl": prompt, "guidance": guidance}},
        "pos": {"class_type": "FluxGuidance",
               "inputs": {"conditioning": ["pos_text", 0], "guidance": guidance}},
        "neg_text": {"class_type": "CLIPTextEncodeFlux",
                    "inputs": {"clip": ["ckpt", 1], "clip_l": NEGATIVE_HINT,
                               "t5xxl": NEGATIVE_HINT, "guidance": guidance}},
        "sampler": {"class_type": "KSampler",
                   "inputs": {"model": ["ckpt", 0], "positive": ["pos", 0],
                              "negative": ["neg_text", 0],
                              "latent_image": ["encode", 0],
                              "seed": seed, "steps": steps, "cfg": 1.0,
                              "sampler_name": "euler", "scheduler": "simple",
                              "denoise": denoise}},
        "decode": {"class_type": "VAEDecode",
                  "inputs": {"samples": ["sampler", 0], "vae": ["ckpt", 2]}},
        "save": {"class_type": "SaveImage",
                "inputs": {"images": ["decode", 0], "filename_prefix": f"2d/{name}"}},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--denoise", type=float, default=0.6)
    ap.add_argument("--guidance", type=float, default=3.5)
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--name", default=None)
    args = ap.parse_args()

    src = os.path.abspath(args.image)
    dest = os.path.join(COMFY_ROOT, "input")
    os.makedirs(dest, exist_ok=True)
    fname = os.path.basename(src)
    shutil.copy2(src, os.path.join(dest, fname))

    tag = args.name or os.path.splitext(fname)[0] + "_flux"
    prompt = build(fname, args.prompt, args.denoise, args.seed, args.steps,
                   args.guidance, tag)
    res = post("/prompt", {"prompt": prompt})
    if res.get("node_errors"):
        print(json.dumps(res["node_errors"], ensure_ascii=False, indent=1)[:1500])
        sys.exit(1)
    print(f"queued {fname} denoise={args.denoise} seed={args.seed}")
    entry = wait(res["prompt_id"])
    print("done")
    for out in (entry.get("outputs") or {}).values():
        for key, items in out.items():
            for it in items if isinstance(items, list) else []:
                if isinstance(it, dict) and it.get("filename"):
                    print(f"  {key}: {it['filename']}")


if __name__ == "__main__":
    main()
