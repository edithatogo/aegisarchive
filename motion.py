"""Bounded local task observations, interval accounting and event-log exchange."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

VERSION = "0.1.0"
SCHEMA = "aegis-motion/1"
LIMIT = 8 * 1024 * 1024
KINDS = {"task_start", "task_pause", "task_resume", "task_complete", "handoff", "observation"}
STATES = {"active", "waiting", "idle", "unknown", "focus"}
FIELDS = {"id", "at", "kind", "actor", "case", "task", "label", "source", "until", "state", "to_actor"}
LIFECYCLE = {"task_start": "start", "task_pause": "suspend", "task_resume": "resume", "task_complete": "complete"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2).encode() + b"\n"


def unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def read_json(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("input exceeds 8 MiB")
    def invalid(_):
        raise ValueError("non-finite JSON number")
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=invalid), digest(raw)


def token(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}", value):
        raise ValueError("invalid identifier")
    return value


def instant(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value):
        raise ValueError("canonical timestamps require UTC Z")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def union(intervals):
    result = []
    for start, end in sorted(intervals):
        if start >= end:
            continue
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(end, result[-1][1]))
        else:
            result.append((start, end))
    return result


def difference(intervals, excluded):
    result = union(intervals)
    for left, right in union(excluded):
        result = [(a, b) for start, end in result for a, b in
                  ((start, min(end, left)), (max(start, right), end)) if a < b]
    return result


def seconds(intervals):
    return sum((end - start).total_seconds() for start, end in union(intervals))


def prepare(document):
    if not isinstance(document, dict) or document.get("schema_version") != SCHEMA or set(document) - {"schema_version", "events", "corrections", "provenance", "snapshot_at"}:
        raise ValueError("unsupported document contract")
    if "snapshot_at" in document:
        instant(document["snapshot_at"])
    events = document.get("events")
    if not isinstance(events, list) or not events or len(events) > 10000:
        raise ValueError("require 1..10000 explicit events")
    events = [dict(e) for e in events]
    if any(not isinstance(e.get("id"), str) for e in events) or len({e["id"] for e in events}) != len(events):
        raise ValueError("event IDs must be unique strings")
    positions = {e["id"]: i for i, e in enumerate(events)}
    audit, corrected = [], set()
    corrections = document.get("corrections", [])
    if not isinstance(corrections, list) or len(corrections) > len(events):
        raise ValueError("invalid corrections")
    for edit in corrections:
        if not isinstance(edit, dict) or set(edit) != {"event_id", "replacement", "reviewer", "reason"}:
            raise ValueError("correction requires target, replacement, reviewer and reason")
        target = edit["event_id"]
        token(edit["reviewer"])
        if target not in positions or target in corrected or not isinstance(edit["reason"], str) or not 1 <= len(edit["reason"]) <= 256:
            raise ValueError("invalid or repeated correction")
        replacement = edit["replacement"]
        if replacement is not None and (not isinstance(replacement, dict) or replacement.get("id") != target):
            raise ValueError("correction must retain event identity")
        audit.append({**edit, "before": events[positions[target]]})
        events[positions[target]] = replacement
        corrected.add(target)
    events = [e for e in events if e is not None]
    if not events:
        raise ValueError("corrections removed every event")
    previous = None
    for e in events:
        if set(e) - FIELDS or not {"id", "at", "kind", "actor", "case", "label", "source"}.issubset(e):
            raise ValueError("unsupported event fields")
        for name in ("id", "actor", "case", "source"):
            token(e[name])
        if not isinstance(e["label"], str) or not 1 <= len(e["label"]) <= 256 or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF or ord(c) in {0xFFFE, 0xFFFF} for c in e["label"]):
            raise ValueError("invalid event label")
        when = instant(e["at"])
        if previous is not None and when < previous:
            raise ValueError("events must be chronological; corrections cannot silently reorder")
        previous = when
        if e["kind"] not in KINDS:
            raise ValueError("unknown event kind")
        if "task" in e:
            token(e["task"])
        if e["kind"] == "observation":
            if e.get("state") not in STATES or instant(e.get("until")) <= when or "to_actor" in e:
                raise ValueError("observation requires a positive explicit interval and known state")
        elif not e.get("task") or {"state", "until"}.intersection(e):
            raise ValueError("lifecycle requires task identity, no interval fields")
        if e["kind"] == "handoff":
            token(e.get("to_actor"))
            if e["actor"] == e["to_actor"]:
                raise ValueError("handoff requires a different actor")
        elif "to_actor" in e:
            raise ValueError("recipient only belongs to handoff")
    return events, audit


def analyse(events, snapshot_at=None):
    cutoff = instant(snapshot_at) if snapshot_at is not None else None
    if cutoff is not None and any(instant(e.get("until", e["at"])) > cutoff for e in events):
        raise ValueError("event extends beyond explicit snapshot horizon")
    tasks, completed, handoffs = {}, defaultdict(list), []
    for e in events:
        if e["kind"] == "observation":
            continue
        task, at, kind = e["task"], instant(e["at"]), e["kind"]
        if kind == "task_start":
            if task in tasks:
                raise ValueError("task instance already started")
            tasks[task] = dict(case=e["case"], label=e["label"], actor=e["actor"], start=at, opened=at, state="active", intervals=[])
            continue
        if task not in tasks:
            raise ValueError("lifecycle without task_start")
        t = tasks[task]
        if (e["case"], e["label"], e["actor"]) != (t["case"], t["label"], t["actor"]) or t["state"] == "complete":
            raise ValueError("task context mismatch or event after completion")
        if kind == "task_resume":
            if t["state"] != "paused":
                raise ValueError("resume requires paused task")
            t.update(state="active", opened=at)
            continue
        if kind in {"task_pause", "handoff"} and t["state"] != "active":
            raise ValueError("pause/handoff requires active task")
        if t["state"] == "active":
            t["intervals"].append((t["actor"], t["opened"], at))
        if kind == "handoff":
            handoffs.append({"event_id": e["id"], "task": task, "from": e["actor"], "to": e["to_actor"]})
            t.update(actor=e["to_actor"], opened=at)
        elif kind == "task_pause":
            t["state"] = "paused"
        else:
            t.update(state="complete", end=at)
            completed[e["case"]].append(e["label"])
    censored_cases = set()
    for t in tasks.values():
        if t["state"] == "complete":
            continue
        if cutoff is None:
            raise ValueError("incomplete lifecycle: closed-task profile requires completion")
        censored_cases.add(t["case"])
        if t["state"] == "active":
            t["intervals"].append((t["actor"], t["opened"], cutoff))
        t["end"] = cutoff
    for e in events:
        if e["kind"] == "observation" and e.get("task"):
            if e["task"] not in tasks or e["case"] != tasks[e["task"]]["case"]:
                raise ValueError("observation task/case reference does not resolve")
    rows, global_active = [], defaultdict(list)
    for task, t in tasks.items():
        buckets = defaultdict(list)
        waiting_ids = set()
        for actor, start, end in t["intervals"]:
            states = defaultdict(list)
            waiting_candidates = []
            for e in events:
                if e["kind"] == "observation" and e["actor"] == actor and (not e.get("task") or e["task"] == task):
                    a, b = max(start, instant(e["at"])), min(end, instant(e["until"]))
                    if a < b:
                        states[e["state"]].append((a, b))
                        if e["state"] == "waiting":
                            waiting_candidates.append((e["id"], a, b))
            waiting_ids.update(i for i, a, b in waiting_candidates if difference([(a, b)], states["unknown"] + states["idle"]))
            excluded = states["unknown"]
            for state in ("idle", "waiting", "active"):
                spans = difference(states[state], excluded)
                buckets[state].extend(spans)
                excluded = union(excluded + spans)
                if state == "active":
                    global_active[actor].extend(spans)
            classified = union(buckets["idle"] + buckets["waiting"] + buckets["active"])
            buckets["unknown"].extend(difference([(start, end)], classified))
        elapsed = (t["end"] - t["start"]).total_seconds()
        paused = elapsed - sum((b - a).total_seconds() for _, a, b in t["intervals"])
        rows.append({"task": task, "case": t["case"], "label": t["label"], "elapsed_seconds": elapsed, "paused_seconds": paused, "waiting_event_ids": sorted(waiting_ids), **{s + "_seconds": seconds(buckets[s]) for s in ("active", "waiting", "idle", "unknown")}})
        if cutoff is not None:
            rows[-1].update(status="complete" if t["state"] == "complete" else "right_censored")
            if t["state"] != "complete":
                rows[-1]["state_at_cutoff"] = t["state"]
    variants = Counter(tuple(v) for case, v in completed.items() if case not in censored_cases)
    hypotheses = [{"task": r["task"], "hypothesis": "Investigate recorded waiting; its cause is unestablished", "basis": "observational", "causal_proof": False, "event_ids": r["waiting_event_ids"]} for r in rows if r["waiting_seconds"] > 0]
    report = {"schema_version": SCHEMA, "event_count": len(events), "observation_count": sum(e["kind"] == "observation" for e in events), "tasks": rows, "global_active_seconds": sum(seconds(v) for v in global_active.values()), "variants": [{"activities": list(k), "cases": v} for k, v in sorted(variants.items())], "handoffs": handoffs, "hypotheses": hypotheses, "scope": "Descriptive explicit observations; focus is not task activity. Per-task overlaps are not additive; global active time is unioned per actor. No causal inference."}

    if cutoff is not None:
        report.update(snapshot_at=snapshot_at, censored_cases=sorted(censored_cases))
        report["scope"] += " Right-censored tasks are observed only to the explicit horizon; their cases are excluded from variants. No case-completion inference."
    return report


def exports(events):
    # Official published XSD has no target namespace; emit its literal shape.
    def node(parent, tag, **attrs):
        return ET.SubElement(parent, tag, attrs)
    log = ET.Element("log", {"xes.version": "2.0", "xes.features": ""})
    for name, prefix in (("Concept", "concept"), ("Time", "time"), ("Lifecycle", "lifecycle"), ("Organizational", "org")):
        node(log, "extension", name=name, prefix=prefix, uri=f"http://www.xes-standard.org/{prefix}.xesext")
    node(log, "classifier", name="Activity", keys="concept:name", scope="event")
    traces, objects, oevents = {}, {}, []
    attributes = {"activity": "string", "source": "string", "kind": "string", "state": "string", "until": "time"}
    for e in events:
        if e["case"] not in traces:
            traces[e["case"]] = node(log, "trace")
            node(traces[e["case"]], "string", key="concept:name", value=e["case"])
        event = node(traces[e["case"]], "event")
        for key, value in (("concept:name", e["label"]), ("org:resource", e["actor"]), ("aegis:event_id", e["id"]), ("aegis:kind", e["kind"])):
            node(event, "string", key=key, value=value)
        node(event, "date", key="time:timestamp", value=e["at"])
        if e["kind"] in LIFECYCLE:
            node(event, "string", key="lifecycle:transition", value=LIFECYCLE[e["kind"]])
        for key in ("task", "source", "state", "to_actor"):
            if key in e:
                node(event, "string", key="concept:instance" if key == "task" else "aegis:" + key, value=e[key])
        if "until" in e:
            node(event, "date", key="aegis:until", value=e["until"])
        links = []
        for key, typ, qualifier in (("case", "case", "case"), ("task", "task", "task"), ("actor", "actor", "actor"), ("to_actor", "actor", "recipient")):
            if e.get(key):
                oid = typ + ":" + e[key]
                objects.setdefault(oid, {"id": oid, "type": typ, "attributes": [], "relationships": []})
                links.append({"objectId": oid, "qualifier": qualifier})
        attrs = {"activity": e["label"], "source": e["source"], "kind": e["kind"]}
        attrs.update({k: e[k] for k in ("state", "until") if k in e})
        oevents.append({"id": e["id"], "type": e["kind"], "time": e["at"], "attributes": [{"name": k, "value": v} for k, v in attrs.items()], "relationships": links})
    ocel = {"eventTypes": [{"name": k, "attributes": [{"name": n, "type": t} for n, t in attributes.items()]} for k in sorted({e["kind"] for e in events})], "objectTypes": [{"name": t, "attributes": []} for t in sorted({o["type"] for o in objects.values()})], "objects": list(objects.values()), "events": oevents}
    return ocel, ET.tostring(log, encoding="utf-8", xml_declaration=True)


def activitywatch(document, actor, provider_version):
    token(actor)
    token(provider_version)
    if not isinstance(document, dict):
        raise ValueError("ActivityWatch input must be a bucket object")
    buckets = document.get("buckets", {"selected-bucket": document})
    if not isinstance(buckets, dict):
        raise ValueError("ActivityWatch buckets must be an object mapping")
    events = []
    for bid, bucket in buckets.items():
        if not isinstance(bucket, dict) or not isinstance(bucket.get("events"), list):
            raise ValueError("ActivityWatch bucket requires an events array")
        typ = bucket.get("type")
        if typ not in {"currentwindow", "afkstatus"}:
            raise ValueError("only currentwindow/afkstatus ActivityWatch buckets are supported")
        case = "aw:" + digest(str(bid).encode())[:20]
        for index, event in enumerate(bucket.get("events", [])):
            if not isinstance(event, dict) or not isinstance(event.get("timestamp"), str):
                raise ValueError("ActivityWatch event requires an object with a timestamp string")
            if typ == "afkstatus" and not isinstance(event.get("data"), dict):
                raise ValueError("ActivityWatch AFK event requires a data object")
            at = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
            duration = event["duration"]
            if at.tzinfo is None or type(duration) not in {float, int} or not math.isfinite(duration) or not 0 < duration <= 86400:
                raise ValueError("ActivityWatch requires zoned timestamps and intervals in (0, 86400]")
            state = "focus" if typ == "currentwindow" else {"afk": "idle", "not-afk": "active"}.get(event["data"].get("status"))
            if state is None:
                raise ValueError("unknown ActivityWatch AFK state")
            label = "Application focus" if typ == "currentwindow" else "Input activity signal"
            at = at.astimezone(timezone.utc)
            events.append({"id": case + ":" + str(index), "at": at.isoformat().replace("+00:00", "Z"), "until": (at + timedelta(seconds=duration)).isoformat().replace("+00:00", "Z"), "kind": "observation", "actor": actor, "case": case, "label": label, "state": state, "source": "activitywatch"})
    return {"schema_version": SCHEMA, "events": sorted(events, key=lambda e: (instant(e["at"]), e["id"])), "provenance": {"provider": "ActivityWatch", "operator_declared_version": provider_version, "dropped_fields": ["title", "url", "app", "hostname", "file", "project"]}}


def output_dir(root, run_id):
    token(run_id)
    root = Path(root).expanduser().resolve()
    source = Path(__file__).resolve().parent
    if root == source or source in root.parents or root == source.parent:
        raise ValueError("data root must be separate from module source")
    module_root = root / "motion"
    if module_root.is_symlink():
        raise ValueError("motion output directory must not be a symlink")
    destination = module_root / run_id
    destination.mkdir(parents=True, exist_ok=False)
    return destination


def mailweft(executable, expected_hash, raw, envelope):
    executable = Path(executable)
    if not executable.is_absolute() or executable.is_symlink() or not re.fullmatch(r"[a-f0-9]{64}", expected_hash):
        raise ValueError("supply an absolute trusted executable and its SHA256")
    if digest(executable.read_bytes()) != expected_hash:
        raise ValueError("executable SHA256 mismatch")
    # ponytail: trusted provider; capture is unbounded, size rejection occurs after completion.
    result = subprocess.run([str(executable), "convert-evidence", str(Path(raw).resolve()), str(Path(envelope).resolve())], capture_output=True, timeout=30, check=False)
    if result.returncode or len(result.stdout) > LIMIT:
        raise ValueError("Mailweft failed or exceeded output bound; source diagnostics withheld")
    output = json.loads(result.stdout, object_pairs_hook=unique_pairs)
    if not isinstance(output, dict) or not isinstance(output.get("conversion"), dict) or not isinstance(output.get("receipt"), dict):
        raise ValueError("Mailweft did not return conversion and receipt objects")
    if not isinstance(output["conversion"].get("log"), dict):
        raise ValueError("Mailweft did not return conversion and receipt")
    return {"provider": "mailweft", "executable_sha256": expected_hash, "result": output, "qualification": "configured executable; adapter does not attest provider source or platform"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("command", choices=["analyse", "import-activitywatch", "mailweft"])
    parser.add_argument("input")
    parser.add_argument("--data-root", default=os.environ.get("AEGIS_DATA_ROOT", str(Path.home() / ".aegis-workbench")))
    parser.add_argument("--run-id", default=uuid.uuid4().hex)
    parser.add_argument("--actor", default="local-user")
    parser.add_argument("--provider-version")
    parser.add_argument("--executable")
    parser.add_argument("--sha256")
    parser.add_argument("--envelope")
    args = parser.parse_args(argv)
    try:
        if args.command == "mailweft":
            if not all((args.executable, args.sha256, args.envelope)):
                raise ValueError("Mailweft requires --executable --sha256 --envelope")
            files = {"mailweft.json": encoded(mailweft(args.executable, args.sha256, args.input, args.envelope))}
        else:
            document, source_hash = read_json(args.input)
            if args.command == "import-activitywatch":
                if not args.provider_version:
                    raise ValueError("ActivityWatch requires operator-declared --provider-version")
                document = activitywatch(document, args.actor, args.provider_version)
            events, corrections = prepare(document)
            report = analyse(events, document.get("snapshot_at"))
            ocel, xes = exports(events)
            report.update(source_sha256=source_hash, corrections=corrections, provenance=document.get("provenance", {}))
            effective = {"schema_version": SCHEMA, "events": events}
            if "snapshot_at" in document:
                effective["snapshot_at"] = document["snapshot_at"]
            files = {"report.json": encoded(report), "events.json": encoded(effective), "events.ocel.json": encoded(ocel), "events.xes": xes}
        destination = output_dir(args.data_root, args.run_id)
        for name, content in files.items():
            with (destination / name).open("xb") as stream:
                stream.write(content)
        print(json.dumps({"status": "complete", "directory": str(destination), "sha256": {n: digest(v) for n, v in files.items()}}))
        return 0
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "error", "error": type(error).__name__, "message": str(error) if isinstance(error, ValueError) else "input, output or optional provider unavailable"}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
