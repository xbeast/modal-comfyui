import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from migrate_models import verify
from model_selection import map_lora_inputs, trigger_names
from model_selection import cached, catalog, identity, local_name, migrated_path, select, workspace_loras
from models import models, models_ext


class ModelSelectionTests(unittest.TestCase):
    def test_trigger_names_and_legacy_rows(self):
        key = "321/XXmodel.safetensors"
        names = trigger_names({key: "x/y:" + "猫" * 200, "b.safetensors": None,
                               "c.safetensors": False})
        self.assertTrue(names[key].startswith("321/XXmodel [trigger - x y"))
        self.assertLessEqual(len(Path(names[key]).name.encode()), 255)
        self.assertIn("unlisted", names["b.safetensors"])
        self.assertIn("no trigger needed", names["c.safetensors"])
        graph = {"1": {"inputs": {"lora_name": key}},
                 "2": {"inputs": {"lora_1": {"on": False, "lora": key}}}}
        map_lora_inputs(map_lora_inputs(graph, names), names)
        self.assertEqual(graph["1"]["inputs"]["lora_name"], names[key])
        self.assertEqual(graph["2"]["inputs"]["lora_1"], {"on": False, "lora": names[key]})
        with self.assertRaises(ValueError):
            trigger_names({"../bad.safetensors": "foo"})

    def test_workspace_loras(self):
        def item(path, collision=False):
            return dict(filename=path, collision=collision, revision="f" * 40)

        self.assertEqual(workspace_loras({}), [])
        rows = [item("lora/A b.safetensors"), item("1/2/V1.safetensors", True),
                item("3/4/V1.safetensors", True)]
        entries = workspace_loras({"h3-xx-v1": rows})
        self.assertEqual([e["model_dir"] + "/" + local_name(e) for e in entries],
                         ["loras/XXA b.safetensors", "loras/2/XXV1.safetensors",
                          "loras/4/XXV1.safetensors"])
        with self.assertRaises(ValueError):
            workspace_loras({"h3-xx-v1": [item("../bad.safetensors")]})
        with self.assertRaises(ValueError):
            workspace_loras({"h3-xx-v1": rows + rows})

    def test_workflows_and_shared_models(self):
        flows = {p.stem: json.loads(p.read_text(encoding="utf-8-sig"))
                 for p in Path("workflows").glob("*.json")}
        entries = models + models_ext
        with TemporaryDirectory() as root:
            result = catalog(entries, flows, root)
        self.assertEqual(len(entries), len({m["id"] for m in result["models"]}))
        self.assertEqual(set(flows), set(result["workflows"]))
        # Every listed model is used by a panel workflow, except LoRA-stack rows and the
        # files only the ComfyUI version of Simple H3 Image uses.
        ids = result["workflows"]["Simple H3 Image"]
        self.assertEqual({local_name(m) for m in select(entries, ids)}, {
            "minimax_h3_image_pruned_int8_convrot.safetensors", "qwen3vl_32b_minimax_h3-Q4_K_M.gguf",
            "minimax_h3_lynnreal_light_vae_int8_convrot.safetensors"})
        used = {i for v in result["workflows"].values() for i in v}
        unused = [m for m in result["models"] if m["id"] not in used]
        self.assertLessEqual({m["folder"] for m in unused}, {"loras", "LLM", "SEEDVR2"})

    def test_cache_layouts(self):
        e = {"repo_id": "a/b", "filename": "vae/x.bin", "model_dir": "vae"}
        with TemporaryDirectory() as root:
            repo = Path(root) / "models--a--b"
            (repo / "refs").mkdir(parents=True)
            (repo / "refs/main").write_text("abc")
            src = repo / "snapshots/abc/vae/x.bin"
            src.parent.mkdir(parents=True)
            src.write_bytes(b"abc")
            self.assertEqual(cached(e, root), src)
            ext = {"filename": "x.bin", "model_dir": "vae", "url": "example"}
            external = Path(root) / "x.bin"
            external.write_bytes(b"123")
            self.assertEqual(cached(ext, root), external)
            selected = Path(root) / migrated_path(e)
            selected.parent.mkdir(parents=True)
            selected.write_bytes(b"xyz")
            self.assertEqual(cached(e, root), selected)

    def test_incomplete_and_stale(self):
        for selection in ([], None, ["obsolete"], [identity(models[0]), "stale"]):
            with self.assertRaises(ValueError):
                select(models, selection)
        with self.assertRaises(RuntimeError):
            verify([models[0]], [42], {migrated_path(models[0]): 41})
        verify([models[0]], [42], {migrated_path(models[0]): 42})


if __name__ == "__main__":
    unittest.main()
