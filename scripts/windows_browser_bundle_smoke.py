"""Exercise the prepared Windows browser and local model against one loopback page."""

import argparse
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import platform
from queue import Queue
import socket
import subprocess
import sys
from threading import Event, Thread
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import Request, urlopen


TITLE = "Fictional Procurement Guide"
ALIAS = "smollm3-3b"
NAVIGATE = "playwright_browser_navigate"


@contextmanager
def running(command, log, *, mcp=False):
    with log.open("w", encoding="utf-8") as output, subprocess.Popen(
        command, stdout=subprocess.PIPE if mcp else output, stderr=output,
        stdin=subprocess.PIPE if mcp else subprocess.DEVNULL, encoding="utf-8",
    ) as process:
        try:
            yield process
        finally:
            if mcp:
                process.stdin.close()
            if process.poll() is None:
                if not mcp:
                    process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)


@contextmanager
def fixture():
    visited = Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path != "/fictional-guide":
                self.send_error(404)
                return
            body = f"<!doctype html><title>{TITLE}</title><h1>{TITLE}</h1>".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            visited.set()

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", visited
        finally:
            server.shutdown()
            thread.join(timeout=5)


def browser_title(command, log, url):
    with running(command, log, mcp=True) as browser:
        responses = Queue()

        def read_responses():
            for line in browser.stdout:
                try:
                    responses.put(json.loads(line))
                except ValueError:
                    responses.put({"error": "invalid Playwright MCP response"})
            responses.put({"error": "Playwright MCP exited"})

        def send(message):
            browser.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            browser.stdin.flush()

        def call(identifier, method, params):
            send({"id": identifier, "method": method, "params": params})
            deadline = monotonic() + 90
            while monotonic() < deadline:
                response = responses.get(timeout=max(0.01, deadline - monotonic()))
                if "error" in response:
                    raise RuntimeError(f"Playwright MCP {method} failed: {response['error']}")
                if response.get("id") == identifier:
                    return response["result"]
            raise TimeoutError(f"Playwright MCP {method} timed out")

        Thread(target=read_responses, daemon=True).start()
        call(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                               "clientInfo": {"name": "Aegis hosted fixture", "version": "1"}})
        send({"method": "notifications/initialized"})
        result = call(2, "tools/call", {"name": "browser_navigate", "arguments": {"url": url}})
        if result.get("isError") or TITLE not in json.dumps(result):
            raise RuntimeError(f"Browser did not read the expected fixture: {result}")
        return TITLE


def exercise(bundle, scratch, manifest):
    paths = {name: bundle / path for name, path in manifest["components"].items()}
    node_version = subprocess.check_output([paths["node"], "--version"], text=True, timeout=30).strip()
    opencode_version = subprocess.check_output([paths["opencode"], "--version"], text=True, timeout=30).strip()
    llama_version = subprocess.check_output([paths["llama-server"], "--version"], stderr=subprocess.STDOUT,
                                            text=True, timeout=30).strip()
    if node_version != "v26.13.1" or "2.4.2" not in opencode_version or "12774" not in llama_version:
        raise RuntimeError("Unexpected bundled runtime version")

    with closing(socket.socket()) as port_probe:
        port_probe.bind(("127.0.0.1", 0))
        port = port_probe.getsockname()[1]
    inference = f"http://127.0.0.1:{port}"

    def request(route, data=None, timeout=5):
        req = Request(inference + route, data=json.dumps(data).encode() if data is not None else None,
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=timeout) as response:
            return json.load(response)

    command = [paths["llama-server"], "--offline", "--host", "127.0.0.1", "--port", str(port),
               "--jinja", "--no-webui", "--model", paths["model"], "--alias", ALIAS,
               "--chat-template-file", paths["model-template"], "--reasoning", "off",
               "--ctx-size", "8192", "--parallel", "1", "--threads", "4", "--no-warmup"]
    with fixture() as (origin, visited), running(command, scratch / "llama.log") as llama:
        deadline = monotonic() + 120
        while True:
            if llama.poll() is not None or monotonic() >= deadline:
                raise RuntimeError("Bundled llama-server failed to load the model in time")
            try:
                if request("/health", timeout=2).get("status") == "ok":
                    break
            except (URLError, TimeoutError):
                pass
            sleep(0.25)
        if [entry["id"] for entry in request("/v1/models")["data"]] != [ALIAS]:
            raise RuntimeError("Expected the bundled model on loopback")

        url = origin + "/fictional-guide"
        messages = [
            {"role": "system", "content": "Use the browser tool for this fictional fixture. Report the page title from the tool result."},
            {"role": "user", "content": f"Open {url} using the browser tool."},
        ]
        tool = {"type": "function", "function": {
            "name": NAVIGATE, "description": "Open a URL in the browser.",
            "parameters": {"type": "object", "properties": {"url": {"type": "string"}},
                           "required": ["url"], "additionalProperties": False},
        }}

        def complete(dialog):
            body = {"model": ALIAS, "messages": dialog, "tools": [tool], "tool_choice": "auto",
                    "temperature": 0, "seed": 42, "max_tokens": 180}
            return request("/v1/chat/completions", body, timeout=150)["choices"][0]

        first = complete(messages)
        calls = first["message"].get("tool_calls", [])
        if (first["finish_reason"] != "tool_calls" or len(calls) != 1
                or calls[0]["function"]["name"] != NAVIGATE
                or json.loads(calls[0]["function"]["arguments"]) != {"url": url}):
            raise RuntimeError("Local model did not emit the expected structured navigation call")
        browser = [paths["node"], paths["playwright-mcp"], "--browser", manifest["browser_name"],
                   "--executable-path", paths["browser"], "--headless", "--sandbox",
                   "--isolated", "--image-responses", "omit", "--allowed-origins", origin]
        title = browser_title(browser, scratch / "playwright.log", url)
        if not visited.wait(timeout=5):
            raise RuntimeError("The loopback fixture received no browser request")
        last = complete([*messages, first["message"],
                         {"role": "tool", "tool_call_id": calls[0]["id"],
                          "content": json.dumps({"title": title, "url": url})}])
        if TITLE not in (last["message"].get("content") or ""):
            raise RuntimeError("Local model did not return the browser's title")
    return {"node_version": node_version, "opencode_version": opencode_version, "llama_version": llama_version,
            "model": ALIAS, "browser": manifest["browser_name"], "sandbox_flag": True,
            "tool": NAVIGATE, "fixture_title": TITLE}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    if (platform.system() != "Windows" or platform.machine().lower() not in {"amd64", "x86_64"}
            or sys.version_info[:3] != (3, 15, 2)):
        raise RuntimeError("The smoke test requires the bundled Windows x64 Python 3.15.2")
    manifest = json.loads((args.bundle / "browser-bundle-manifest.json").read_bytes())
    result = exercise(args.bundle, args.scratch, manifest)
    print(json.dumps({**result, "platform": platform.system(), "architecture": platform.machine(),
                      "python": platform.python_version()}))


if __name__ == "__main__":
    main()
