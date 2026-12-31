"""The root manifest is generated from the upstream one and the rules in manifests/sources.toml."""
import importlib.util
from pathlib import Path
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCES = Path("manifests/sources.toml")
UPSTREAM = Path("librustzcash/upstream-workspace.toml")

spec = importlib.util.spec_from_file_location("generate_workspace", ROOT / "scripts" / "generate-workspace.py")
generate_workspace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generate_workspace)

LAYOUT = """\
rewire = {}
crate = []
[layout]
vendored_directory = "librustzcash"
upstream_manifest = "librustzcash/upstream-workspace.toml"
extra_members = []
[versions]
"""

UPSTREAM_MANIFEST = """\
[workspace]
members = [
    "pczt",
]

[workspace.dependencies]
database = { version = "0.37", default-features = false, features = ["bundled"] }
plain = "0.1"
other = { version = "1", features = ["std"] }
"""


def generate(sources, upstream):
    """Run the generator on a repository that has only these two files."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for path, text in ((SOURCES, sources), (UPSTREAM, upstream)):
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text)
        status = generate_workspace.main(["generate-workspace.py", str(root)])
        assert status == 0, f"the generator failed with status {status}"
        return (root / "Cargo.toml").read_text()


def dependencies(versions):
    manifest = generate(LAYOUT + versions, UPSTREAM_MANIFEST)
    return tomllib.loads(manifest)["workspace"]["dependencies"]


class VersionTests(unittest.TestCase):
    def test_a_string_changes_only_the_version(self):
        self.assertEqual(
            dependencies('database = "0.42"\n')["database"],
            {"version": "0.42", "default-features": False, "features": ["bundled"]},
        )

    def test_a_table_changes_the_version_and_adds_features(self):
        self.assertEqual(
            dependencies('database = { version = "0.42", features = ["bundled", "checked"] }\n')["database"],
            {"version": "0.42", "default-features": False, "features": ["bundled", "checked"]},
        )

    def test_a_table_adds_features_to_a_plain_upstream_version(self):
        self.assertEqual(
            dependencies('plain = { version = "0.2", features = ["std"] }\n')["plain"],
            {"version": "0.2", "features": ["std"]},
        )

    def test_other_dependencies_keep_the_upstream_requirement(self):
        found = dependencies('database = { version = "0.42", features = ["checked"] }\n')
        self.assertEqual(found["plain"], "0.1")
        self.assertEqual(found["other"], {"version": "1", "features": ["std"]})


class RootManifestTests(unittest.TestCase):
    def test_the_root_manifest_is_the_generated_one_plus_the_patches(self):
        generated = generate((ROOT / SOURCES).read_text(), (ROOT / UPSTREAM).read_text())
        root = (ROOT / "Cargo.toml").read_text()
        self.assertTrue(root.startswith(generated), "run scripts/generate-workspace.py and restore the patches")
        self.assertEqual(set(tomllib.loads(root[len(generated):])), {"patch"}, "restore the hand-written patches")
