# -*- coding: utf-8 -*-
"""Drive ComfyUI's TRELLIS.2 / Pixal3D workflow over its HTTP API.

Converts the shipped UI workflow template into the API's prompt format,
points it at one of our reference images, and waits for the GLB.  Running it
headless matters here: 56 creatures times a few seeds each is far too many to
click through, and the comparison we actually need -- TRELLIS.2 versus
Pixal3D on the same input -- is one boolean in the graph.

Usage:
  python gen3d.py IMAGE [--model trellis|pixal3d] [--seed N] [--name TAG]
"""
import argparse
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request

COMFY = "http://127.0.0.1:8188"
COMFY_ROOT = r"C:\AI\ComfyUI"
TEMPLATE = os.path.join(
    COMFY_ROOT, "venv", "Lib", "site-packages",
    "comfyui_workflow_templates_json", "templates",
    "3d_pixal3d_trellis2_image_to_model.json")
BYPASS = 4
MUTE = 2


WIDGET_TYPES = {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO", "COLOR",
                "LOAD_3D", "LOAD_3D_ANIMATION", "COMFY_DYNAMICCOMBO_V3"}

# A dynamic combo expands into several UI entries mid-array, so these nodes
# cannot be mapped positionally at all.  Their template values, read off by
# hand from the shipped workflow.
EXPLICIT = {
    # sign_mode is a dynamic combo: picking "udf" adds three required
    # sub-inputs, which the UI array carries as the three bare booleans
    # sitting between the mode and band.
    "RemeshMesh": {"resolution": 768, "sign_mode": "udf",
                   "sign_mode.qef": False,
                   "sign_mode.drop_inverted_components": False,
                   "sign_mode.drop_enclosed_components": False,
                   "band": 1, "project_back": 0, "fix_poles": False,
                   "smooth_iters": 20, "drop_small_components": 0.01,
                   "precluster_max_verts": 20000000},
}


def node_schema(object_info):
    """Per class: ordered widget names, seed-like names, and defaults.

    The UI template stores widget values positionally, so names must come
    from the server's schema.  A comma-joined type (FILE_3D_GLB,FILE_3D_OBJ,
    ...) is a multi-type link socket, not a widget, and consumes no value --
    getting that wrong shifts every later value by one.
    """
    out = {}
    for cls, info in object_info.items():
        names, seed_like, defaults = [], set(), {}
        spec = info.get("input", {})
        for group in ("required", "optional"):
            for name, definition in (spec.get(group) or {}).items():
                dtype = definition[0] if isinstance(definition, list) else definition
                opts = definition[1] if isinstance(definition, list) and len(definition) > 1 else {}
                if isinstance(dtype, list):
                    names.append(name)
                    defaults[name] = (opts.get("default") if isinstance(opts, dict) else None)
                    if defaults[name] is None and dtype:
                        defaults[name] = dtype[0]
                elif isinstance(dtype, str) and dtype in WIDGET_TYPES:
                    names.append(name)
                    if isinstance(opts, dict) and "default" in opts:
                        defaults[name] = opts["default"]
                    if name in ("seed", "noise_seed"):
                        seed_like.add(name)
        out[cls] = {"names": names, "seed": seed_like, "defaults": defaults}
    return out


def to_api_prompt(template_path, schema, overrides=None):
    """Flatten the UI graph into the {node_id: {class_type, inputs}} form.

    Bypassed and muted nodes are dropped, and links through a bypassed node
    are rewired to its upstream source so the graph stays connected.
    """
    graph = json.load(open(template_path, encoding="utf-8"))
    nodes = {n["id"]: n for n in graph["nodes"]}
    links = {l[0]: l for l in graph.get("links", [])}   # id -> [id, from, fromslot, to, toslot, type]

    def resolve(link_id, guard=0):
        """Follow a link back past any bypassed nodes."""
        if link_id is None or guard > 32:
            return None
        link = links.get(link_id)
        if not link:
            return None
        src_id, src_slot = link[1], link[2]
        src = nodes.get(src_id)
        if src is None:
            return None
        if src.get("mode") in (BYPASS, MUTE):
            # Pass through: take the input of the same type on the bypassed node.
            want = link[5]
            for inp in src.get("inputs", []) or []:
                if inp.get("type") == want:
                    return resolve(inp.get("link"), guard + 1)
            return None
        return [str(src_id), src_slot]

    prompt = {}
    mismatched = []
    for node in graph["nodes"]:
        if node.get("mode") in (BYPASS, MUTE):
            continue
        ctype = node.get("type")
        if ctype in ("Note", "MarkdownNote", "PrimitiveBoolean"):
            continue
        inputs = {}
        values = node.get("widgets_values") or []
        info = schema.get(ctype) or {"names": [], "seed": set(), "defaults": {}}
        names, seed_like = info["names"], info["seed"]
        inputs.update({k: v for k, v in info["defaults"].items() if v is not None})
        if isinstance(values, dict):
            inputs.update(values)
        else:
            # Only trust positional values when the counts line up; some nodes
            # expand a widget into several UI entries, and a silent misalign
            # writes one input's value into the next input's slot.
            expected = len(names) + sum(1 for n in names if n in seed_like)
            # A trailing UI-only control (control_after_generate, the upload
            # button) may sit past the last real widget; ignore it.
            if expected <= len(values) <= expected + 1:
                i = 0
                for name in names:
                    inputs[name] = values[i]
                    i += 1
                    if name in seed_like:
                        i += 1      # skip control_after_generate
            elif values and ctype not in EXPLICIT:
                mismatched.append((str(node["id"]), ctype, len(values), expected))
        if ctype in EXPLICIT:
            inputs.update(EXPLICIT[ctype])
        for inp in node.get("inputs", []) or []:
            src = resolve(inp.get("link"))
            if src is not None:
                inputs[inp["name"]] = src
            elif "widget" in inp and inp.get("name") not in inputs:
                pass
        prompt[str(node["id"])] = {"class_type": ctype, "inputs": inputs}

    for node_id, changes in (overrides or {}).items():
        if node_id in prompt:
            prompt[node_id]["inputs"].update(changes)
    return prompt, graph, mismatched


