"""AiFTP / vbqu. Single-root file operations and reviewed changes."""

import base64, hashlib, os, posixpath, re, secrets, stat, time
from pathlib import Path
import paramiko

LIMIT = 256 * 1024


def check(ok, message):
    if not ok:
        raise ValueError(message)


def clean(p, folder=False):
    if folder and p == "":
        return p
    check(
        isinstance(p, str)
        and len(p) < 512
        and all(x not in ("", ".", "..") for x in p.split("/"))
        and not re.search(r"[\\:\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]", p),
        "Use a relative workspace path without traversal.",
    )
    return p


def text(data):
    check(
        len(data) <= LIMIT and b"\x00" not in data,
        "Only UTF-8 files up to 256 KiB are editable.",
    )
    return data.decode("utf-8")


class Demo:
    name = "staging.example"

    def __init__(self):
        self.files = {
            "server.properties": b"# Minecraft server properties\nmotd=Paper SMP\nmax-players=20\nview-distance=10\nsimulation-distance=10\ndifficulty=normal\nonline-mode=true\npvp=true\n",
            "plugins/Welcome/config.yml": b"message: Welcome to Paper SMP!\nshow-title: true\n",
            "api/config.yml": b"workers: 2\ntimeout: 30\nlog_level: info\n",
            "web/index.html": b"<!doctype html>\n<title>Welcome</title>\n<h1>Welcome</h1>\n",
            "web/styles.css": b"body { color: #273549; }\n",
            "nginx/site.conf": b"server {\n  listen 8080;\n  root /srv/web;\n}\n",
            "logs/app.log": b"INFO worker pool ready\n",
            "README.md": b"# Staging\nWeb, API and game server examples.\n",
            "compose.yaml": b"services:\n  web:\n    image: nginx:alpine\n",
            "settings.json": b'{"language": "en", "theme": "dark"}\n',
        }

    def ls(self, p):
        prefix = clean(p, True) + "/" if p else ""
        items = {}
        for k, b in self.files.items():
            if k.startswith(prefix):
                n, sep, _ = k[len(prefix) :].partition("/")
                items[n] = dict(name=n, dir=bool(sep), size=0 if sep else len(b))
        return list(items.values())

    def read(self, p):
        return self.files[clean(p)]

    def write(self, p, b, old):
        check(self.files.get(clean(p)) == old, "File changed. Reopen it first.")
        self.files[p] = b

    def close(self):
        pass


class Pin(paramiko.MissingHostKeyPolicy):
    def __init__(self, expected):
        self.expected = expected

    def missing_host_key(self, client, hostname, key):
        actual = "SHA256:" + base64.b64encode(
            hashlib.sha256(key.asbytes()).digest()
        ).decode().rstrip("=")
        check(
            self.expected == actual,
            "Host key mismatch. Verify the SHA256 fingerprint with your host.",
        )


class Remote:
    def __init__(self, host, port, user, password, pin, root):
        check(
            re.fullmatch(r"SHA256:[a-zA-Z0-9+/]{43}", pin),
            "Enter the SHA256 host fingerprint supplied by your administrator.",
        )
        self.client = paramiko.SSHClient()
        self.client.set_missing_host_key_policy(Pin(pin))
        try:
            self.client.connect(
                host,
                port=int(port),
                username=user,
                password=password,
                allow_agent=False,
                look_for_keys=False,
                timeout=12,
                banner_timeout=12,
                auth_timeout=12,
                channel_timeout=12,
            )
            self.s = self.client.open_sftp()
            self.s.get_channel().settimeout(18)
            self.root = self.s.normalize(root or ".")
            check(
                self.root.startswith("/")
                and stat.S_ISDIR(self.s.stat(self.root).st_mode),
                "Invalid root.",
            )
            self.name = host
        except Exception:
            self.close()
            raise

    def close(self):
        self.client.close()

    def resolve(self, p):
        path = self.root
        if p:
            for item in clean(p).split("/"):
                path = posixpath.join(path, item)
                check(
                    not stat.S_ISLNK(self.s.lstat(path).st_mode),
                    "Links are not supported.",
                )
        check(self.s.normalize(path) == path, "Path outside the workspace.")
        return path

    def ls(self, p):
        result = []
        for a in self.s.listdir_attr(self.resolve(p)):
            if "/" in a.filename or not (
                stat.S_ISDIR(a.st_mode) or stat.S_ISREG(a.st_mode)
            ):
                continue
            try:
                clean(a.filename)
            except ValueError:
                continue
            result.append(
                dict(name=a.filename, dir=stat.S_ISDIR(a.st_mode), size=a.st_size or 0)
            )
        return result

    def read(self, p):
        path = self.resolve(clean(p))
        a = self.s.lstat(path)
        check(
            stat.S_ISREG(a.st_mode) and a.st_size <= LIMIT,
            "Select a file up to 256 KiB.",
        )
        with self.s.open(path, "rb") as f:
            b = f.read(LIMIT + 1)
        check(len(b) == a.st_size, "File changed while reading.")
        return b

    def write(self, p, b, old):
        parent, n = posixpath.split(clean(p))
        d = self.resolve(parent)
        path = posixpath.join(d, n)
        tmp = posixpath.join(d, ".aiftp-" + secrets.token_hex(16))
        created = False
        try:
            with self.s.open(tmp, "wx") as f:
                created = True
                self.s.chmod(tmp, 0o600)
                f.write(b)
            if old is None:
                self.s.rename(tmp, path)
            else:
                check(self.read(p) == old, "File changed on server. Reopen it first.")
                a = self.s.lstat(path)
                self.s.chmod(tmp, a.st_mode & 0o777)
                self.s.posix_rename(tmp, path)
            created = False
        finally:
            if created:
                try:
                    self.s.remove(tmp)
                except OSError:
                    pass


class Workspace:
    def __init__(self, fs):
        self.fs = fs
        self.pending = {}
        self.undo = {}

    def stage(self, p, old, new):
        clean(p)
        text(new)
        check(old != new, "No changes to review.")
        check(
            len(self.pending) < 12
            and not any(v[0] == p for v in self.pending.values()),
            "Review pending changes first.",
        )
        ident = secrets.token_hex(16)
        self.pending[ident] = (p, old, new)
        return dict(
            id=ident,
            path=p,
            before=text(old) if old is not None else None,
            after=text(new),
        )

    def apply(self, ident):
        p, old, new = self.pending[ident]
        dest = None
        if old is not None:
            check(
                self.fs.read(p) == old, "File changed. Discard the proposal and reopen."
            )
            if not isinstance(self.fs, Demo):
                folder = Path.home() / ".aiftp" / "backups"
                folder.mkdir(mode=0o700, parents=True, exist_ok=True)
                dest = folder / (
                    time.strftime("%Y%m%d-%H%M%S") + "-" + ident[:8] + ".bak"
                )
                with os.fdopen(
                    os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
                ) as f:
                    f.write(old)
                    f.flush()
                    os.fsync(f.fileno())
        self.fs.write(p, new, old)
        del self.pending[ident]
        if old is not None:
            self.undo[p] = (new, old)
        check(
            self.fs.read(p) == new,
            "Write completed but verification failed. Reload the server file.",
        )
        return dict(backup=str(dest) if dest else None)
