from __future__ import annotations

import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


if __name__ == "__main__":
    host = os.getenv("FRONTEND_HOST", "127.0.0.1")
    port = int(os.getenv("FRONTEND_PORT", "5173"))
    web_root = Path(__file__).resolve().parent
    os.chdir(web_root)
    server = ThreadingHTTPServer((host, port), SimpleHTTPRequestHandler)
    print(f"Frontend running at http://{host}:{port}")
    server.serve_forever()
