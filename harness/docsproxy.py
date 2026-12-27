"""The builder's restricted view of the documentation MCP server: vendor documentation only, every call recorded.

The builder talks to the harness's proxy, never to the server. The tool list is this file's own, so nothing else the
server offers (the repository's documents, other tools) is visible or callable, and the server's wording that points at
them never reaches the model.

python3 harness/docsproxy.py <url> [--ca FILE] [--pages FILE]    check that the server can serve a run

With --pages (arms/corrected-pages.json, made by ladder/page_corrections.py) the "Return values" part of the named pages is replaced on its way to the
builder; the library itself is not changed. Without it every answer passes as the server gave it.
"""
import hashlib
import json
import re
import ssl
import sys
import threading
import time
import urllib.request
from pathlib import Path

PREFIX = "vendor/"
MAX_K = 8
TOOLS = [
    {"name": "search_vendor_docs",
     "description": "Semantic search over upstream product documentation (Authentik, Ansible, Terraform, Traefik, "
                    "Proxmox and others) at the versions this lab runs. Use it for how a product itself works: a config "
                    "option, an API endpoint, a module parameter, an environment variable. Returns a list of "
                    "{file_path, heading_path, component, version, source_url, chunk_text, score}, best first. Fetch a "
                    "whole page with get_document(file_path).",
     "inputSchema": {"type": "object", "required": ["query"], "properties": {
         "query": {"type": "string", "description": "what you need, in plain words"},
         "component": {"type": "string", "description": "exact component id from list_components, to narrow the search"},
         "k": {"type": "integer", "description": f"number of results, at most {MAX_K}"}}}},
    {"name": "list_components",
     "description": "Every upstream product indexed for search_vendor_docs, with its version. Use it for valid "
                    "`component` values.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "get_document",
     "description": "The full text of one documentation page, by the file_path of a search_vendor_docs result.",
     "inputSchema": {"type": "object", "required": ["file_path"], "properties": {
         "file_path": {"type": "string", "description": "a path starting vendor/"}}}},
]


