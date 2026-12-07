import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from scripts.build_marketplace_site import ROOT, build
from scripts.check_pages_artifact import BASE_FILES, EXPECTED_URL, inventory, verify


class Response(io.BytesIO):
    status = 200

    def __init__(self, url, data):
        super().__init__(data)
        self.url = url

    def geturl(self):
        return self.url


class FakeHTTP:
    def __init__(self, content):
        self.content = content
        self.requests = []

    def open(self, req, timeout):
        self.requests.append(req.full_url)
        relative = urlsplit(req.full_url).path.removeprefix("/agent-skills/")
        return Response(req.full_url, self.content[relative or "index.html"])


class PagesTests(unittest.TestCase):
    def test_public_allowlist_and_reject_extra_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "site"
            plugins = build(ROOT, output)
            result = inventory(ROOT, output)
            self.assertEqual(set(result), BASE_FILES | {
                f"plugins/{p['name']}/index.html" for p in plugins})
            extra = output / "private.env"
            extra.write_text("synthetic fixture", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unexpected"):
                inventory(ROOT, output)
            extra.unlink()
            (output / "assets/style.css").unlink()
            with self.assertRaisesRegex(ValueError, "exactly match"):
                inventory(ROOT, output)

    def test_reject_linked_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "site"
            build(ROOT, output)
            target = output / "assets/search.js"
            saved = Path(tmp) / "outside.js"
            target.rename(saved)
            try:
                target.symlink_to(saved)
            except (OSError, NotImplementedError):
                self.skipTest("symlink privilege unavailable")
            with self.assertRaisesRegex(ValueError, "linked"):
                inventory(ROOT, output)

    def test_live_verification_uses_project_subpath_and_exact_bytes(self):
        content = {p: p.encode() for p in BASE_FILES | {"plugins/example/index.html"}}
        manifest = {p: hashlib.sha256(data).hexdigest() for p, data in content.items()}
        fake = FakeHTTP(content)
        verify(EXPECTED_URL, manifest, "a"*40, attempts=1, opener=fake)
        self.assertEqual(len(fake.requests), len(content) + 1)
        self.assertIn(EXPECTED_URL + "?build=" + "a"*40, fake.requests)
        self.assertTrue(all(url.startswith(EXPECTED_URL) and url.endswith("?build="+"a"*40)
                            for url in fake.requests))
        content["index.html"] = b"old build"
        with self.assertRaisesRegex(ValueError, "differs"):
            verify(EXPECTED_URL, manifest, "a"*40, attempts=1, opener=fake)
        with self.assertRaisesRegex(ValueError, "unexpected Pages URL"):
            verify("https://example.com/", manifest, "a"*40, attempts=1, opener=fake)
        with self.assertRaisesRegex(ValueError, "unexpected public path"):
            verify(EXPECTED_URL, dict(manifest, **{"../secret": "a"*64}),
                   "a"*40, attempts=1, opener=fake)

    def test_workflow_guards_and_permissions(self):
        config = yaml.load((ROOT / ".github/workflows/marketplace-pages.yml").read_text(encoding="utf-8"),
                           Loader=yaml.BaseLoader)
        self.assertEqual(config["permissions"], {"contents": "read"})
        self.assertEqual(config["on"]["push"]["branches"], ["main"])
        self.assertIn("pull_request", config["on"])
        self.assertIn("workflow_dispatch", config["on"])
        jobs = config["jobs"]
        deploy = jobs["deploy"]
        self.assertEqual(deploy["needs"], ["build", "full-validation", "workflow-lint", "pages-preflight"])
        self.assertEqual(deploy["environment"]["name"], "github-pages")
        self.assertEqual(deploy["permissions"], {"pages": "write", "id-token": "write"})
        self.assertEqual(jobs["verify"]["needs"], ["build", "deploy"])
        guard = "github.ref == 'refs/heads/main' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch')"
        self.assertEqual(deploy["if"], guard)
        for name, target in (("full-validation", "marketplace-validation.yml"),
                             ("workflow-lint", "workflow-lint.yml")):
            self.assertEqual(jobs[name]["uses"], "./.github/workflows/" + target)
            self.assertEqual(jobs[name]["permissions"], {"contents": "read"})
            self.assertEqual(jobs[name]["if"], guard)
            called = yaml.load((ROOT / ".github/workflows" / target).read_text(encoding="utf-8"),
                               Loader=yaml.BaseLoader)
            self.assertIn("workflow_call", called["on"])
            self.assertIn("pull_request", called["on"])
        self.assertEqual(jobs["pages-preflight"]["if"], guard)
        self.assertEqual(jobs["pages-preflight"]["permissions"], {"pages": "read"})
        upload = next(s for s in jobs["build"]["steps"] if "upload-pages-artifact" in s.get("uses", ""))
        self.assertEqual(upload["if"], guard)
        self.assertEqual(upload["with"]["path"], "$" + "{{ runner.temp }}/marketplace-pages")
        for job in jobs.values():
            for step in job.get("steps", []):
                if "uses" in step:
                    self.assertRegex(step["uses"], r"@[a-f0-9]{40}$")


if __name__ == "__main__":
    unittest.main()
