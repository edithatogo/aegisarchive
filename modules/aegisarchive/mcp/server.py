#!/usr/bin/env python3
"""
AegisArchive - Model Context Protocol (MCP) Server
Zero external dependencies (Python 3 standard library only).
Allows MCP-compatible AI agents and IDEs to invoke AegisArchive tools.

Licensed under the Apache License, Version 2.0.
"""

import sys
import os
import json
import argparse

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if __package__ == "aegisarchive_mcp":
    from .profile_schema import validate as validate_schema
    from aegisarchive_cli.jobs import JobStore, STATES
else:
    if not __package__:
        # -I excludes the script directory; admit only this trusted checkout.
        sys.path.insert(0, REPO_ROOT)
    from mcp.profile_schema import validate as validate_schema
    from cli.jobs import JobStore, STATES

PROFILES_DIR = os.path.join(REPO_ROOT, "profiles")
DATA_ROOT = None

def list_profiles():
    profiles = []
    if os.path.isdir(PROFILES_DIR):
        for fname in sorted(os.listdir(PROFILES_DIR)):
            if fname.endswith(".json") and fname != "schema.json":
                p_path = os.path.join(PROFILES_DIR, fname)
                try:
                    with open(p_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        profiles.append({
                            "id": data.get("profile_id", fname[:-5]),
                            "name": data.get("profile_name", fname),
                            "description": data.get("description", ""),
                            "allowed_domains": data.get("target", {}).get("allowed_domains", []),
                            "path": p_path
                        })
                except Exception:
                    continue
    return profiles

def search_cdx(query, cdx_path):
    if not os.path.isfile(cdx_path):
        return {"error": f"CDX file not found: {cdx_path}"}
    matches = []
    query_lower = query.lower()
    with open(cdx_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith(" CDX"):
                continue
            parts = line.strip().split()
            if len(parts) >= 11:
                url = parts[2]
                mime = parts[3]
                status = parts[4]
                if query_lower in url.lower() or query_lower in mime.lower():
                    matches.append({
                        "url": url,
                        "mime": mime,
                        "status": status,
                        "length": parts[8],
                        "offset": parts[9],
                        "filename": parts[10]
                    })
    return {"matches": matches, "total_matches": len(matches)}

def handle_tool_call(tool_name, arguments):
    archive_dir = DATA_ROOT or os.path.join(REPO_ROOT, "archive")
    if tool_name in ('job_start', 'job_status', 'job_transition'):
        store = JobStore(os.path.join(archive_dir, 'jobs.sqlite'))
        try:
            if tool_name == 'job_start': return store.start(arguments.get('spec', {}), arguments.get('run_id'))
            if tool_name == 'job_status': return store.status(arguments.get('run_id', ''))
            return store.transition(arguments.get('run_id', ''), arguments.get('state', ''), arguments.get('event', ''))
        except (KeyError, ValueError):
            return {'error': 'Invalid job request'}
        finally: store.close()
    elif tool_name == "list_profiles":
        return {"profiles": list_profiles()}

    elif tool_name == "search_archive":
        query = arguments.get("query", "")
        cdx_path = arguments.get("cdx_path", "")
        if not cdx_path:
            # Look in the caller-selected writable archive directory.
            if os.path.isdir(archive_dir):
                cdxs = [os.path.join(archive_dir, f) for f in os.listdir(archive_dir) if f.endswith(".cdx")]
                if cdxs:
                    cdx_path = sorted(cdxs)[-1]
        if not cdx_path or not os.path.isfile(cdx_path):
            return {"error": "No CDX index file specified or found in the selected data root."}
        return search_cdx(query, cdx_path)

    elif tool_name == "validate_profile":
        profile_json = arguments.get("profile_json", "{}")
        try:
            data = json.loads(profile_json)
            with open(os.path.join(PROFILES_DIR, 'schema.json'), encoding='utf-8') as schema_file:
                validate_schema(data, json.load(schema_file))
            if not data.get("profile_id"):
                return {"valid": False, "error": "Missing 'profile_id'"}
            if not data.get("target", {}).get("allowed_domains"):
                return {"valid": False, "error": "Missing 'target.allowed_domains'"}
            return {"valid": True, "message": "Profile configuration is valid."}
        except Exception as e:
            return {"valid": False, "error": str(e)}

    return {"error": f"Unknown tool: {tool_name}"}

def _dispatch_request(req):
    """Dispatch one JSON-RPC 2.0 request dict. Returns a response dict, or None for notifications."""
    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params", {})

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {}
                },
                "serverInfo": {
                    "name": "aegisarchive-mcp",
                    "version": "1.0.0"
                }
            }
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": [
                    {
                        "name": "list_profiles",
                        "description": "List all available AegisArchive preservation profiles.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {}
                        }
                    },
                    {
                        "name": "search_archive",
                        "description": "Search local CDX indexes for captured URLs and MIME types.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "query": { "type": "string", "description": "Keyword or URL substring to search for" },
                                "cdx_path": { "type": "string", "description": "Optional path to .cdx index file" }
                            },
                            "required": ["query"]
                        }
                    },
                    {
                        "name": "validate_profile",
                        "description": "Validate a JSON profile against the AegisArchive schema.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "profile_json": { "type": "string", "description": "Raw JSON string of the profile" }
                            },
                            "required": ["profile_json"]
                        }
                    },
                    {
                        "name": "job_start",
                        "description": "Record a queued capture job; does not execute a capture.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "spec": {"type": "object", "properties": {"profile_id": {"type": "string"}},
                                         "required": ["profile_id"]},
                                "run_id": {"type": "string"}
                            },
                            "required": ["spec"]
                        }
                    },
                    {
                        "name": "job_status",
                        "description": "Read a recorded job's lifecycle state.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"run_id": {"type": "string"}},
                            "required": ["run_id"]
                        }
                    },
                    {
                        "name": "job_transition",
                        "description": "Update a recorded job state; does not run or stop a worker.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "run_id": {"type": "string"},
                                "state": {"type": "string", "enum": sorted(STATES)},
                                "event": {"type": "string"}
                            },
                            "required": ["run_id", "state"]
                        }
                    }
                ]
            }
        }
    if method == "tools/call":
        tool_name = params.get("name")
        tool_args = params.get("arguments", {})
        tool_result = handle_tool_call(tool_name, tool_args)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "isError": "error" in tool_result,
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(tool_result, indent=2)
                    }
                ]
            }
        }
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {
            "code": -32601,
            "message": f"Method not found: {method}"
        }
    }

