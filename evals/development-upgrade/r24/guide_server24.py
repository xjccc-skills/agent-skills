"""Private, one-session stdio MCP server. Only in-memory page IDs are addressable."""
import json
from pathlib import Path
import sys


TOOL = "read_guides"
VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")


def schema(pages):
    return {
        "name": TOOL,
        "description": "仅在确有需要时一次读取所需的全部专题。无需补充资料时直接答题。",
        "inputSchema": {
            "type": "object", "additionalProperties": False, "required": ["pages"],
            "properties": {"pages": {"type": "array", "minItems": 1, "maxItems": len(pages),
                                     "uniqueItems": True, "items": {"type": "string", "enum": list(pages)}}},
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    }


def selection(arguments, pages):
    keys = arguments.get("pages") if isinstance(arguments, dict) else None
    if (not isinstance(keys, list) or not keys or arguments.keys() != {"pages"}
            or any(not isinstance(k, str) or k not in pages for k in keys)
            or len(set(keys)) != len(keys)):
        raise ValueError("invalid guide selection")
    return keys


def content(keys, pages):
    return [{"type": "text", "text": "\n\n".join(f"[{k}]\n{pages[k]}" for k in keys)}]


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def serve(root):
    pages = json.loads((root / "pages.json").read_text(encoding="utf-8"))
    initialized = advertised = False
    read = False
    # Reopening the server must not reset the per-session read limit.
    with (root / "reads.jsonl").open("x", encoding="utf-8") as log:
        for line in sys.stdin.buffer:
            response_id = None
            try:
                request = json.loads(line, object_pairs_hook=unique)
                if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
                    raise ValueError
                method = request.get("method")
                if "id" not in request and isinstance(method, str) and method.startswith("notifications/"):
                    continue
                if type(request.get("id")) not in (int, str):
                    raise ValueError
                response_id = request["id"]
                params = request.get("params", {})
                if not isinstance(params, dict):
                    raise ValueError
                if method == "initialize" and not initialized:
                    version = params.get("protocolVersion")
                    result = {"protocolVersion": version if version in VERSIONS else VERSIONS[-1],
                              "capabilities": {"tools": {}}, "serverInfo": {"name": "guides", "version": "1.0"}}
                    initialized = True
                elif method == "ping":
                    result = {}
                elif method == "tools/list" and initialized:
                    result = {"tools": [schema(pages)]}
                    if not advertised:
                        print("[]", file=log, flush=True)
                        advertised = True
                elif method == "tools/call":
                    if not advertised or read or params.get("name") != TOOL:
                        raise ValueError
                    keys = selection(params.get("arguments"), pages)
                    read = True
                    print(json.dumps(keys), file=log, flush=True)
                    result = {"content": content(keys, pages)}
                else:
                    response = {"error": {"code": -32601, "message": "Method not found"}}
                    print(json.dumps({"jsonrpc": "2.0", "id": response_id, **response}), flush=True)
                    continue
                response = {"result": result}
            except (ValueError, RecursionError):
                print("null", file=log, flush=True)
                response = {"error": {"code": -32602, "message": "Invalid guide request"}}
            print(json.dumps({"jsonrpc": "2.0", "id": response_id, **response}), flush=True)


if __name__ == "__main__":
    serve(Path(__file__).resolve().parent)
