"""S5 control: a node that lies. It answers GET /bytes/<any reference> with bytes that are not the file's.

    .venv/bin/python spikes/s5/liar.py FILE flip|grow|shrink [--port 18633]

flip: one byte changed, the length kept. grow: one byte more. shrink: the last byte missing.
A reader that trusts what a node or a gateway returns would hand these to the verifier, or keep them.
"""

import argparse
import http.server
import pathlib


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", type=pathlib.Path)
    ap.add_argument("how", choices=("flip", "grow", "shrink"))
    ap.add_argument("--port", type=int, default=18633)
    args = ap.parse_args()
    data = bytearray(args.file.read_bytes())
    if args.how == "flip":
        data[len(data) // 2] ^= 1
    elif args.how == "grow":
        data += b"\n"
    else:
        del data[-1:]
    body = bytes(data)

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):      # noqa: N802
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    http.server.HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