def rpc_error(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_request(req):
    """Validate an RPC envelope; notifications never produce replies."""
    if not isinstance(req, dict) or req.get('jsonrpc') != '2.0' or not isinstance(req.get('method'), str):
        return rpc_error(None, -32600, 'Invalid Request')
    req_id = req.get('id')
    notification = 'id' not in req
    if isinstance(req_id, (dict, list, bool)):
        return rpc_error(None, -32600, 'Invalid Request')
    params = req.get('params', {})
    if not isinstance(params, dict):
        return None if notification else rpc_error(req_id, -32602, 'Invalid params')
    if req['method'] == 'tools/call' and not isinstance(params.get('arguments', {}), dict):
        return None if notification else rpc_error(req_id, -32602, 'Invalid params')
    try:
        result = _dispatch_request(req)
    except Exception:
        result = rpc_error(req_id, -32603, 'Internal error')
    return None if notification else result


def process_line(line):
    """Parse a line without exposing internal paths or tracebacks on the wire."""
    try:
        req = json.loads(line)
    except (ValueError, TypeError):
        return json.dumps(rpc_error(None, -32700, 'Parse error')) + "\n"
    response = handle_request(req)
    return None if response is None else json.dumps(response) + "\n"

def main(argv=None):
    """Stdio JSON-RPC 2.0 loop for Model Context Protocol."""
    global DATA_ROOT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=os.path.abspath,
                        help="Writable archive directory (default: archive/ beside the application)")
    DATA_ROOT = parser.parse_args(argv).data_root
    while True:
        line = sys.stdin.readline()
        if not line:
            break
        out = process_line(line)
        if out is not None:
            sys.stdout.write(out)
            sys.stdout.flush()

if __name__ == "__main__":
    main()
