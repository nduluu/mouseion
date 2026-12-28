"""Opens the checking page of a book, with the scans from the drive.

  python3 ~/mouseion/pipeline/check.py mendes-iliad

Leave the Terminal window open while you work; stop with Control-C. Every answer is saved at
once in workshop/<work>/<work>-answers.json. Only this computer can reach the page.
"""
import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRIVE = os.environ.get("MOUSEION_DRIVE", "/Volumes/Mouseion")
PORT = 4180


def newest():
    """Fetches the newest questions from GitHub, so that nobody works on an old page."""
    try:
        r = subprocess.run(["git", "-C", ROOT, "pull", "--ff-only", "--quiet"], capture_output=True, text=True,
                           timeout=60, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
        if r.returncode == 0:
            return print("This is the newest version of the page.")
        why = r.stderr.strip().split("\n")[-1]
    except (OSError, subprocess.TimeoutExpired) as e:
        why = str(e)
    print("NOTE: I could not fetch the newest version (%s)." % why)
    print("In GitHub Desktop: Commit, Push origin, Fetch origin, Pull origin. Then start this again.")


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"[a-z0-9-]+", sys.argv[1]):
        sys.exit("Usage: python3 pipeline/check.py WORK_ID      e.g. mendes-iliad")
    wid = sys.argv[1]
    newest()
    base = os.path.join(ROOT, "workshop", wid)
    page, saved = os.path.join(base, "check.html"), os.path.join(base, wid + "-answers.json")
    images = os.path.join(DRIVE, "pages", wid)
    if not os.path.exists(page):
        sys.exit("There is no checking page for %s yet: %s" % (wid, page))
    if not os.path.isdir(DRIVE):
        sys.exit("I can't see the drive (%s). Plug it in, wait a moment and try again." % DRIVE)
    try:
        n = len([f for f in os.listdir(images) if f.endswith(".png")])
    except OSError as e:
        sys.exit("I can't open the folder with the page images: %s" % e)
    if not n:
        sys.exit("There are no page images in %s" % images)
    lock = threading.Lock()

    def answers():
        if not os.path.exists(saved):
            return {}
        with open(saved, encoding="utf-8") as fh:
            return json.load(fh)

    class Handler(BaseHTTPRequestHandler):
        def send(self, code, body, kind):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=3600" if kind == "image/png" else "no-store")
            self.end_headers()
            self.wfile.write(body)

        def ours(self):   # no other website may talk to this program
            hosts = ("localhost:%d" % PORT, "127.0.0.1:%d" % PORT)
            origin = self.headers.get("Origin")
            return self.headers.get("Host") in hosts and (origin is None or origin in ["http://" + h for h in hosts])

        def do_GET(self):
            m = re.fullmatch(r"/page/(\d{4}\.png)", self.path)
            if not self.ours():
                return self.send(403, b"no", "text/plain")
            if self.path == "/":
                with open(page, "rb") as fh:
                    return self.send(200, fh.read(), "text/html; charset=utf-8")
            if self.path == "/answers":
                with lock:
                    return self.send(200, json.dumps(answers()).encode(), "application/json")
            if m and os.path.exists(os.path.join(images, m.group(1))):
                with open(os.path.join(images, m.group(1)), "rb") as fh:
                    return self.send(200, fh.read(), "image/png")
            self.send(404, b"not here", "text/plain")

        def do_POST(self):
            if not self.ours() or self.path != "/save":
                return self.send(403, b"no", "text/plain")
            try:
                new = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                with lock:
                    old = answers()
                    for k, a in new.items():
                        if a.get("t", 0) >= old.get(k, {}).get("t", 0):
                            old[k] = a
                    with open(saved + ".tmp", "w", encoding="utf-8") as fh:
                        json.dump(old, fh, ensure_ascii=False, indent=1, sort_keys=True)
                    os.replace(saved + ".tmp", saved)
            except (ValueError, AttributeError, OSError) as e:
                print("Could not save:", e)
                return self.send(500, b"not saved", "text/plain")
            self.send(200, b"saved", "text/plain")

        def log_message(self, *a):
            pass

    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        sys.exit("The checking page seems to be open already: http://localhost:%d (or close the other Terminal window)." % PORT)
    print("%d page images found on the drive." % n)
    print("The checking page is at  http://localhost:%d" % PORT)
    print("Leave this window open while you work. To stop: Control-C.")
    if "NO_BROWSER" not in os.environ:
        threading.Timer(0.5, webbrowser.open, ["http://localhost:%d" % PORT]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. %d answers are saved in %s" % (len(answers()), saved))


if __name__ == "__main__":
    main()
