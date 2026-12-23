#!/usr/bin/env python3
"""Settings proxy for fair model comparisons (model shoot-out).

Sits between every test harness (lm-eval, EvalPlus, our own suites) and one model
server, and forces the SAME generation settings on every chat request, whatever the
harness sent: temperature, top_p, top_k, max_tokens and thinking on/off
(chat_template_kwargs.enable_thinking). Without it, each harness uses its own
defaults (lm-eval caps many tasks at 256-2048 tokens, which cuts off reasoning).

Each suite talks to its own path prefix, so the proxy can log tokens and time per suite:
    http://localhost:18100/t/<suite>/v1/chat/completions   ->   <upstream>/v1/chat/completions
One JSON line per request goes to --log (suite, status, seconds, prompt/completion/reasoning tokens).

  python3 tools/settings_proxy.py --upstream http://localhost:18000 --port 18100 \
      --thinking on --log results/shootout/qwen4-think/proxy.jsonl
Suites named in --nothink-suites always run with thinking off (Qwen4 needs it for images);
suites in --keep-max-tokens-suites keep their own max_tokens (the fixed-length load test). Harness
"stop" strings are dropped, because vLLM applies them to the reasoning text too and would cut a
model off mid-thought.
Stdlib only.
"""
import argparse
import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOCK = threading.Lock()


def make_handler(a):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # quiet; we write our own JSON log
            pass

        def _split(self):
            p = self.path
            suite = "default"
            if p.startswith("/t/"):
                parts = p.split("/", 3)            # ['', 't', suite, rest]
                suite = parts[2]
                p = "/" + (parts[3] if len(parts) > 3 else "")
            return suite, p

        def _forward(self, method, body=None):
            suite, path = self._split()
            data = body
            stream = False
            if method == "POST" and path.rstrip("/").endswith("/chat/completions") and body:
                req = json.loads(body)
                req["temperature"] = a.temperature
                req["top_p"] = a.top_p
                req["top_k"] = a.top_k
                if suite not in a.keep_max_tokens_suites:          # lm-eval etc. cap far too low for thinking
                    req.pop("max_completion_tokens", None)
                    req["max_tokens"] = a.max_tokens
                think = a.thinking == "on" and suite not in a.nothink_suites
                ctk = dict(req.get("chat_template_kwargs") or {})
                ctk["enable_thinking"] = think
                req["chat_template_kwargs"] = ctk
                req.pop("reasoning_effort", None)          # one switch only: enable_thinking
                if not a.keep_stop:                        # harness stop strings would also cut the THINKING
                    req.pop("stop", None)                  # (e.g. lm-eval's "Question:"); EOS still ends answers
                if a.model:
                    req["model"] = a.model
                stream = bool(req.get("stream"))
                if stream:
                    req.setdefault("stream_options", {})["include_usage"] = True
                data = json.dumps(req).encode()
            up = urllib.request.Request(a.upstream.rstrip("/") + path, data=data, method=method,
                                        headers={"Content-Type": "application/json"})
            t0 = time.perf_counter()
            usage, status = {}, 0
            try:
                with urllib.request.urlopen(up, timeout=a.timeout) as r:
                    status = r.status
                    self.send_response(r.status)
                    self.send_header("Content-Type", r.headers.get("Content-Type", "application/json"))
                    if stream:
                        self.send_header("Transfer-Encoding", "chunked")
                        self.end_headers()
                        for line in r:
                            if line.startswith(b"data:") and b'"usage"' in line:
                                try:
                                    usage = json.loads(line[5:]).get("usage") or usage
                                except ValueError:
                                    pass
                            self.wfile.write(f"{len(line):x}\r\n".encode() + line + b"\r\n")
                            self.wfile.flush()
                        self.wfile.write(b"0\r\n\r\n")
                    else:
                        payload = r.read()
                        if method == "POST":
                            try:
                                usage = json.loads(payload).get("usage") or {}
                            except ValueError:
                                pass
                        self.send_header("Content-Length", str(len(payload)))
                        self.end_headers()
                        self.wfile.write(payload)
            except urllib.error.HTTPError as e:
                status = e.code
                payload = e.read()
                self.send_response(e.code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as e:  # noqa: BLE001 — upstream down/timeout: report as 502
                status = 502
                payload = json.dumps({"error": {"message": f"proxy: {e}"}}).encode()
                self.send_response(502)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            if a.log and method == "POST":
                det = (usage or {}).get("completion_tokens_details") or {}
                row = {"t": time.time(), "suite": suite, "status": status,
                       "seconds": round(time.perf_counter() - t0, 3),
                       "prompt_tokens": (usage or {}).get("prompt_tokens", 0),
                       "completion_tokens": (usage or {}).get("completion_tokens", 0),
                       "reasoning_tokens": det.get("reasoning_tokens", 0)}
                with LOCK, open(a.log, "a") as f:
                    f.write(json.dumps(row) + "\n")

        def do_GET(self):
            self._forward("GET")

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            self._forward("POST", self.rfile.read(n) if n else None)

    return H


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--upstream", required=True, help="model server, e.g. http://localhost:18000")
    ap.add_argument("--port", type=int, default=18100)
    ap.add_argument("--model", help="force this served-model name on every request")
    ap.add_argument("--thinking", choices=["on", "off"], default="on")
    ap.add_argument("--nothink-suites", nargs="*", default=["vision", "load"])
    ap.add_argument("--keep-max-tokens-suites", nargs="*", default=["load", "needle"],
                    help="suites whose own max_tokens is kept (fixed-length load test; needle must fit the context)")
    ap.add_argument("--temperature", type=float)
    ap.add_argument("--top-p", type=float)
    ap.add_argument("--top-k", type=int, default=20)
    ap.add_argument("--max-tokens", type=int)
    ap.add_argument("--keep-stop", action="store_true", help="pass harness stop strings through (default: drop)")
    ap.add_argument("--timeout", type=float, default=3600)
    ap.add_argument("--log")
    a = ap.parse_args()
    # Qwen's recommended sampling: thinking 0.6 / 0.95, non-thinking 0.7 / 0.8, top_k 20 for both.
    if a.temperature is None:
        a.temperature = 0.6 if a.thinking == "on" else 0.7
    if a.top_p is None:
        a.top_p = 0.95 if a.thinking == "on" else 0.8
    if a.max_tokens is None:
        a.max_tokens = 16384 if a.thinking == "on" else 4096
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(a))
    srv.daemon_threads = True
    print(f"settings proxy :{a.port} -> {a.upstream}  thinking={a.thinking} temp={a.temperature} "
          f"top_p={a.top_p} top_k={a.top_k} max_tokens={a.max_tokens}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