def post(path, payload):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(f"{COMFY}{path}", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def get(path):
    with urllib.request.urlopen(f"{COMFY}{path}", timeout=120) as r:
        return json.load(r)


def wait(prompt_id, timeout=3600):
    start = time.time()
    last = ""
    while time.time() - start < timeout:
        try:
            hist = get(f"/history/{prompt_id}")
        except Exception:
            time.sleep(3); continue
        if prompt_id in hist:
            entry = hist[prompt_id]
            status = entry.get("status", {})
            if status.get("completed"):
                return entry
            if status.get("status_str") == "error":
                for m in status.get("messages", []):
                    if m[0] == "execution_error":
                        raise RuntimeError(json.dumps(m[1], ensure_ascii=False)[:600])
                raise RuntimeError("execution failed")
        try:
            q = get("/queue")
            running = q.get("queue_running") or []
            note = f"running={len(running)} pending={len(q.get('queue_pending') or [])}"
            if note != last:
                print(f"  {note}", flush=True); last = note
        except Exception:
            pass
        time.sleep(5)
    raise TimeoutError("workflow did not finish")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--model", choices=("trellis", "pixal3d"), default="trellis")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--name", default=None)
    ap.add_argument("--dump", action="store_true", help="write the API prompt and stop")
    args = ap.parse_args()

    src = os.path.abspath(args.image)
    dest_dir = os.path.join(COMFY_ROOT, "input")
    os.makedirs(dest_dir, exist_ok=True)
    fname = os.path.basename(src)
    shutil.copy2(src, os.path.join(dest_dir, fname))

    schema = node_schema(get("/object_info"))
    prompt, graph, mismatched = to_api_prompt(TEMPLATE, schema)
    for nid, cls, got, want in mismatched:
        print(f"  note: #{nid} {cls} widget count {got} != {want}; using defaults")
    # The template's boolean picks the model: true = TRELLIS.2, false = Pixal3D.
    use_trellis = args.model == "trellis"
    for nid, node in prompt.items():
        ins = node["inputs"]
        if node["class_type"] == "LoadImage":
            ins["image"] = fname
        elif node["class_type"] == "ComfySwitchNode":
            ins["switch"] = use_trellis
        elif node["class_type"] == "KSampler":
            ins["seed"] = args.seed
        elif node["class_type"] in ("Save3DAdvanced",):
            ins["filename_prefix"] = f"3d/{args.name or os.path.splitext(fname)[0]}_{args.model}"

    if args.dump:
        out = "build/api_prompt.json"
        json.dump(prompt, open(out, "w"), ensure_ascii=False, indent=1)
        print(f"wrote {out} ({len(prompt)} nodes)")
        return

    print(f"queueing {fname} with {args.model} (seed {args.seed})")
    res = post("/prompt", {"prompt": prompt})
    if "error" in res:
        print(json.dumps(res, ensure_ascii=False, indent=1)[:2000])
        sys.exit(1)
    pid = res["prompt_id"]
    entry = wait(pid)
    print("done")
    for nid, out in (entry.get("outputs") or {}).items():
        for key, items in out.items():
            for it in items if isinstance(items, list) else []:
                if isinstance(it, dict) and it.get("filename"):
                    print(f"  {key}: {it.get('subfolder','')}/{it['filename']}")


if __name__ == "__main__":
    main()
