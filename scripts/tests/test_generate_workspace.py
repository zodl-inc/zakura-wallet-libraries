"""The root manifest is generated from the upstream one and the rules in manifests/sources.toml."""
import contextlib
import importlib.util
import io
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


def run_generator(sources, upstream):
    """Run the generator on a repository that has only these two files.

    Returns its status and the manifest, or None if it wrote none.
    """
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for path, text in ((SOURCES, sources), (UPSTREAM, upstream)):
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text)
        status = generate_workspace.main(["generate-workspace.py", str(root)])
        output = root / "Cargo.toml"
        return status, output.read_text() if output.exists() else None


def generate(sources, upstream):
    status, manifest = run_generator(sources, upstream)
    assert status == 0, f"the generator failed with status {status}"
    return manifest


def dependencies(rules, upstream=UPSTREAM_MANIFEST):
    manifest = generate(LAYOUT + rules, upstream)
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


class AdditionTests(unittest.TestCase):
    ADDITIONS = """\
[additions]
tls = { version = "0.23.48", default-features = false, features = ["std"] }
simple = "2"
"""

    def test_an_addition_is_written_with_all_its_fields(self):
        found = dependencies(self.ADDITIONS)
        self.assertEqual(found["tls"], {"version": "0.23.48", "default-features": False, "features": ["std"]})
        self.assertEqual(found["simple"], "2")

    def test_an_addition_keeps_the_sections_after_the_dependencies(self):
        upstream = UPSTREAM_MANIFEST + "\n[profile.release]\nlto = true\n"
        manifest = tomllib.loads(generate(LAYOUT + self.ADDITIONS, upstream))
        self.assertEqual(manifest["profile"], {"release": {"lto": True}})
        self.assertIn("tls", manifest["workspace"]["dependencies"])

    def test_an_addition_that_upstream_has_is_refused(self):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            status, manifest = run_generator(LAYOUT + '[additions]\nplain = "0.2"\n', UPSTREAM_MANIFEST)
        self.assertEqual((status, manifest), (1, None))
        self.assertIn("plain", errors.getvalue())


class RootManifestTests(unittest.TestCase):
    def test_the_root_manifest_is_the_generated_one_plus_the_patches(self):
        generated = generate((ROOT / SOURCES).read_text(), (ROOT / UPSTREAM).read_text())
        root = (ROOT / "Cargo.toml").read_text()
        self.assertTrue(root.startswith(generated), "run scripts/generate-workspace.py and restore the patches")
        self.assertEqual(set(tomllib.loads(root[len(generated):])), {"patch"}, "restore the hand-written patches")

    def test_the_tor_client_requires_the_first_rustls_that_prefers_hybrid_key_exchange(self):
        # Before 0.23.48 the order of the groups of `aws-lc-rs` depends on a feature of `rustls`.
        # The lock file does not protect a consumer, so the requirement has to say it.
        rustls = tomllib.loads((ROOT / "Cargo.toml").read_text())["workspace"]["dependencies"]["rustls"]
        self.assertGreaterEqual(tuple(map(int, rustls["version"].split("."))), (0, 23, 48))
        backend = tomllib.loads((ROOT / "librustzcash/zcash_client_backend/Cargo.toml").read_text())
        self.assertIs(backend["dependencies"]["rustls"]["workspace"], True)
        self.assertIn("dep:rustls", backend["features"]["tor-custom-provider"])
