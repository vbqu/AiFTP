import os, socket, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import paramiko, agent
from files import Workspace, Demo, Remote, clean


class Tests(unittest.TestCase):
    def test_modified(self):
        fs = Demo()
        path = "api/config.yml"
        with patch("files.time.time", return_value=2000000000):
            fs.write(path, b"workers: 8", fs.read(path))
        self.assertEqual(fs.ls("api")[0]["modified"], 2000000000)
        self.assertEqual(next(x for x in fs.ls("") if x["name"] == "api")["modified"],
                         2000000000)

    def test_history(self):
        w = Workspace(Demo())
        path = "api/config.yml"
        first = w.fs.read(path)
        def edit(data):
            w.apply(w.stage(path, w.fs.read(path), data, "MCP")["id"])
        def move(direction):
            return w.restore(path, direction, w.history()[0][direction]["id"])["id"]
        edit(b"second")
        edit(b"third")
        w.discard(move("undo"))
        self.assertEqual(w.fs.read(path), b"third")
        w.apply(move("undo"))
        w.apply(move("undo"))
        self.assertEqual(w.fs.read(path), first)
        w.apply(move("redo"))
        self.assertEqual(w.fs.read(path), b"second")
        edit(b"fourth")
        self.assertFalse(w.future)
        pending = move("undo")
        w.fs.files[path] = b"changed elsewhere"
        with self.assertRaises(ValueError):
            w.apply(pending)
        w.discard(pending)
        with self.assertRaises(ValueError):
            move("undo")
        self.assertEqual(w.fs.read(path), b"changed elsewhere")

    def test_agent(self):
        w = Workspace(Demo())
        steps = iter(
            [
                {"list": "plugins"},
                {"read": "plugins/Welcome/config.yml"},
                {"read": "server.properties"},
                {
                    "reply": "Review two changes",
                    "edits": [
                        {
                            "path": "server.properties",
                            "find": "max-players=20",
                            "replace": "max-players=50",
                        },
                        {
                            "path": "plugins/Welcome/config.yml",
                            "find": "Paper SMP",
                            "replace": "River",
                        },
                    ],
                },
            ]
        )
        result = agent.run(
            w, "Update both", "Ollama", "test", "", [], lambda *args: next(steps)
        )
        self.assertEqual(len(result["changes"]), 2)
        self.assertIn(b"max-players=20", w.fs.read("server.properties"))
        w.fs.files["server.properties"] = b"changed elsewhere"
        with self.assertRaises(ValueError):
            w.apply(result["changes"][0]["id"])
        w.apply(result["changes"][1]["id"])
        self.assertIn(b"River", w.fs.read("plugins/Welcome/config.yml"))

    def test_blank_rcon(self):
        w = Workspace(Demo())
        w.fs.files["server.properties"] += b"rcon.password=\nonline-mode=true\n"
        r = agent.run(w, "Set 40 players", "Demo", "", "", [])
        self.assertEqual(len(r["changes"]), 1)

    def test_guardrails(self):
        for p in ["../bad", "/etc", "a/../b", "a//b", "..", "C:\\bad", "dir/."]:
            with self.assertRaises(ValueError):
                clean(p)
        for p in [".env", "config/database.yml", "api-token.txt"]:
            w = Workspace(Demo())
            w.fs.files[p] = b"password: TEST_VALUE"
            with self.assertRaises(ValueError):
                agent.run(
                    w, "test", "Ollama", "test", "", [], lambda *args: {"read": p}
                )
            self.assertFalse(w.pending)

    @unittest.skipUnless(
        os.path.exists("/usr/lib/openssh/sftp-server"), "requires OpenSSH sftp-server"
    )
    def test_sftp(self):
        # Exercise the SFTP subsystem over a local socket pair, without a network login.
        with tempfile.TemporaryDirectory() as d, patch.object(
            Path, "home", return_value=Path(d)
        ):
            root = Path(d) / "data"
            root.mkdir()
            f = root / "server.properties"
            f.write_bytes(b"old")
            (root / "link").symlink_to(f)
            a, b = socket.socketpair()
            with a, b, subprocess.Popen(
                ["/usr/lib/openssh/sftp-server", "-d", str(root)], stdin=b, stdout=b
            ) as child:
                b.close()
                try:
                    fs = Remote.__new__(Remote)

                    class NamedSocket(socket.socket):
                        def get_name(self):
                            return "fixture"

                    fs.s = paramiko.SFTPClient(NamedSocket(fileno=a.dup().detach()))
                    fs.root = fs.s.normalize(".")
                    self.assertEqual(fs.ls("")[0]["name"], f.name)
                    self.assertEqual(fs.ls("")[0]["modified"], int(f.stat().st_mtime))
                    with self.assertRaises(ValueError):
                        fs.read("link")
                    w = Workspace(fs)
                    proposal = w.stage(f.name, b"old", b"new")
                    out = w.apply(proposal["id"])
                    self.assertEqual(Path(out["backup"]).read_bytes(), b"old")
                    self.assertEqual(f.read_bytes(), b"new")
                    w.apply(w.restore(f.name, "undo", proposal["id"])["id"])
                    self.assertEqual(f.read_bytes(), b"old")
                    w.apply(w.stage("fresh.txt", None, b"hello")["id"])
                    self.assertEqual((root / "fresh.txt").read_bytes(), b"hello")
                    fs.s.close()
                finally:
                    if hasattr(fs, "s"):
                        fs.s.close()
                    a.close()
                    child.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
