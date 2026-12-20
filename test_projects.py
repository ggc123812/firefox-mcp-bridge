import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import projects


class ProjectRouting(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        helper = patch.object(projects, "base", self.base)
        helper.start()
        self.addCleanup(helper.stop)
        self.calls = []

    def send(self, action, question, path):
        self.calls.append((action, path))
        return dict(
            answer="text",
            source="user-paste",
            path=path or f"/c/thread-{len(self.calls)}",
        )

    def ask(self, project="rover", topic="imu", path="", **opts):
        return projects.route(self.send, "q", path, project, topic, **opts)

    def test_reuse_and_isolation(self):
        first = self.ask()
        self.assertEqual(first, self.ask(topic=" IMU "))
        self.assertEqual(self.calls[1], ("follow", first["path"]))
        self.assertNotEqual(first, self.ask(project="camera"))
        self.assertNotEqual(first, self.ask(topic="planning"))
        self.assertEqual(first, self.ask(read_only=True))
        self.assertEqual(self.calls[-1], ("read", first["path"]))

    def test_overrides(self):
        projects.manage("rover", "imu", "bind", "/c/old")
        self.ask(path="/c/explicit")
        self.ask(temporary=True)
        self.assertEqual(self.ask()["path"], "/c/old")
        self.assertEqual(
            self.calls, [("follow", "/c/explicit"), ("ask", ""), ("follow", "/c/old")]
        )
        projects.manage("rover", "imu", "forget", "")
        with self.assertRaises(ValueError):
            self.ask(read_only=True)
        self.assertEqual(len(self.calls), 3)

    def test_failures_never_bind(self):
        for result in (
            {"error": "cancel"},
            dict(answer="text", source="user-paste", path="/c/pending"),
            dict(answer="text", path="/c/test"),
        ):
            projects.route(lambda *_: result, "q", "", "rover", "imu")
        self.assertFalse(projects.manage("rover", "imu", "list", "")["topics"])
        with self.assertRaises(ValueError):
            self.ask(path="https://invalid.example/")
        self.assertFalse(self.calls)

    def test_compatibility(self):
        self.assertNotEqual(self.ask("", ""), self.ask("", ""))
        with projects.registry(), self.assertRaises(BlockingIOError):
            self.ask()

    def test_git_root(self):
        repo = self.base / "repo"
        (repo / ".git").mkdir(parents=True)
        (repo / ".git/HEAD").touch()
        (repo / "src").mkdir()
        self.assertEqual(self.ask(str(repo)), self.ask(str(repo / "src")))


if __name__ == "__main__":
    unittest.main()
