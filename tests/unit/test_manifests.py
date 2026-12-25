import unittest

from src.manifests import iter_assets, load_all, planned_bytes, validate_all


class ManifestTests(unittest.TestCase):
    def test_manifests_validate(self):
        errors = validate_all()
        self.assertEqual(errors, [])

    def test_selected_models_are_pinned(self):
        models = {m["id"]: m for m in load_all()["models.json"]["models"]}
        self.assertEqual(
            models["muse"]["files"][0]["filename"],
            "Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf",
        )
        self.assertEqual(
            models["qwen"]["files"][0]["filename"],
            "Qwen3.8-27B-UD-Q4_K_M.gguf",
        )
        self.assertEqual(
            models["gemma"]["files"][0]["filename"],
            "gemma-4-12b-it-Q4_K_M.gguf",
        )
        self.assertTrue(models["muse"]["revision"])
        self.assertTrue(models["qwen"]["revision"])
        self.assertTrue(models["gemma"]["revision"])

    def test_required_assets_have_urls_and_sizes(self):
        missing = []
        for asset in iter_assets():
            if asset.get("optional") or asset.get("enabled") is False:
                continue
            if not asset.get("url"):
                missing.append(asset["id"] + " url")
            if asset.get("size_bytes") in (None, 0) and asset["id"] != "llama-source":
                missing.append(asset["id"] + " size")
        self.assertEqual(missing, [])

    def test_storage_budget_is_positive(self):
        total = planned_bytes(iter_assets())
        self.assertGreater(total, 40 * 1024 ** 3)
