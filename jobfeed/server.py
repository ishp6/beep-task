"""GET /jobs?city=Pune&q=analyst -> JSON from search(), newest first. Run: python -m jobfeed.server [port]"""
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from jobfeed.feed import load, search

JOBS = load(Path(__file__).resolve().parent.parent / "data" / "jobs.json")  # not CWD-relative

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlsplit(self.path)
        if u.path != "/jobs":
            return self.send_json(404, {"error": "not found"})
        q = parse_qs(u.query)
        self.send_json(200, search(JOBS, city=q.get("city", [None])[0], role_contains=q.get("q", [None])[0]))

    def send_json(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"http://127.0.0.1:{port}/jobs")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