class Upstream:
    """A minimal MCP client for a streamable HTTP server. Certificates are always verified."""

    def __init__(self, url: str, ca: str | None = None, timeout_s: int = 60):
        self.url, self.timeout_s = url, timeout_s
        self.context = ssl.create_default_context(cafile=ca) if url.startswith("https:") else None
        self.session, self.ident, self.ready = None, 0, False

    def post(self, method: str, params: dict | None, notify: bool = False):
        body = {"jsonrpc": "2.0", "method": method, **({} if params is None else {"params": params})}
        if not notify:
            self.ident += 1
            body["id"] = self.ident
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        request = urllib.request.Request(self.url, json.dumps(body).encode(), headers)
        with urllib.request.urlopen(request, context=self.context, timeout=self.timeout_s) as reply:
            self.session = reply.headers.get("Mcp-Session-Id") or self.session
            text = reply.read().decode()
        if notify:
            return None
        lines = [line[5:].strip() for line in text.splitlines() if line.startswith("data:")]
        answer = json.loads(lines[-1] if lines else text)
        if "error" in answer:
            raise OSError(f"{method}: {answer['error'].get('message')}")
        return answer["result"]

    def request(self, method: str, params: dict | None = None):
        for attempt in (1, 2):
            try:
                if not self.ready:
                    self.session = None
                    self.post("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                                             "clientInfo": {"name": "builder-harness", "version": "1"}})
                    self.post("notifications/initialized", None, notify=True)
                    self.ready = True
                return self.post(method, params)
            except (OSError, ValueError, KeyError):
                self.ready = False           # a restarted server forgets the session
                if attempt == 2:
                    raise


def objects(text: str) -> list[dict]:
    """The JSON objects in a tool result, which may be one list or one object after another."""
    decoder, at, found = json.JSONDecoder(), 0, []
    while (at := text.find("{", at)) >= 0:
        try:
            item, at = decoder.raw_decode(text, at)
        except ValueError:
            at += 1
            continue
        found.append(item)
    return found


def vendor_path(path) -> bool:
    return isinstance(path, str) and path.startswith(PREFIX) and ".." not in path.split("/") and "\\" not in path


def refused(name: str, arguments: dict) -> tuple[dict, str | None]:
    """The arguments to forward, or why the call is refused. Unknown arguments are dropped."""
    text = lambda key: isinstance(arguments.get(key), str) and arguments[key].strip()
    if name == "list_components":
        return {}, None
    if name == "get_document":
        if not vendor_path(arguments.get("file_path")):
            return {}, "only documentation pages (a file_path starting vendor/) can be fetched"
        return {"file_path": arguments["file_path"]}, None
    if name == "search_vendor_docs":
        if not text("query"):
            return {}, "query is required"
        sent = {"query": arguments["query"]}
        if text("component"):
            sent["component"] = arguments["component"]
        k = arguments.get("k")
        if isinstance(k, (int, str)) and str(k).isdigit():
            sent["k"] = max(1, min(int(k), MAX_K))
        return sent, None
    return {}, f"there is no tool named {name}"


def corrected_page(text: str, page: dict) -> str | None:
    """A fetched page with its corrected return values, or None if it is not the page the correction was made for. The server puts one header line
    and an empty line before the page; they stay."""
    header, _, body = text.partition("\n\n")
    if hashlib.sha256(body.encode()).hexdigest() != page["page_sha256"] or not body.endswith(page["before"]):
        return None
    return f"{header}\n\n{body[:-len(page['before'])]}{page['after']}"


def corrected_hits(text: str, pages: dict) -> tuple[str, list[str], list[str]]:
    """One search result part with corrected return values: the new text, the pages corrected in it, and those whose text was not the expected one."""
    done, unexpected, hits = [], [], objects(text)
    for hit in hits:
        page = pages.get(hit.get("file_path"))
        if page and str(hit.get("heading_path")).endswith("> Return values"):
            if hit.get("chunk_text") == page["before"].strip():
                hit["chunk_text"] = page["after"].strip()
                done.append(hit["file_path"])
            else:
                unexpected.append(hit["file_path"])
    return ("\n".join(json.dumps(h, indent=2, ensure_ascii=False) for h in hits) if done else text), done, unexpected


class VendorDocs:
    """Answers the MCP messages of one run. `log` gets one JSON line per tool call, with the returned text. `pages` holds corrected pages by path;
    a page that is not the one its correction was made for is passed on as it is and logged under "not_corrected": such a run does not count."""

    def __init__(self, upstream, log: Path, suggest: bool = False, pages: dict | None = None):
        self.upstream, self.log, self.lock, self.suggest, self.pages = upstream, log, threading.Lock(), suggest, pages or {}

    def correct(self, name: str, arguments: dict, text: str, record: dict) -> str:
        if name == "search_vendor_docs":
            text, done, unexpected = corrected_hits(text, self.pages)
        elif name == "get_document" and (page := self.pages.get(arguments.get("file_path"))):
            new = corrected_page(text, page)
            text, done, unexpected = (text, [], [arguments["file_path"]]) if new is None else (new, [arguments["file_path"]], [])
        else:
            return text
        for key, paths in (("corrected", done), ("not_corrected", unexpected)):
            if paths:
                record[key] = record.get(key, []) + paths
        return text

    def handle(self, message: dict) -> dict | None:
        method, ident = message.get("method"), message.get("id")
        if ident is None:
            return None                      # a notification
        reply = {"jsonrpc": "2.0", "id": ident}
        params = message.get("params") or {}
        if method == "initialize":
            reply["result"] = {"protocolVersion": params.get("protocolVersion") or "2025-03-26",
                               "capabilities": {"tools": {}}, "serverInfo": {"name": "vendor-docs", "version": "1"}}
        elif method == "tools/list":
            reply["result"] = {"tools": TOOLS}
        elif method == "ping":
            reply["result"] = {}
        elif method == "tools/call":
            with self.lock:
                reply["result"] = self.call(str(params.get("name")), params.get("arguments") or {})
        else:
            reply["error"] = {"code": -32601, "message": "method not found"}
        return reply

    def call(self, name: str, arguments: dict) -> dict:
        started = time.monotonic()
        record = {"time": time.strftime("%Y-%m-%d %H:%M:%S %z"), "tool": name, "arguments": arguments}
        sent, why = refused(name, arguments)
        if why:
            record["refused"] = why
            result = {"content": [{"type": "text", "text": f"ERROR: {why}"}], "isError": True}
        else:
            try:
                result = self.upstream.request("tools/call", {"name": name, "arguments": sent})
            except (OSError, ValueError, KeyError) as error:
                record["failed"] = str(error)[:300]
                result = {"content": [{"type": "text", "text": "ERROR: the documentation server did not answer"}],
                          "isError": True}
        content, dropped = [], 0
        for part in result.get("content") or []:
            text = part.get("text", "")
            if name == "search_vendor_docs" and any("file_path" in o and not vendor_path(o["file_path"]) for o in objects(text)):
                dropped += 1                 # never pass on anything that is not vendor documentation
                continue
            if self.pages and not result.get("isError"):
                text = self.correct(name, arguments, text, record)
            content.append({"type": "text", "text": text})
        text = "\n".join(part["text"] for part in content)
        error = bool(result.get("isError")) or text.startswith("ERROR:")
        if self.suggest and name == "get_document" and error and "no such file" in text and not why:
            text += self.nearest(arguments.get("file_path", ""))       # prototype: off in every arm run so far
            content = [{"type": "text", "text": text}]
        record.update(seconds=round(time.monotonic() - started, 3), error=error, dropped=dropped,
                      chars=len(text), tokens_estimate=len(text) // 4, content=text)
        if name == "search_vendor_docs" and not error:
            record["hits"] = [{"rank": n, "file_path": o["file_path"], "heading": o.get("heading_path"),
                               "component": o.get("component"), "version": o.get("version"), "score": o.get("score")}
                              for n, o in enumerate((o for o in objects(text) if "file_path" in o), 1)]
        with self.log.open("a") as out:
            out.write(json.dumps(record) + "\n")
        return {"content": content or [{"type": "text", "text": "[]"}], "isError": error}


def nearest(self, path: str) -> str:
    """Existing pages whose search matches the words of a path that does not exist."""
    parts = path.split("/")
    query = " ".join(re.findall(r"[A-Za-z0-9]+", "/".join(parts[-2:]).rsplit(".", 1)[0].replace("_", " ")))
    arguments = {"query": query, "k": 5, **({"component": parts[1]} if len(parts) > 2 and parts[0] == "vendor" else {})}
    try:
        found = self.upstream.request("tools/call", {"name": "search_vendor_docs", "arguments": arguments})
    except (OSError, ValueError, KeyError):
        return ""
    paths = list(dict.fromkeys(o["file_path"] for c in found.get("content") or [] for o in objects(c.get("text", ""))
                               if "file_path" in o and vendor_path(o["file_path"])))
    return ("\nDid you mean one of these? Open one with get_document, or search again:\n" + "\n".join(paths)) if paths else ""


VendorDocs.nearest = nearest


def ready(upstream) -> str | None:
    """Why the server cannot serve a run, or None. A run with a half-working library would measure the outage."""
    try:
        offered = {t["name"] for t in upstream.request("tools/list")["tools"]}
        missing = sorted({t["name"] for t in TOOLS} - offered)
        if missing:
            return f"the server does not offer {', '.join(missing)}"
        found = upstream.request("tools/call", {"name": "search_vendor_docs",
                                                "arguments": {"query": "LDAP provider", "component": "authentik", "k": 1}})
        text = "\n".join(c.get("text", "") for c in found.get("content") or [])
        if not any("file_path" in o for o in objects(text)):
            return "a search of the Authentik documentation returns nothing"
    except (OSError, ValueError, KeyError) as error:
        return f"the server did not answer: {str(error)[:200]}"
    return None


def uncorrectable(upstream, pages: dict) -> str | None:
    """Why the corrections do not fit the library as it is now, or None. Each page is fetched and compared."""
    for path, page in sorted(pages.items()):
        try:
            answer = upstream.request("tools/call", {"name": "get_document", "arguments": {"file_path": path}})
        except (OSError, ValueError, KeyError) as error:
            return f"the server did not answer: {str(error)[:200]}"
        if corrected_page("\n".join(c.get("text", "") for c in answer.get("content") or []), page) is None:
            return f"{path} is not the page its correction was made for"
    return None


def main() -> int:
    option = lambda name: sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None
    upstream = Upstream(sys.argv[1], option("--ca"))
    why = ready(upstream)
    if not why and option("--pages"):
        why = uncorrectable(upstream, json.loads(Path(option("--pages")).read_text()))
    print(why or "ready")
    return 1 if why else 0


if __name__ == "__main__":
    sys.exit(main())
