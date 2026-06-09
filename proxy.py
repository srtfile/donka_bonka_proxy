#!/usr/bin/env python3
"""
donka_bonka_proxy — Advanced M3U8 Proxy Server
- Bypasses CORS restrictions
- Rewrites M3U8 playlist URLs
- Proxies TS segments & keys
- Supports custom headers (Referer, User-Agent, etc.)
"""

import os
import re
import json
import base64
import urllib.request
import urllib.error
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler


PORT = int(os.environ.get("PORT", 8888))

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "identity",
    "Connection": "keep-alive",
}


def decode_param(value: str) -> str:
    decoded = urllib.parse.unquote(value)
    try:
        return base64.b64decode(decoded).decode("utf-8")
    except Exception:
        return decoded


def make_proxy_url(base: str, url: str, extra_headers: dict) -> str:
    if not url.startswith("http"):
        url = urllib.parse.urljoin(base, url)
    encoded = base64.b64encode(url.encode()).decode()
    headers_json = json.dumps(extra_headers)
    headers_b64 = base64.b64encode(headers_json.encode()).decode()
    return f"/proxy?url={urllib.parse.quote(encoded)}&headers={urllib.parse.quote(headers_b64)}"


def rewrite_m3u8(content: str, base_url: str, extra_headers: dict) -> str:
    lines = content.splitlines()
    rewritten = []
    for line in lines:
        stripped = line.strip()

        def replace_uri(m):
            inner = m.group(1)
            if inner.startswith("http") or not inner.startswith("#"):
                return f'URI="{make_proxy_url(base_url, inner, extra_headers)}"'
            return m.group(0)

        line = re.sub(r'URI="([^"]+)"', replace_uri, line)

        if stripped and not stripped.startswith("#"):
            line = make_proxy_url(base_url, stripped, extra_headers)

        rewritten.append(line)
    return "\n".join(rewritten)


def fetch_upstream(url: str, extra_headers: dict, range_header: str = None):
    headers = {**DEFAULT_HEADERS, **extra_headers}
    if range_header:
        headers["Range"] = range_header
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()
    except Exception as e:
        return 502, {"Content-Type": "text/plain"}, str(e).encode()


class ProxyHandler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        print(f"[donka_bonka_proxy] {self.address_string()} - {fmt % args}")

    def send_cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_cors()
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)

        if parsed.path == "/proxy":
            url_b64 = params.get("url", [""])[0]
            headers_b64 = params.get("headers", [""])[0]

            if not url_b64:
                self._respond(400, "text/plain", b"Missing 'url' parameter")
                return

            upstream_url = decode_param(url_b64)
            extra_headers = {}
            if headers_b64:
                try:
                    h_json = base64.b64decode(
                        urllib.parse.unquote(headers_b64)
                    ).decode("utf-8")
                    extra_headers = json.loads(h_json)
                except Exception:
                    pass

            range_hdr = self.headers.get("Range", None)
            status, resp_headers, body = fetch_upstream(upstream_url, extra_headers, range_hdr)

            content_type = resp_headers.get("Content-Type", "application/octet-stream")
            is_m3u8 = (
                "mpegurl" in content_type.lower()
                or upstream_url.split("?")[0].lower().endswith(".m3u8")
                or upstream_url.split("?")[0].lower().endswith(".m3u")
                or body[:7] == b"#EXTM3U"
            )

            if is_m3u8 and status == 200:
                text = body.decode("utf-8", errors="replace")
                rewritten = rewrite_m3u8(text, upstream_url, extra_headers)
                body = rewritten.encode("utf-8")
                content_type = "application/vnd.apple.mpegurl"

            self.send_response(status)
            self.send_cors()
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            for h in ("Cache-Control", "ETag", "Last-Modified", "Content-Range", "Accept-Ranges"):
                if h in resp_headers:
                    self.send_header(h, resp_headers[h])
            self.end_headers()
            self.wfile.write(body)

        elif parsed.path == "/ping":
            self._respond(200, "text/plain", b"pong - donka_bonka_proxy is alive!")

        elif parsed.path == "/":
            html = b"""<!DOCTYPE html>
<html>
<head><title>donka_bonka_proxy</title>
<style>
  body { font-family: monospace; background: #111; color: #0f0; padding: 40px; }
  h1 { color: #0ff; }
  code { background: #222; padding: 4px 8px; border-radius: 4px; display: block; margin: 8px 0; }
</style>
</head>
<body>
<h1>&#x1F7E2; donka_bonka_proxy is running</h1>
<p>Usage:</p>
<code>GET /proxy?url=BASE64_URL&headers=BASE64_HEADERS_JSON</code>
<p>Health check:</p>
<code>GET /ping</code>
</body>
</html>"""
            self._respond(200, "text/html", html)

        else:
            self._respond(404, "text/plain", b"Not found")

    def _respond(self, code, ctype, body):
        self.send_response(code)
        self.send_cors()
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", PORT), ProxyHandler)
    print(f"✅  donka_bonka_proxy running on port {PORT}")
    print(f"    Health: http://localhost:{PORT}/ping")
    print("    Press Ctrl+C to stop.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n🛑  donka_bonka_proxy stopped.")
