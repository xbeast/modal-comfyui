"""Copy the saved control-panel selection to a new, authorized Modal profile."""
import argparse
import os
from pathlib import Path
import tomllib

from model_selection import PLAN_DICT, identity, migrated_path, select, workspace_loras


def verify(entries, sizes, files):
    for entry, size in zip(entries, sizes, strict=True):
        if not size or files.get(migrated_path(entry)) != size:
            raise RuntimeError(f"Size mismatch for {entry['filename']}. Selection was not activated.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="alienmafio")
    parser.add_argument("--target", required=True)
    parser.add_argument("--apply", action="store_true", help="Transfer and activate on the destination")
    args = parser.parse_args()
    if args.target == args.source:
        parser.error("Choose a different destination.")
    profiles = tomllib.loads((Path.home() / ".modal.toml").read_text())
    if any(p not in profiles for p in (args.source, args.target)):
        parser.error("Authorize each workspace with modal token new --no-activate first.")
    if any(os.getenv(k) for k in ("MODAL_TOKEN_ID", "MODAL_TOKEN_SECRET", "MODAL_CONFIG_PATH")):
        parser.error("Run with local profiles only, without Modal token or config overrides.")
    os.environ["MODAL_PROFILE"] = args.source
    import modal
    from models import models, models_ext

    plans = modal.Dict.from_name(PLAN_DICT)
    manifest = plans.get("h3-xx-v1") or []
    extras = workspace_loras({"h3-xx-v1": manifest})
    entries = select(models + models_ext + extras, plans.get("next"))
    print(f"{args.source} -> {args.target}, {len(entries)} files")
    for entry in entries:
        print(entry["model_dir"], entry["filename"])
    if not args.apply:
        return

    credentials = profiles[args.target]
    client = modal.Client.from_credentials(credentials["token_id"], credentials["token_secret"])
    source = modal.Volume.from_name("hf-hub-cache")
    source.hydrate()
    dest = modal.Volume.from_name("hf-hub-cache", create_if_missing=True, version=2, client=client)
    dest.hydrate()
    if dest.object_id == source.object_id:
        raise RuntimeError("Profiles point to the same volume.")
    target_plans = modal.Dict.from_name(PLAN_DICT, create_if_missing=True, client=client)
    active = target_plans.get("active")
    present = {f.path.lstrip("/"): f.size for f in dest.listdir("/", recursive=True)}
    if active is None and any(p.startswith(("models--", "blobs/")) for p in present):
        raise RuntimeError("Destination already has a full model cache. Choose a fresh workspace.")

    app = modal.App("comfy-selected-model-transfer")
    access = modal.Secret.from_dict({"DEST_ID": credentials["token_id"],
                                     "DEST_SECRET": credentials["token_secret"]})

    @app.function(image=modal.Image.debian_slim().add_local_python_source("model_selection"),
                  volumes={"/cache": source.read_only()}, secrets=[access], serialized=True,
                  timeout=7200, max_containers=3, memory=4096)
    def transfer(entry, existing, target_volume_id):
        import os
        import modal
        from model_selection import cached, migrated_path

        path = cached(entry)
        size = path.stat().st_size
        if existing is not None:
            if existing != size:
                raise RuntimeError(f"Unexpected existing file size for {path.name}")
            return size
        target = modal.Client.from_credentials(os.environ["DEST_ID"], os.environ["DEST_SECRET"])
        volume = modal.Volume.from_name("hf-hub-cache", client=target)
        volume.hydrate()
        if volume.object_id != target_volume_id:
            raise RuntimeError("Destination volume changed.")
        with volume.batch_upload() as upload:
            upload.put_file(path.resolve(), "/" + migrated_path(entry))
        return size

    with app.run():
        sizes = []
        tasks = [(e, present.get(migrated_path(e)), dest.object_id) for e in entries]
        for i, size in enumerate(transfer.starmap(tasks), 1):
            sizes.append(size)
            print(f"{i}/{len(entries)} checked, {sum(sizes)/1e9:.2f} GB", flush=True)
    files = {f.path.lstrip("/"): f.size for f in dest.listdir("/", recursive=True)}
    verify(entries, sizes, files)
    if target_plans.get("active") != active:
        raise RuntimeError("Destination selection changed during transfer.")
    target_plans["h3-xx-v1"] = [row for row, entry in zip(manifest, extras) if entry in entries]
    words = plans.get("lora-triggers-v1") or {}
    selected_paths = {(e["model_dir"] + "/" + (e.get("local_name") or Path(e["filename"]).name))[6:]
                      for e in entries if e["model_dir"].split("/")[0] == "loras"}
    target_plans["lora-triggers-v1"] = {k: v for k, v in words.items() if k in selected_paths}
    target_plans["active"] = [identity(e) for e in entries]
    print(f"Selection verified. The next ComfyUI deployment on {args.target} will use this list.")


if __name__ == "__main__":
    main()
