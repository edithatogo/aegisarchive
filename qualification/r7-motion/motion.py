"""Bounded local task observations, interval accounting and event-log exchange."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
import sys
import uuid
from urllib.parse import quote, urlencode
import xml.etree.ElementTree as ET

VERSION = "0.2.0"
SCHEMA = "aegis-motion/1"
LIMIT = 8 * 1024 * 1024
KINDS = {"task_start", "task_pause", "task_resume", "task_complete", "handoff", "observation", "step"}
STATES = {"active", "waiting", "idle", "unknown", "focus"}
FIELDS = {"id", "at", "kind", "actor", "case", "task", "label", "source", "until", "state", "to_actor", "objects"}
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
    if any(not isinstance(e, dict) for e in events):
        raise ValueError("events must be objects")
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
        if "objects" in e:
            links = e["objects"]
            if not isinstance(links, list) or len(links) > 32:
                raise ValueError("objects require a bounded list")
            seen = set()
            for link in links:
                if not isinstance(link, dict) or set(link) != {"type", "id", "qualifier"}:
                    raise ValueError("object link requires type, id, qualifier")
                typ = token(link["type"])
                if ":" in typ or typ in {"case", "task", "actor"}:
                    raise ValueError("object type is reserved or contains a separator")
                identity = (typ, token(link["id"]), token(link["qualifier"]))
                if identity in seen:
                    raise ValueError("duplicate object relationship")
                seen.add(identity)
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
    tasks, completed, handoffs, steps = {}, defaultdict(list), [], []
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
        if kind == "step":
            if (e["case"], e["actor"], t["state"]) != (t["case"], t["actor"], "active"):
                raise ValueError("procedure step requires an active task and matching context")
            steps.append(e)
            continue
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

    if steps:
        report["steps"] = steps
    if cutoff is not None:
        report.update(snapshot_at=snapshot_at, censored_cases=sorted(censored_cases))
        report["scope"] += " Right-censored tasks are observed only to the explicit horizon; their cases are excluded from variants. No case-completion inference."
    return report


def reference_check(events, report, reference):
    """Compare explicitly reviewed cases to one reviewed completion sequence."""
    if not isinstance(reference, dict) or set(reference) != {"schema_version", "cases", "activities"} or reference["schema_version"] != "aegis-motion-reference/1":
        raise ValueError("invalid reviewed reference")
    cases, expected = reference["cases"], reference["activities"]
    if not isinstance(cases, list) or not 1 <= len(cases) <= 1000 or any(not token(c) for c in cases) or len(set(cases)) != len(cases):
        raise ValueError("require distinct reviewed case IDs")
    if not isinstance(expected, list) or not 1 <= len(expected) <= 1000 or any(not isinstance(a, str) or not 1 <= len(a) <= 256 for a in expected):
        raise ValueError("require a reviewed activity sequence")
    completions = defaultdict(list)
    for e in events:
        if e["kind"] == "task_complete":
            completions[e["case"]].append(e)
    counts, follows, waits, rows = Counter(), Counter(), defaultdict(list), []
    variants = {}
    tasks_by_case = defaultdict(list)
    for task in report["tasks"]:
        tasks_by_case[task["case"]].append(task)
    for case in cases:
        observed = completions[case]
        times = [instant(e["at"]) for e in observed]
        row = {"case": case, "event_ids": [e["id"] for e in observed]}
        if not observed or case in report.get("censored_cases", []) or len(times) != len(set(times)):
            row.update(status="not_assessable", reason="missing, open-task or tied completion evidence")
        else:
            actual = [e["label"] for e in observed]
            row.update(status="matched" if actual == expected else "deviated", observed=actual)
            if actual != expected:
                row["first_difference"] = next((i for i, (a, b) in enumerate(zip(actual, expected)) if a != b), min(len(actual), len(expected)))
            follows.update(zip(actual, actual[1:]))
            variant = variants.setdefault(tuple(actual), {"activities":actual,"cases":0,"task_waiting_seconds":0,"task_unknown_seconds":0,"task_elapsed_seconds":0})
            variant["cases"] += 1
            for task in tasks_by_case[case]:
                waits[task["label"]].append(task)
                for measure in ("waiting_seconds", "unknown_seconds", "elapsed_seconds"):
                    variant["task_"+measure] += task[measure]
        counts[row["status"]] += 1
        rows.append(row)
    waiting = [{"activity": a, "tasks": len(ts), "waiting_seconds": sum(t["waiting_seconds"] for t in ts),
                "event_ids": sorted({i for t in ts for i in t["waiting_event_ids"]})} for a, ts in waits.items()]
    waiting.sort(key=lambda r: (-r["waiting_seconds"], r["activity"]))
    return {**{k: counts[k] for k in ("matched", "deviated", "not_assessable")}, "cases": rows,
            "expected": expected, "directly_follows": [{"from": a, "to": b, "count": n} for (a,b), n in sorted(follows.items())],
            "waiting_by_activity": waiting, "variant_observations": [variants[k] for k in sorted(variants)], "causal_proof": False,
            "competing_explanations": ["resource availability or queueing", "case complexity or observation coverage"],
            "scope": "Exact reviewed completion-sequence comparison, not Petri-net alignment; task-level waiting can overlap; no inferred case closure or cause."}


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
        if e.get("objects"):
            node(event, "string", key="aegis:objects", value=json.dumps(e["objects"], separators=(",", ":")))
            for link in e["objects"]:
                oid = link["type"] + ":" + link["id"]
                objects.setdefault(oid, {"id": oid, "type": link["type"], "attributes": [], "relationships": []})
                links.append({"objectId": oid, "qualifier": link["qualifier"]})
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


def private_root(root):
    root = Path(root).expanduser().absolute()
    if any(p.is_symlink() for p in (root, *root.parents)):
        raise ValueError("data root must not traverse symlinks")
    root = root.resolve()
    source = Path(__file__).resolve().parent
    app = source.parent.parent if source.parent.name == "modules" and (source.parent.parent / "suite.json").is_file() else source
    if root.is_relative_to(app) or root == app.parent:
        raise ValueError("data root must be separate from application source")
    return root


def output_dir(root, run_id):
    token(run_id)
    module_root = private_root(root) / "motion"
    if module_root.is_symlink():
        raise ValueError("motion output directory must not be a symlink")
    destination = module_root / run_id
    destination.mkdir(parents=True, exist_ok=False)
    return destination


def session_path(root, session):
    path = private_root(root) / "motion-sessions" / (token(session) + ".sqlite3")
    if any(p.is_symlink() for p in (path, path.parent)):
        raise ValueError("session path must not be linked")
    return path


def verified_snapshot(row):
    if row is None or not isinstance(row[1], str) or digest(row[1].encode()) != row[0]:
        raise ValueError("session revision missing or damaged; restore verified backup")
    return json.loads(row[1], object_pairs_hook=unique_pairs)


def record(root, session, expected, document):
    if expected != "none" and not re.fullmatch(r"[a-f0-9]{64}", expected or ""):
        raise ValueError("require expected previous revision or none")
    if not isinstance(document, dict) or "snapshot_at" not in document:
        raise ValueError("recording requires explicit snapshot_at")
    events, _ = prepare(document)
    analyse(events, document["snapshot_at"])
    # Validate raw evidence too, even when a correction hides an invalid original.
    prepare({**document, "corrections": []})
    raw = encoded(document)
    if len(raw) > LIMIT:
        raise ValueError("canonical recording exceeds size limit")
    revision = digest(raw)
    path = session_path(root, session)
    if not path.exists() and expected != "none":
        raise ValueError("session does not exist")
    path.parent.mkdir(parents=True, exist_ok=True)
    # ponytail: full snapshots, bounded to 100 revisions; use a normalized journal only if measured growth warrants it.
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS revisions (seq INTEGER PRIMARY KEY, revision TEXT UNIQUE NOT NULL, predecessor TEXT NOT NULL, document TEXT NOT NULL)")
        last = db.execute("SELECT revision,document,seq FROM revisions ORDER BY seq DESC LIMIT 1").fetchone()
        previous = verified_snapshot(last) if last else None
        replay = db.execute("SELECT revision,document FROM revisions WHERE revision=? AND predecessor=?", (revision,expected)).fetchone()
        if replay:
            verified_snapshot(replay)
            return {"status":"recorded", "session":session, "revision":revision, "replayed":True}
        if last and revision == last[0] == expected:
            return {"status":"recorded", "session":session, "revision":revision, "replayed":True}
        if expected != (last[0] if last else "none"):
            raise ValueError("stale session revision")
        if previous is not None:
            if document["events"][:len(previous["events"])] != previous["events"]:
                raise ValueError("original events are append-only; use reviewed corrections")
            if not {c["event_id"] for c in previous.get("corrections", [])} <= {c["event_id"] for c in document.get("corrections", [])}:
                raise ValueError("existing corrections cannot silently disappear; explicitly restore original evidence with a reviewed replacement")
            if instant(document["snapshot_at"]) < instant(previous["snapshot_at"]):
                raise ValueError("snapshot horizon cannot regress")
            if last[2] >= 100:
                raise ValueError("session revision ceiling reached; preserve this session and start a new one")
        db.execute("INSERT INTO revisions(revision,predecessor,document) VALUES (?,?,?)", (revision,expected,raw.decode()))
    return {"status":"recorded", "session":session, "revision":revision, "replayed":False}


def load_session(root, session, revision):
    if not re.fullmatch(r"[a-f0-9]{64}", revision or ""):
        raise ValueError("select an exact session revision")
    path = session_path(root, session)
    if not path.is_file():
        raise ValueError("session unavailable")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        row = db.execute("SELECT revision,document FROM revisions WHERE revision=?", (revision,)).fetchone()
    return verified_snapshot(row)


def session_health(root, session):
    path = session_path(root, session)
    if not path.is_file():
        raise ValueError("session unavailable")
    predecessor, count = "none", 0
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise ValueError("session database integrity failed; restore verified backup")
        for revision, document, parent in db.execute("SELECT revision,document,predecessor FROM revisions ORDER BY seq"):
            verified_snapshot((revision,document))
            if parent != predecessor:
                raise ValueError("session predecessor mismatch; restore verified backup")
            predecessor = revision
            count += 1
    if not 1 <= count <= 100:
        raise ValueError("invalid session revision count")
    return {"ok":True,"session":session,"head":predecessor,"revisions":count,"source_mutated":False}


def collect_activitywatch(selection, actor, provider_version, port=5600):
    """One explicitly selected read-only window; no watcher startup or raw-body retention."""
    if not isinstance(selection, dict) or set(selection) != {"buckets", "start", "end"}:
        raise ValueError("select buckets and explicit observation window")
    buckets = selection["buckets"]
    start, end = instant(selection["start"]), instant(selection["end"])
    if not isinstance(buckets, list) or not 1 <= len(buckets) <= 8 or any(not token(b) for b in buckets) or len(set(buckets)) != len(buckets):
        raise ValueError("select distinct bucket IDs")
    if not 0 < (end-start).total_seconds() <= 86400 or type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("observation window must be positive and at most one day")
    token(actor); token(provider_version)
    def get(path):
        # No proxy, redirect, remote host or implicit credential discovery.
        with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=5)) as connection:
            key = os.environ.get("AEGIS_ACTIVITYWATCH_TOKEN")
            connection.request("GET", path, headers={"Authorization":"Bearer "+key} if key else {})
            response = connection.getresponse()
            if response.status != 200:
                raise ValueError("selected ActivityWatch endpoint unavailable")
            raw = response.read(LIMIT+1)
            if len(raw) > LIMIT:
                raise ValueError("ActivityWatch response exceeds bound")
            return json.loads(raw, object_pairs_hook=unique_pairs)
    normalized = {"buckets": {}}
    for bucket in buckets:
        base = "/api/0/buckets/" + quote(bucket, safe="")
        meta = get(base)
        if not isinstance(meta,dict) or meta.get("type") not in {"afkstatus","currentwindow"} or meta.get("id", bucket) != bucket:
            raise ValueError("selected ActivityWatch bucket mismatch or unsupported type")
        rows = get(base+"/events?"+urlencode({"start":selection["start"], "end":selection["end"], "limit":10001}))
        if not isinstance(rows,list) or len(rows) > 10000:
            raise ValueError("ActivityWatch window exceeds event limit")
        # Require stable provider IDs; zero-duration heartbeats contribute no interval.
        seen, clipped = set(), []
        for row in rows:
            if not isinstance(row,dict) or type(row.get("id")) is not int or row["id"] in seen:
                raise ValueError("ActivityWatch requires distinct integer event IDs")
            seen.add(row["id"])
            if type(row.get("duration")) in {float,int} and row["duration"] == 0:
                continue
            item = activitywatch({"buckets":{bucket:{"type":meta["type"],"events":[row]}}},actor,provider_version)["events"][0]
            a,b=max(start,instant(item["at"])),min(end,instant(item["until"]))
            if a < b:
                item.update(id=item["case"]+":"+str(row["id"])+":"+digest((a.isoformat()+b.isoformat()).encode())[:16],
                            at=a.isoformat().replace("+00:00","Z"),until=b.isoformat().replace("+00:00","Z"))
                clipped.append(item)
        normalized["buckets"][bucket] = clipped
    events=sorted((e for rows in normalized["buckets"].values() for e in rows),key=lambda e:(instant(e["at"]),e["id"]))
    if not events or len(events)>10000:
        raise ValueError("no usable observations or combined window exceeds event limit")
    return {"schema_version":SCHEMA,"events":events,"snapshot_at":selection["end"],"provenance":{"provider":"ActivityWatch","operator_declared_version":provider_version,"window_start":selection["start"],"window_end":selection["end"],"bucket_count":len(buckets),"coverage":"returned positive intervals only; not proof of complete capture"}}


def trusted_executable(executable, expected_hash):
    path = Path(executable)
    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
            or not isinstance(expected_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", expected_hash)):
        raise ValueError("supply an absolute trusted executable and its SHA256")
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected_hash:
            raise ValueError("executable SHA256 mismatch")
    return path


def provider_bytes(path, limit):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError('provider_input_not_regular')
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError('provider_input_size_invalid')
    return raw


def provider_json(raw):
    def invalid(_):
        raise ValueError('non-finite provider JSON number')
    value = json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=invalid)
    if not isinstance(value, dict):
        raise ValueError('provider_JSON_object_required')
    return value


def provider_run(arguments):
    # ponytail: explicitly trusted local executable; post-completion stdout bound,
    # no OS sandbox, child-tree/resource confinement or race-resistant binary pin.
    result = subprocess.run(arguments, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            timeout=30, check=False)
    if result.returncode or len(result.stdout) > LIMIT:
        raise ValueError('provider_failed_or_exceeded_output_bound')
    return result.stdout


def ocel_counts(log):
    """Receiving identity/count checks, not full OCEL semantic validation."""
    if not isinstance(log, dict):
        raise ValueError('invalid_ocel_container')
    counts = {}
    for kind, schema_key in [('event', 'eventTypes'), ('object', 'objectTypes')]:
        rows, types = log.get(kind+'s'), log.get(schema_key)
        if not isinstance(rows, list) or not isinstance(types, list):
            raise ValueError('invalid_ocel_container')
        declared = [row.get('name') for row in types if isinstance(row, dict)]
        if len(declared) != len(types) or any(not isinstance(t, str) or not t for t in declared) or len(set(declared)) != len(declared):
            raise ValueError('invalid_ocel_types')
        seen = set()
        counter = Counter()
        for row in rows:
            if (not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id']
                    or row['id'] in seen or row.get('type') not in declared):
                raise ValueError('invalid_ocel_identity_or_type')
            seen.add(row['id']); counter[row['type']] += 1
        # Mailweft declares optional unused object types. Preserve them as zeros.
        counts[kind+'_type_counts'] = {t:counter[t] for t in declared}
    return counts


def mailweft(executable, expected_hash, raw, envelope):
    executable = trusted_executable(executable, expected_hash)
    source = provider_bytes(raw, 16 * 1024 * 1024)
    metadata = provider_bytes(envelope, 64 * 1024)
    selected = provider_json(metadata)
    if (selected.get('schema_version') != '1.0.0' or selected.get('fidelity') != 'raw_rfc5322'
            or selected.get('source_sha256') != digest(source) or type(selected.get('byte_length')) is not int
            or selected['byte_length'] != len(source)):
        raise ValueError('mailweft_source_envelope_mismatch')
    # Use a private snapshot of exactly the checked bytes, rather than letting a
    # changing source path silently alter the selected evidence during conversion.
    with tempfile.TemporaryDirectory(prefix='aegis-mailweft-') as directory:
        eml, manifest = Path(directory)/'source.eml', Path(directory)/'envelope.json'
        eml.write_bytes(source); manifest.write_bytes(metadata)
        output = provider_json(provider_run([str(executable), 'convert-evidence', str(eml), str(manifest)]))
    conversion, receipt = output.get('conversion'), output.get('receipt')
    if not isinstance(conversion, dict) or not isinstance(receipt, dict):
        raise ValueError('mailweft_conversion_receipt_required')
    log = conversion.get('log')
    ocel_counts(log)
    fields = ('schema_version','source_sha256','byte_length','fidelity','coverage_claim')
    def timestamp(value):
        if not isinstance(value, str): raise ValueError('invalid_mailweft_timestamp')
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if dt.tzinfo is None: raise ValueError('invalid_mailweft_timestamp')
        return dt
    if (any(receipt.get(k) != selected.get(k) for k in fields)
            or type(receipt.get('byte_length')) is not int
            or timestamp(receipt.get('observed_at')) != timestamp(selected.get('observed_at'))
            or receipt.get('assurance') != 'bytes_matched_metadata_caller_asserted'
            or receipt.get('parser_version') != 'mail-parser/1.0.1'
            or not isinstance(receipt.get('converter_version'), str) or not receipt['converter_version']
            or receipt.get('coverage_claim') not in ('unknown','partial','complete_supplied_selection')
            or conversion.get('schema_version') != '1.3.0'
            or conversion.get('source_sha256') != digest(source)):
        raise ValueError('mailweft_receipt_selection_mismatch')
    for key in ('metadata_sha256','producer_sha256','rights_ref_sha256','scope_ref_sha256'):
        if not isinstance(receipt.get(key), str) or not re.fullmatch('[a-f0-9]{64}', receipt[key]):
            raise ValueError('mailweft_receipt_digest_invalid')
    # Exact identity contract from Mailweft's pinned source.rs/lib.rs; do not
    # attempt to reproduce Rust's typed metadata/producer serialization here.
    for key in ('source_id','rights_ref','scope_ref'):
        if not isinstance(selected.get(key), str) or not selected[key].strip():
            raise ValueError('mailweft_selection_reference_required')
    def identity(namespace, value):
        return digest(('mailweft/v1/'+namespace+'\0'+value).encode())
    expected_ids = {
        'source_copy_id':'copy_'+identity('source-copy',selected['source_id']+'\0'+digest(source)),
        'message_candidate_id':'msg_'+identity('message-bytes',digest(source)),
        'rights_ref_sha256':identity('source-rights-ref',selected['rights_ref']),
        'scope_ref_sha256':identity('source-scope-ref',selected['scope_ref']),
    }
    if any(receipt.get(k) != value for k,value in expected_ids.items()):
        raise ValueError('mailweft_receipt_selection_identity_mismatch')
    for key, prefix in [('source_copy_id','copy_'),('message_candidate_id','msg_'),('observation_event_id','event_')]:
        identifier = receipt.get(key)
        if not isinstance(identifier, str) or not re.fullmatch(prefix+'[a-f0-9]{64}', identifier):
            raise ValueError('mailweft_receipt_identity_invalid')
        if key != 'observation_event_id' and (conversion.get(key) != identifier or not any(o['id']==identifier for o in log['objects'])):
            raise ValueError('mailweft_receipt_object_mismatch')
    observed = next((e for e in log['events'] if e['id']==receipt['observation_event_id']), None)
    if (observed is None or timestamp(observed.get('time')) != timestamp(receipt['observed_at'])
            or not isinstance(observed.get('relationships'), list)
            or not {receipt['source_copy_id'],receipt['message_candidate_id']}.issubset(
                {r.get('objectId') for r in observed['relationships'] if isinstance(r, dict)})):
        raise ValueError('mailweft_receipt_event_mismatch')
    return {'provider':'mailweft','executable_sha256':expected_hash,'input_sha256':digest(source),
            'envelope_sha256':digest(metadata),'result':output,
            'qualification':'byte_and_receipt_link_consistency_only; no source_or_platform_attestation'}


def rust4pm_stats(executable, expected_hash, source):
    executable = trusted_executable(executable, expected_hash)
    raw = provider_bytes(source, LIMIT)
    expected = ocel_counts(provider_json(raw))
    # r4pm CLI prints help/status to stdout; request its native JSON output file.
    # Pinned source: bindings/mod.rs::ocel_type_stats and r4pm/src/main.rs.
    with tempfile.TemporaryDirectory(prefix='aegis-rust4pm-') as directory:
        input_path, output_path = Path(directory)/'input.json', Path(directory)/'stats.json'
        input_path.write_bytes(raw)
        provider_run([str(executable), 'ocel_type_stats', '--ocel', str(input_path), str(output_path)])
        output = provider_json(provider_bytes(output_path, LIMIT))
    if (set(output) != set(expected) or any(not isinstance(value, dict) or any(type(n) is not int for n in value.values()) for value in output.values())
            or any(set(output[k])-set(expected[k]) or any(output[k].get(t, 0) != n for t,n in expected[k].items()) for k in expected)):
        raise ValueError('rust4pm_type_count_mismatch')
    return {'provider':'rust4pm','executable_sha256':expected_hash,'input_sha256':digest(raw),
            'result':output,'qualification':'type_count_conservation_only; no mining_or_native_attestation'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("command", choices=["analyse", "record", "analyse-session", "health-session", "import-activitywatch", "collect-activitywatch", "mailweft", "rust4pm-stats"])
    parser.add_argument("input")
    parser.add_argument("--data-root", default=os.environ.get("AEGIS_DATA_ROOT", str(Path.home() / ".aegis-workbench")))
    parser.add_argument("--run-id", default=uuid.uuid4().hex)
    parser.add_argument("--actor", default="local-user")
    parser.add_argument("--provider-version")
    parser.add_argument("--executable")
    parser.add_argument("--sha256")
    parser.add_argument("--envelope")
    parser.add_argument("--session")
    parser.add_argument("--expect-revision")
    parser.add_argument("--reference")
    parser.add_argument("--port", type=int, default=5600)
    args = parser.parse_args(argv)
    try:
        if args.command == "health-session":
            print(json.dumps(session_health(args.data_root,args.input)))
            return 0
        if args.command == "record":
            if not args.session:
                raise ValueError("record requires --session")
            document, _ = read_json(args.input)
            print(json.dumps(record(args.data_root,args.session,args.expect_revision,document)))
            return 0
        if args.command == "mailweft":
            if not all((args.executable, args.sha256, args.envelope)):
                raise ValueError("Mailweft requires --executable --sha256 --envelope")
            files = {"mailweft.json": encoded(mailweft(args.executable, args.sha256, args.input, args.envelope))}
        elif args.command == "rust4pm-stats":
            if not all((args.executable, args.sha256)):
                raise ValueError("Rust4PM requires --executable --sha256")
            files = {"rust4pm-stats.json": encoded(rust4pm_stats(args.executable, args.sha256, args.input))}
        else:
            if args.command == "analyse-session":
                document = load_session(args.data_root,args.input,args.expect_revision)
                source_hash = args.expect_revision
            else:
                document, source_hash = read_json(args.input)
            if args.command in {"import-activitywatch", "collect-activitywatch"}:
                if not args.provider_version:
                    raise ValueError("ActivityWatch requires operator-declared --provider-version")
                document = (collect_activitywatch(document,args.actor,args.provider_version,args.port) if args.command == "collect-activitywatch" else activitywatch(document,args.actor,args.provider_version))
                if args.command == "collect-activitywatch":
                    source_hash = digest(encoded(document))
            events, corrections = prepare(document)
            report = analyse(events, document.get("snapshot_at"))
            if args.reference:
                reference, reference_hash = read_json(args.reference)
                report["reference_check"] = {**reference_check(events,report,reference),"reference_sha256":reference_hash}
            if args.command == "analyse-session":
                report["recording"] = {"session":args.input,"revision":args.expect_revision}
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
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError, sqlite3.Error, http.client.HTTPException) as error:
        print(json.dumps({"status": "error", "error": type(error).__name__, "message": str(error) if isinstance(error, ValueError) else "input, output or optional provider unavailable"}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
