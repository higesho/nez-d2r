# -*- coding: utf-8 -*-
"""Reconstruct geometry from a token's 8 sprite directions with Depth Anything 3.

Pixal3D generates a plausible solid from one view, but everything it cannot
see it invents.  We have eight real views of each creature, so this takes the
other route: DA3's multiview mode consumes all of them at once and solves for
geometric consistency and camera pose itself -- which sidesteps the problem
that sank the earlier visual-hull attempt, where the sprites' own offsets
would not resolve to a common rotation axis.

Depth also recovers concavities that a silhouette intersection never can.

Usage:
  python gen3d_da3.py DIR [--model base|small] [--ref saddle_balanced]
                          [--pose cam_dec|ray_pose] [--name TAG]
"""
import argparse
import glob
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen3d import COMFY_ROOT, get, post, wait


def build(images, model_file, mode_inputs, decimation, confidence, name):
    """A minimal graph: batch the views, run DA3, mesh it, save GLB."""
    prompt = {}
    # An autogrow input takes its entries as images.image0, images.image1, ...
    batch_inputs = {}
    for i, fname in enumerate(images):
        nid = f"load{i}"
        prompt[nid] = {"class_type": "LoadImage", "inputs": {"image": fname}}
        batch_inputs[f"images.image{i}"] = [nid, 0]
    prompt["batch"] = {"class_type": "BatchImagesNode", "inputs": batch_inputs}
    prompt["model"] = {"class_type": "LoadDA3Model",
                       "inputs": {"model_name": model_file, "weight_dtype": "default"}}
    prompt["infer"] = {"class_type": "DA3Inference",
                       "inputs": {"da3_model": ["model", 0], "image": ["batch", 0],
                                  "resolution": 1024, "resize_method": "upper_bound_resize",
                                  **mode_inputs}}
    # batch_index selects one view's depth surface, so every view has to be
    # meshed separately and merged; multiview mode has already put them in a
    # common frame, which is the whole point of using it.
    merge_inputs = {}
    for i in range(len(images)):
        nid = f"mesh{i}"
        prompt[nid] = {"class_type": "DA3GeometryToMesh",
                       "inputs": {"da3_geometry": ["infer", 0], "batch_index": i,
                                  "decimation": decimation,   # vertex stride, 1..8
                                  "discontinuity_threshold": 0.05,
                                  "confidence_threshold": confidence,
                                  "use_sky_mask": False, "texture": True}}
        merge_inputs[f"meshes.mesh{i}"] = [nid, 0]
    prompt["mesh"] = {"class_type": "MergeMeshes", "inputs": merge_inputs}
    # Save3DAdvanced wants a file handle, not a MESH; MeshToFile3D bridges.
    prompt["file"] = {"class_type": "MeshToFile3D", "inputs": {"mesh": ["mesh", 0]}}
    prompt["save"] = {"class_type": "Save3DAdvanced",
                      "inputs": {"model_3d": ["file", 0],
                                 "filename_prefix": f"3d/{name}",
                                 "viewport_state": "", "width": 1024, "height": 1024}}
    return prompt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("directory", help="folder of <token>_d0..d7.png")
    ap.add_argument("--model", choices=("base", "small"), default="base")
    ap.add_argument("--ref", default="saddle_balanced")
    ap.add_argument("--pose", choices=("cam_dec", "ray_pose"), default="cam_dec")
    ap.add_argument("--decimation", type=int, default=1,
                    help="vertex stride: 1 = full resolution, 8 = coarsest")
    ap.add_argument("--confidence", type=float, default=0.1,
                    help="drop points below this depth confidence")
    ap.add_argument("--grey", action="store_true", help="use the grey-matted views")
    ap.add_argument("--name", default=None)
    ap.add_argument("--dump", action="store_true")
    args = ap.parse_args()

    suffix = "_grey.png" if args.grey else ".png"
    files = sorted(f for f in glob.glob(os.path.join(args.directory, "*_d?" + suffix)))
    if not files:
        sys.exit(f"no views found in {args.directory}")

    dest = os.path.join(COMFY_ROOT, "input")
    os.makedirs(dest, exist_ok=True)
    names = []
    for f in files:
        shutil.copy2(f, os.path.join(dest, os.path.basename(f)))
        names.append(os.path.basename(f))
    print(f"{len(names)} views: {names[0]} .. {names[-1]}")

    model_file = f"depth_anything_3_{args.model}.safetensors"
    mode_inputs = {"mode": "multiview",
                   "mode.ref_view_strategy": args.ref,
                   "mode.pose_method": args.pose}
    tag = args.name or (os.path.basename(args.directory.rstrip("/\\")) + f"_da3_{args.model}")
    prompt = build(names, model_file, mode_inputs, args.decimation,
                   args.confidence, tag)

    if args.dump:
        json.dump(prompt, open("build/da3_prompt.json", "w"), ensure_ascii=False, indent=1)
        print("wrote build/da3_prompt.json")
        return

    res = post("/prompt", {"prompt": prompt})
    if res.get("node_errors"):
        print(json.dumps(res["node_errors"], ensure_ascii=False, indent=1)[:1500])
        sys.exit(1)
    entry = wait(res["prompt_id"])
    print("done")
    for out in (entry.get("outputs") or {}).values():
        for key, items in out.items():
            for it in items if isinstance(items, list) else []:
                if isinstance(it, dict) and it.get("filename"):
                    print(f"  {key}: {it['filename']}")


if __name__ == "__main__":
    main()
