"""AiFTP by vbqu. Local, single-user SFTP workspace."""

import json, secrets, threading, time, webbrowser, difflib, sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import agent
from files import Workspace, Remote, Demo, check, text, clean


class App:
    def __init__(self, mcp=False):
        self.mcp = mcp
        self.shared = {}
        self.ended = False
        self.w = Workspace(Demo())
        self.trace = []
        self.lock = threading.Lock()
        self.last = time.monotonic()
        self.scope = secrets.token_hex(16)
        self.provider = "Demo"
        self.effort = "default"
        self.model = ""
        self.key = ""

    def handle(self, a, q):
        if a == "trace":
            return dict(trace=self.trace[:])
        with self.lock:
            try:
                return self.action(a, q)
            finally:
                if a != "pending":
                    self.last = time.monotonic()

    def action(self, a, q):
        w = self.w
        p = q.get("path", "")
        if a in ("connect", "disconnect"):
            fs = Remote(**q["server"]) if a == "connect" else Demo()
            w.fs.close()
            self.shared.clear()
            self.scope = secrets.token_hex(16)
            self.w = Workspace(fs)
            self.trace = []
            self.provider = "Demo" if a == "disconnect" else "Off"
            self.effort = "default"
            self.model = self.key = ""
            return {}
        if a == "share":
            check(self.mcp and not self.ended, "Launch through the MCP client first.")
            if q["enable"]:
                check(len(self.shared) < 12, "Unshare a file first.")
                data = agent.inspect_text(w, p)
                check(data == q["before"], "File changed. Reopen it before sharing.")
                self.shared[p] = (secrets.token_hex(16), data)
            else:
                self.shared.pop(p, None)
            return {}
        if a == "pending":
            return dict(pending=[dict(id=i, path=v[0]) for i,v in w.pending.items()])
        if a == "list":
            entries = w.fs.ls(clean(p, True))
            return dict(
                scope=self.scope, mcp=self.mcp, shared=list(self.shared),
                history=w.history(),
                name=w.fs.name,
                demo=isinstance(w.fs, Demo),
                items=entries,
                provider=self.provider,
                model=self.model, effort=self.effort, catalog=agent.MODELS,
                pending=[dict(id=i, path=v[0]) for i, v in w.pending.items()],
            )
        if a == "read":
            return dict(data=text(w.fs.read(clean(p))), undo=any(r[1] == p for r in w.past))
        if a == "settings":
            provider = q["provider"]
            check(
                provider in ("Off", "Ollama", *agent.CLOUD)
                or (provider == "Demo" and isinstance(w.fs, Demo)),
                "Invalid provider.",
            )
            if provider in ("Ollama", *agent.CLOUD):
                check(q["model"].strip(), "Enter your model name.")
            effort = q.get("effort", "default")
            agent.validate_effort(provider, q["model"].strip(), effort)
            key = ""
            if provider in agent.CLOUD:
                key = q["key"].strip() or (self.key if provider == self.provider else "")
                check(key, "Enter an API key.")
            self.scope = secrets.token_hex(16)
            self.provider = provider
            self.model = q["model"].strip()
            self.key = key
            self.effort = effort
            return {}
        if a == "ask":
            self.trace = []
            check(self.provider != "Off", "Choose a provider in AI settings.")
            if "scope" in q:
                check(q["scope"] == self.scope, "Workspace or model changed. Refresh first.")
            return agent.run(
                w, q["prompt"], self.provider, self.model, self.key, self.trace, effort=self.effort
            )
        if a == "stage":
            old = q["before"]
            return w.stage(
                p, None if old is None else old.encode(), q["after"].encode()
            )
        if a in ("undo", "redo"):
            return w.restore(p, a, q["revision"])
        i = q["id"]
        if a == "diff":
            path, b, c = w.pending[i]
            lines = list(
                difflib.unified_diff(
                    text(b or b"").splitlines(True),
                    text(c).splitlines(True),
                    fromfile="before",
                    tofile="after",
                )
            )
            return dict(path=path, lines=lines, new=b is None, after=text(c),
                        source=w.sources[i], move=w.moves[i][0] if i in w.moves else "")
        if a == "discard":
            w.discard(i)
            return {}
        if a == "apply":
            self.shared.pop(w.pending[i][0], None)
            return w.apply(i)
        raise ValueError("Unknown action.")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data, mime="application/json"):
        raw = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path != "/" or self.headers.get("Host") != self.server.host:
            return self.reply(403, {})
        self.reply(
            200,
            Path(__file__).with_name("index.html").read_bytes(),
            "text/html; charset=utf-8",
        )

    def do_POST(self):
        s = self.server
        if (
            self.headers.get("Host") != s.host
            or self.headers.get("Origin") != "http://" + s.host
            or self.headers.get("X-AiFTP") != s.token
        ):
            return self.reply(403, {})
        try:
            n = int(self.headers["Content-Length"])
            check(0 < n <= 3500000, "Request too large.")
            q = json.loads(self.rfile.read(n))
            if self.path == "/exit":
                self.reply(200, {})
                threading.Thread(target=s.shutdown, daemon=True).start()
                return
            response = s.app.handle(self.path[1:], q)
        except UnicodeError:
            return self.reply(400, dict(error="Choose a UTF-8 text file."))
        except ValueError as ex:
            return self.reply(400, dict(error=str(ex)[:220]))
        except (TypeError, KeyError, AttributeError):
            return self.reply(
                400,
                dict(error="Invalid proposal or expired session. Refresh and retry."),
            )
        except Exception as ex:
            return self.reply(
                400,
                dict(
                    error=type(ex).__name__
                    + ". Check your connection, file permissions and SFTP rename support."
                ),
            )
        self.reply(200, response)


def serve(app=None, ready=None):
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as s:
        s.host = "127.0.0.1:" + str(s.server_port)
        s.token = secrets.token_urlsafe(32)
        s.app = app or App()
        url = "http://" + s.host + "/#" + s.token

        def idle():
            while True:
                time.sleep(20)
                if not s.app.lock.locked() and time.monotonic() - s.app.last > 1800:
                    s.shutdown()
                    return

        threading.Thread(target=idle, daemon=True).start()
        if ready:
            ready(s, url)
        elif "--test" in sys.argv:
            print(url, flush=True)
        else:
            print("AiFTP is running locally. Close this console to quit.")
            if not webbrowser.open(url):
                print("Private session link:", url)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            with s.app.lock:
                s.app.ended = True
                s.app.shared.clear()
                s.app.w.fs.close()


if __name__ == "__main__":
    serve()
