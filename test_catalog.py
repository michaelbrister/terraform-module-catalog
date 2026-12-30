import json
from pathlib import Path
import tempfile
import unittest

from discover import dependencies, latest, local
from catalog import analyze, public, reports


def row(deps=None, version=""):
    return dict(version=version, deps=deps or {}, release_deps={})


class Catalog(unittest.TestCase):
    def test_stable_version(self):
        self.assertEqual(latest(["v1.9.0", "v1.10.0", "v2.0.0-beta", "v02.0.0"]), "v1.10.0")
        self.assertEqual(latest([]), "")

    def test_legacy_tag_and_current_source(self):
        for prefix in ("tf-module", "terraform"):
            line = f'source = "git::https://github.com/michaelbrister/{prefix}-azurerm-vnet.git?ref=v0.1.0"'
            self.assertEqual(dependencies(line), {"vnet": "v0.1.0"})

    def test_order(self):
        rows = analyze({"first": row(), "next": row({"first":"local"}), "last": row({"next":"local"})})
        self.assertEqual([v["wave"] for v in rows.values()], [1, 2, 3])
        self.assertEqual(rows["first"]["used_by"], ["next"])

    def test_missing_and_cycle(self):
        rows = analyze({"a": row({"b":"local"}), "b": row({"a":"local"}), "c": row({"absent":"local"})})
        self.assertTrue(all(v["wave"] is None for v in rows.values()))

    def test_pins(self):
        rows = analyze({"net": row(version="v0.2.0"), "app": row({"net":"local"}), "db":row({"net":"v0.1.0"})})
        self.assertEqual(rows["app"]["status"], "Needs pins")
        self.assertEqual(rows["db"]["changes"]["net"], "upgrade to v0.2.0")

    def test_public_boundary(self):
        visible = public({"a": row({"pending":"local"}, "v1.0.0"), "pending": row()})
        self.assertNotIn("pending", json.dumps(visible))

    def test_local_render(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"terraform-azurerm-template").mkdir()
            module = root/"terraform-azurerm-test"
            module.mkdir()
            (module/"README.md").write_text("# </script>demo")
            (module/"main.tf").write_text('source = "../terraform-azurerm-x"')
            rows = analyze(local(root, {}))
            self.assertEqual(list(rows), ["test"])
            self.assertEqual(rows["test"]["blocked_by"], ["x"])
            reports(rows, root)
            self.assertNotIn("</script>demo", (root/"index.html").read_text())
