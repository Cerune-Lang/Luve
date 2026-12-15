"""Local access to a fixed set of Cerune manuals and reviewed Paletta cases."""
import argparse
import hashlib
from pathlib import Path
import re
import sys
import threading

import anyio
from mcp import types
from mcp.server import MCPServer

from cerune_paletta import load_plan, verify
from cerune_paletta.runner import execute, Limits

LOOKUP = Path(__file__).with_name("lookup.ceru").read_bytes()
GUIDES = ("reference/language", "reference/cli", "design/architecture",
          "design/project-core", "design/observation-bundle")


def read_guides(root):
    root = root.resolve(strict=True)
    result = {}
    for guide in GUIDES:
        for lang in ("ja", "en"):
            relative = f"{guide}.{lang}.md"
            file = root / relative
            if file.resolve(strict=True) != file or not file.is_file():
                raise ValueError("expected a regular guide inside the documentation directory")
            with file.open("rb") as stream:
                data = stream.read(1024 * 1024 + 1)
            if len(data) > 1024 * 1024:
                raise ValueError("guide exceeds 1 MiB")
            result[f"cerune://docs/{relative}"] = data.decode("utf-8")
    return result


def register_guide(server, uri, text):
    @server.resource(uri, name=uri.split("/")[-1], mime_type="text/markdown")
    def guide() -> str:
        return text


def lookup(binary, mode, query, values, route="vm"):
    """Exchange bounded, LF-delimited text with the packaged Cerune program."""
    if (mode not in ("case", "find") or not 1 <= len(query) <= 128 or not query.strip()
            or any(c in query for c in "\r\n\0")):
        raise ValueError("invalid lookup")
    data = ("\n".join([mode, query, *values]) + "\n").encode()
    status, code, out, err = execute(binary, LOOKUP, route, Limits(milliseconds=15000), stdin=data)
    if status != "exited" or code or err or not re.fullmatch(rb"(?:[1-9][0-9]{0,7}\n){0,12}0\n", out):
        raise ValueError("incomplete lookup")
    indexes = [int(i)-1 for i in out.splitlines()[:-1]]
    if (indexes != sorted(set(indexes)) or any(i >= len(values) for i in indexes)
            or (mode == "case" and len(indexes) > 1)):
        raise ValueError("invalid row index")
    return indexes


def create_server(docs, compiler=None, plan=None):
    if compiler is None and plan is not None:
        raise ValueError("provide a compiler to use a plan")
    guides = read_guides(docs)
    server = MCPServer("Luve", version="0.1.0", log_level="CRITICAL")
    for uri, text in guides.items():
        register_guide(server, uri, text)
    if compiler is None:
        return server

    binary = compiler.resolve(strict=True)
    if not binary.is_file():
        raise ValueError("compiler is not a file")
    with binary.open("rb") as stream:
        pin = hashlib.file_digest(stream, "sha256").digest()
    busy = threading.Lock()

    def guarded(task, *args):
        if not busy.acquire(blocking=False):
            return {"error": "busy"}
        try:
            with binary.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").digest() != pin:
                    return {"error": "compiler-changed"}
            return task(*args)
        except (ValueError, OSError):
            return {"error": "operation-unavailable"}
        finally:
            busy.release()

    read = types.ToolAnnotations(read_only_hint=True, open_world_hint=False)

    def search(query, lang):
        if lang not in ("ja", "en"):
            return {"error": "invalid-language"}
        lines = [(uri, number, text) for uri, doc in guides.items() if uri.endswith(f".{lang}.md")
                 for number, text in enumerate(doc.splitlines(), 1)]
        indexes = lookup(binary, "find", query, [line[2] for line in lines])
        return {"hits": [{"uri": lines[i][0], "line": lines[i][1], "text": lines[i][2][:320]}
                         for i in indexes]}

    @server.tool(structured_output=True, annotations=read)
    async def cerune_search(query: str, language: str = "ja") -> dict[str, object]:
        """Find literal text in local Cerune manuals. Language is ja or en. ASCII ignores case."""
        if not 1 <= len(query) <= 128 or not query.strip() or any(c in query for c in "\r\n\0"):
            return {"error": "invalid-query"}
        return await anyio.to_thread.run_sync(guarded, search, query, language)

    if plan is not None:
        cases = load_plan(plan)
        names = sorted(cases)

        @server.tool(structured_output=True, annotations=read)
        def paletta_cases() -> dict[str, object]:
            """List names approved at startup. No programs are executed."""
            return {"cases": names}

        def run(name):
            if not re.fullmatch("[a-z][a-z0-9_-]{0,47}", name):
                return {"error": "unknown-case"}
            indexes = lookup(binary, "case", name, names)
            if not indexes or names[indexes[0]] != name:
                return {"error": "unknown-case"}
            return verify(binary, cases[name])

        @server.tool(structured_output=True, annotations=types.ToolAnnotations(
            read_only_hint=False, destructive_hint=False, open_world_hint=False))
        async def paletta_verify(name: str) -> dict[str, object]:
            """Run one approved case on HIR, MIR, SSA and VM. Return a redacted Paletta record."""
            return await anyio.to_thread.run_sync(guarded, run, name)

    return server


def main():
    parser = argparse.ArgumentParser(description="Serve local Cerune guides over MCP stdio.")
    parser.add_argument("--docs", type=Path, required=True)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--plan", type=Path)
    args = parser.parse_args()
    try:
        server = create_server(args.docs, args.compiler, args.plan)
    except (ImportError, ValueError, OSError, RecursionError):
        print("Check the Cerune docs, optional Paletta installation, compiler and approved plan.",
              file=sys.stderr)
        return 2
    server.run(transport="stdio")
    return 0


if __name__ == "__main__":
    sys.exit(main())
