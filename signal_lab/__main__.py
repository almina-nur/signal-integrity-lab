import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .experiment import IMPACTS, SCENARIOS, benchmark, run


WEB = Path(__file__).resolve().parent / "web"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


class Handler(BaseHTTPRequestHandler):
    def emit(self, body, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def emit_json(self, content, status=200):
        self.emit(json.dumps(content, separators=(",", ":"), allow_nan=False).encode(), "application/json", status)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in STATIC:
            name, content_type = STATIC[url.path]
            self.emit((WEB / name).read_bytes(), content_type)
        elif url.path == "/api/benchmark":
            self.emit_json(benchmark())
        elif url.path == "/api/session":
            query = parse_qs(url.query)
            impact = query.get("impact", ["left"])[0]
            scenario = query.get("scenario", ["clean"])[0]
            if impact not in IMPACTS or scenario not in SCENARIOS:
                self.emit_json({"error": "Unknown impact or scenario."}, 400)
                return
            self.emit_json(run(impact, scenario))
        else:
            self.emit_json({"error": "Not found."}, 404)


def main():
    parser = argparse.ArgumentParser(description="Signal Integrity Lab")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Run the local lab")
    serve.add_argument("--port", default=8765, type=int)
    report = commands.add_parser("benchmark", help="Regenerate the benchmark report")
    report.add_argument("--output", type=Path, default=Path("reports"))
    export = commands.add_parser("export", help="Build a portable offline demo")
    export.add_argument("--output", type=Path, default=Path("signal-integrity-lab.html"))
    args = parser.parse_args()
    if args.command == "benchmark":
        from .report import write_report

        write_report(args.output)
    elif args.command == "export":
        from .report import write_demo

        write_demo(args.output, WEB)
    else:
        with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
            benchmark()
            print(f"Signal Integrity Lab: http://127.0.0.1:{server.server_port}", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
