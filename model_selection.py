"""Stable identities and cache paths shared by the picker and migration worker."""
import hashlib
import json
from pathlib import Path, PurePosixPath

PLAN_DICT = "comfy-model-migration"


def trigger_names(words):
    """Map stable LoRA paths to display links. Keep the original cache keys."""
    import re
    names = {}
    for path, text in words.items():
        p = PurePosixPath(path)
        if p.is_absolute() or ".." in p.parts or str(p) != path or not p.suffix:
            raise ValueError("Invalid LoRA path")
        if text:
            safe = re.sub(r'[\x00-\x1f<>:"/\\|?*]', " ", text)
            tag = "trigger - " + " ".join(safe.split())
        else:
            tag = "no trigger needed" if text is False else "trigger unlisted"
        budget = 245 - len(p.name.encode())
        if budget < 12:
            raise ValueError("LoRA filename too long to annotate")
        if len(tag.encode()) > budget:
            tag = tag.encode()[:budget-3].decode("utf8", "ignore").rstrip() + "..."
        names[path] = str(p.with_name(f"{p.stem} [{tag}]{p.suffix}"))
    if len(set(v.casefold() for v in names.values())) != len(names):
        raise ValueError("LoRA trigger labels must be unique")
    return names


def map_lora_inputs(graph, names):
    """Upgrade legacy names in saved templates, including disabled rows."""
    for node in graph.values():
        inputs = node.get("inputs", {})
        for key, value in inputs.items():
            if key == "lora_name" and isinstance(value, str):
                inputs[key] = names.get(value, value)
            elif key.startswith("lora_") and isinstance(value, dict) and isinstance(value.get("lora"), str):
                value["lora"] = names.get(value["lora"], value["lora"])
    return graph


def workspace_loras(store):
    """Resolve workspace-only LoRAs without publishing filenames in Git."""
    import re
    entries = []
    names = set()
    for item in store.get("h3-xx-v1") or []:
        path = item["filename"]
        revision = item["revision"]
        if not re.fullmatch(r"[0-9a-f]{40}", revision) or not re.fullmatch(
                r"(?:[0-9]+/[0-9]+|lora)/[^/\\]+\.safetensors", path):
            raise ValueError("Invalid workspace LoRA path")
        folder = "loras"
        if item["collision"]:
            folder += "/" + path.split("/")[-2]
        name = "XX" + PurePosixPath(path).name
        key = (folder, name.casefold())
        if key in names:
            raise ValueError("Duplicate workspace LoRA name")
        names.add(key)
        entries.append(dict(repo_id="Sentinel7/h3", filename=path, revision=revision,
                            model_dir=folder, local_name=name))
    return entries


def identity(entry):
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:24]


def local_name(entry):
    return entry.get("local_name") or PurePosixPath(entry["filename"]).name


def migrated_path(entry):
    name = local_name(entry)
    if not name or name in (".", "..") or "/" in name or chr(92) in name:
        raise ValueError("Invalid model name")
    return f"selected-models/{identity(entry)}/{name}"


def select(entries, ids):
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
        raise ValueError("Select at least one model.")
    index = {identity(e): e for e in entries}
    if set(ids) - index.keys():
        raise ValueError("Some model entries changed. Reload and review the selection.")
    return [e for k, e in index.items() if k in ids]


def cached(entry, root="/cache"):
    root = Path(root)
    migrated = root / migrated_path(entry)
    if migrated.is_file():
        path = migrated
    elif "repo_id" not in entry:
        path = root / entry["filename"]
    else:
        repo = root / ("models--" + entry["repo_id"].replace("/", "--"))
        rev = entry.get("revision") or "main"
        ref = repo / "refs" / rev
        if ref.is_file():
            rev = ref.read_text().strip()
        path = repo / "snapshots" / rev / entry["filename"]
    if not path.is_file() or root.resolve() not in path.resolve().parents:
        raise FileNotFoundError(local_name(entry))
    return path


def catalog(entries, workflows, root="/cache"):
    from concurrent.futures import ThreadPoolExecutor

    def describe(e):
        try:
            size = cached(e, root).stat().st_size
        except OSError:
            size = None
        return dict(id=identity(e), name=local_name(e), folder=e["model_dir"],
                    source=e.get("repo_id", "Civitai"), size=size)

    with ThreadPoolExecutor(12) as pool:
        rows = list(pool.map(describe, entries))
    presets = {}
    for title, graph in workflows.items():
        values = {s.replace(chr(92), "/") for node in graph.values()
                  for s in node.get("inputs", {}).values() if isinstance(s, str)}
        keys = [r["id"] for r in rows if r["name"] in values or
                r["folder"] + "/" + r["name"] in values]
        if keys:
            presets[title] = keys
    return {"models": rows, "workflows": presets}
