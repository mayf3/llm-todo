"""Exercise a committed web export against the real handler in a disposable project."""
import http.client
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
PAGES = ("index", "character", "map", "design", "skill-tree")
FILES = {"LICENSE", "styles.css", "shared.js", "app.js", "character.js", "map.js", "design.js"}
FILES.update(page + ".html" for page in PAGES)


def export(path, *args, success=True):
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "export_web.py"), "--output", str(path), *args],
        capture_output=True, text=True,
    )
    if (result.returncode == 0) != success:
        raise AssertionError(f"Unexpected export result: {result.returncode} {result.stderr}")


class WebExportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.archive = self.root / "web.tar.gz"
        export(self.archive)

    def test_repeat_verify_and_reject_changes(self):
        other = self.root / "copy.tar.gz"
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        export(other, "--revision", commit, "--check", success=False)
        self.assertFalse(other.exists())
        export(other, "--revision", commit)
        self.assertEqual(self.archive.read_bytes(), other.read_bytes())
        export(other, "--check")
        other.write_bytes(b"changed")
        export(other, "--check", success=False)
        export(other, success=False)
        self.assertEqual(other.read_bytes(), b"changed")
        invalid = self.root / "invalid.tar.gz"
        export(invalid, "--revision", "main", success=False)
        self.assertFalse(invalid.exists())

    def test_worktree_data_is_excluded(self):
        # Expose the same commit through an unrelated working directory with local edits.
        for name in ("web/index.html", "web/local.js", "web/.env", "data/tasks.json"):
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_text("uncommitted sample", encoding="utf-8")
        scripts = self.root / "scripts"
        scripts.mkdir()
        shutil.copyfile(SCRIPTS / "export_web.py", scripts / "export_web.py")
        git_dir = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT, text=True).strip()
        subprocess.run(
            [sys.executable, "scripts/export_web.py", "--check", "--output", self.archive.name],
            cwd=self.root, env=dict(os.environ, GIT_DIR=git_dir), check=True, stdout=subprocess.PIPE,
        )

    def serve_export(self):
        web = self.root / "web"
        web.mkdir()
        with tarfile.open(self.archive) as archive:
            self.assertCountEqual(archive.getnames(), FILES)
            for member in archive:
                self.assertTrue(member.isfile())
                self.assertEqual((member.uid, member.gid, member.mtime, member.uname, member.gname), (0, 0, 0, "", ""))
                data = archive.extractfile(member).read()
                source = member.name if member.name == "LICENSE" else "web/" + member.name
                expected = subprocess.check_output(["git", "show", "HEAD:" + source], cwd=ROOT)
                self.assertEqual(data, expected)
                (web / member.name).write_bytes(data)

        scripts = self.root / "scripts"
        scripts.mkdir()
        for name in ("llm_todo_server.py", "revoked_public_tokens.sha256"):
            shutil.copyfile(SCRIPTS / name, scripts / name)
        for name in ("todo/index.md", "docs/design.md"):
            path = self.root / name
            path.parent.mkdir()
            path.write_text("# Sample\n", encoding="utf-8")
        spec = importlib.util.spec_from_file_location("web_server", scripts / "llm_todo_server.py")
        server = importlib.util.module_from_spec(spec)
        self.token = secrets.token_hex(24)
        with patch.dict(os.environ, {"LLM_TODO_TOKEN": self.token}, clear=True):
            spec.loader.exec_module(server)
        server.Handler.log_message = lambda *args: None
        self.http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.addCleanup(self.http.server_close)
        threading.Thread(target=self.http.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(self.http.shutdown)

    def get(self, path, status=200, authorized=False):
        conn = http.client.HTTPConnection(*self.http.server_address, timeout=5)
        try:
            headers = {"Authorization": "Bearer " + self.token} if authorized else {}
            conn.request("GET", path, headers=headers)
            response = conn.getresponse()
            self.assertEqual(response.status, status, path)
            return response.read()
        finally:
            conn.close()

    def test_routes_and_state(self):
        self.serve_export()
        for name in FILES:
            self.assertEqual(self.get("/" + name), (self.root / "web" / name).read_bytes())
        for page in PAGES:
            routes = ["/"] if page == "index" else [f"/{page}/"]
            if page not in ("index", "design"):
                routes.append("/" + page)
            for route in routes:
                self.assertEqual(self.get(route), self.get(f"/{page}.html"))
        self.get("/api/state", 401)
        self.assertEqual(json.loads(self.get("/api/state", authorized=True))["tasks"], [])
        data = self.root / "data"
        data.mkdir()
        (data / "tasks.json").write_text('[{"id":"demo","title":"Sample task"}]', encoding="utf-8")
        self.assertEqual(json.loads(self.get("/api/state", authorized=True))["tasks"][0]["title"], "Sample task")
        for endpoint in ("character", "skill-tree", "capabilities", "history", "design"):
            self.get("/api/" + endpoint, 401)
            self.get("/api/" + endpoint, authorized=True)

    @unittest.skipUnless(os.environ.get("LLM_TODO_BROWSER_TEST") == "1", "optional Playwright check")
    def test_in_browser(self):
        self.serve_export()
        subprocess.run(
            ["node", str(ROOT / "tests" / "web_smoke.cjs"), str(self.http.server_port)],
            input=self.token, text=True, check=True, timeout=60,
        )


if __name__ == "__main__":
    unittest.main()
