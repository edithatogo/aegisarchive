#!/usr/bin/env python3
"""Bounded local collections, transactional tranches and cited retrieval.

Source files are read only. AegisArchive owns extraction and hybrid retrieval.
No live provider acquisition, model download or task execution occurs through the CLI.
"""
import argparse
import base64
from collections import defaultdict
from contextlib import contextmanager, nullcontext
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
import hashlib
import importlib.util
import json
import mimetypes
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from urllib.parse import parse_qsl, urlsplit, urlencode, quote, unquote

MAX_BYTES = 8 * 1024 * 1024
MAX_RECORDS = 2000  # per transaction and optional in-memory vector mode
MAX_COLLECTION_RECORDS = 10000
DEFAULT_ROOT = Path.home() / '.aegis-workbench'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else canonical(value).encode()).hexdigest()


def timestamp(value):
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('timezone_required')
    return parsed.astimezone(timezone.utc).isoformat()


@contextmanager
def open_source(path, limit=None):
    """Open a regular source and refuse changes during the read."""
    path = Path(path).absolute()
    if any(parent.is_symlink() or parent.is_junction() for parent in (path, *path.parents)):
        raise ValueError('symlink_source_refused')
    before = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode) or (limit is not None and before.st_size > limit):
        raise ValueError('source_type_or_size_limit')
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        if (not stat.S_ISREG(opened.st_mode) or
                (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns)):
            raise ValueError('source_changed')
        yield stream, opened.st_size
        after = os.fstat(stream.fileno())
        if (opened.st_size, opened.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError('source_changed_or_size_limit')


def read_bytes(path, limit=MAX_BYTES):
    with open_source(path, limit) as (stream, _):
        content = stream.read(limit + 1)
        if len(content) > limit:
            raise ValueError('source_changed_or_size_limit')
    return content


def archive_module(root, name):
    path = Path(root).resolve() / 'portable' / (name + '.py')
    spec = importlib.util.spec_from_file_location('aegis_archive_' + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def extract_body(extractor, content, mime):
    result = extractor.extract(content, mime)
    if result['status'] == 'failed':
        raise ValueError('body_extraction_failed')
    return result['text']


def check_optional_interpreter(optional_python):
    if optional_python is not None and (not Path(optional_python).is_absolute() or not Path(optional_python).is_file()):
        raise ValueError('explicit_document_interpreter_required')


def extract_file(archive_root, extractor, content, mime, optional_python):
    if optional_python and mime in ('application/pdf',
                                    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                                    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'):
        runner = Path(archive_root) / 'optional/document_processing/runner.py'
        spec = importlib.util.spec_from_file_location('archive_document_runner', runner)
        provider = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(provider)
        return provider.extract(content, mime, optional_python=optional_python)
    return extractor.extract(content, mime=mime)


def file_derivative(result):
    text = result['text'][:262144]
    return text, {'extraction': result['status'], 'extraction_reason': result.get('reason'),
                  'extractor': result.get('extractor'), 'derivative_sha256': digest(text.encode()),
                  'coverage': result.get('coverage'), 'text_truncated': len(result['text']) > len(text)}


def search_hit(record, key, revision, score, basis):
    hit = {'id': key, 'revision': revision, 'uri': record['uri'], 'title': record['title'],
           'excerpt': record['text'][:1200], 'score': score, 'basis': basis}
    capture = record.get('metadata', {}).get('browser_capture')
    if isinstance(capture, dict):
        hit['browser_capture'] = capture
    return hit


class Collection:
    def __init__(self, data_root, name, archive_root, *, read_only=False):
        if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', name):
            raise ValueError('invalid_collection_name')
        self.archive_root = Path(archive_root).resolve()
        self.root = Path(data_root).expanduser().resolve()
        for source in (Path(__file__).resolve().parent, self.archive_root):
            if self.root == source or source in self.root.parents:
                raise ValueError('data_root_must_be_outside_source')
        self.directory = self.root / 'knowledge' / name
        if any(path.is_symlink() for path in (self.directory, self.directory.parent, self.directory / 'state.sqlite3')):
            raise ValueError('symlink_collection_state_refused')
        if read_only:
            self.db = sqlite3.connect((self.directory / 'state.sqlite3').as_uri() + '?mode=ro', uri=True, timeout=10)
            return
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(self.directory / 'state.sqlite3', timeout=10)
        self.db.executescript('''
            PRAGMA foreign_keys=ON;
            CREATE TABLE IF NOT EXISTS records (
                id TEXT PRIMARY KEY, source TEXT NOT NULL, source_id TEXT NOT NULL,
                revision TEXT NOT NULL, payload TEXT NOT NULL, active INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS versions (
                id TEXT NOT NULL, revision TEXT NOT NULL, payload TEXT NOT NULL,
                observed_at TEXT NOT NULL, PRIMARY KEY(id,revision));
            CREATE TABLE IF NOT EXISTS checkpoints (source TEXT PRIMARY KEY, cursor TEXT);
            CREATE TABLE IF NOT EXISTS batches (
                id TEXT PRIMARY KEY, digest TEXT NOT NULL, receipt TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS vectors (
                id TEXT PRIMARY KEY REFERENCES records(id), revision TEXT NOT NULL,
                model TEXT NOT NULL, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS missing_files (
                source TEXT NOT NULL, id TEXT NOT NULL REFERENCES records(id), observed_at TEXT NOT NULL,
                PRIMARY KEY(source,id));
        ''')
        self.ensure_index()

    def ensure_index(self):
        # SQLite provides tokenization, BM25 and durable indexing. Migration is derived-only.
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            existing = self.db.execute("SELECT 1 FROM sqlite_master WHERE name='lexical_index'").fetchone()
            self.db.execute('CREATE VIRTUAL TABLE IF NOT EXISTS lexical_index USING fts5(id UNINDEXED, revision UNINDEXED, text)')
            for event, old, new in [('INSERT', False, True), ('UPDATE', True, True), ('DELETE', True, False)]:
                statements = ('DELETE FROM lexical_index WHERE id=OLD.id; ' if old else '')
                if new:
                    statements += ("INSERT INTO lexical_index SELECT NEW.id,NEW.revision,"
                                   "json_extract(NEW.payload,'$.title')||char(10)||json_extract(NEW.payload,'$.text') WHERE NEW.active=1; ")
                self.db.execute('CREATE TRIGGER IF NOT EXISTS lexical_' + event.lower() + ' AFTER ' + event +
                                ' ON records BEGIN ' + statements + 'END')
            if not existing:
                self._populate_index()

    def _populate_index(self):
        self.db.execute('DELETE FROM lexical_index')
        self.db.execute("INSERT INTO lexical_index SELECT id,revision,json_extract(payload,'$.title')||char(10)||json_extract(payload,'$.text') FROM records WHERE active=1")

    def index_health(self):
        active = self.db.execute('SELECT count(*) FROM records WHERE active=1').fetchone()[0]
        indexed = self.db.execute('SELECT count(*) FROM lexical_index').fetchone()[0]
        matched = self.db.execute("SELECT count(DISTINCT r.id) FROM lexical_index i JOIN records r ON r.id=i.id AND r.revision=i.revision WHERE r.active=1 AND i.text=json_extract(r.payload,'$.title')||char(10)||json_extract(r.payload,'$.text')").fetchone()[0]
        return {'active': active, 'indexed': indexed, 'matched': matched, 'consistent': active == indexed == matched}

    def rebuild_index(self):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if not self.authoritative_health()['ok']:
                raise ValueError('authoritative_database_requires_recovery')
            self._populate_index()
        return {'lexical_index': self.index_health(), 'authoritative_records_changed': 0}

    def close(self):
        self.db.close()

    def cursor(self, source):
        row = self.db.execute('SELECT cursor FROM checkpoints WHERE source=?', (source,)).fetchone()
        return row[0] if row else None

    @staticmethod
    def validate_record(record):
        if not isinstance(record, dict) or record.get('kind') not in ('file', 'email', 'calendar', 'note'):
            raise ValueError('invalid_record_kind')
        if any(not isinstance(record.get(key), str) or len(record[key]) > maximum
               for key, maximum in (('id', 4096), ('uri', 8192), ('title', 4096), ('text', 262144))):
            raise ValueError('invalid_record_fields')
        if not record['id'] or not record['uri']:
            raise ValueError('record_identity_required')
        if not isinstance(record.get('metadata', {}), dict):
            raise ValueError('invalid_record_metadata')
        metadata = record.get('metadata', {})
        for key in ('sender', 'suffix', 'start', 'end', 'content_sha256'):
            if key in metadata and not isinstance(metadata[key], str):
                raise ValueError('invalid_typed_metadata')
        for key in ('cancelled', 'all_day'):
            if key in metadata and type(metadata[key]) is not bool:
                raise ValueError('invalid_typed_metadata')
        edges = record.get('edges', [])
        if not isinstance(edges, list) or len(edges) > 100:
            raise ValueError('edge_limit')
        for edge in edges:
            if not isinstance(edge, dict) or any(not isinstance(edge.get(key), str) or
                not edge[key] or len(edge[key]) > 4096 for key in ('source', 'relation', 'target')):
                raise ValueError('invalid_sourced_edge')
        if len(canonical(record)) > 524288:
            raise ValueError('record_limit')

    def ingest(self, batch):
        encoded = canonical(batch)
        if len(encoded.encode()) > 32 * 1024 * 1024 or batch.get('schema_version') != 1:
            raise ValueError('batch_version_or_size')
        source, batch_id = batch.get('source'), batch.get('batch_id')
        if any(not isinstance(v, str) or not v or len(v) > 4096 for v in (source, batch_id)):
            raise ValueError('batch_identity_required')
        observed = timestamp(batch['observed_at'])
        records, removed = batch.get('records', []), batch.get('tombstones', [])
        if not isinstance(records, list) or not isinstance(removed, list) or len(records) + len(removed) > MAX_RECORDS:
            raise ValueError('tranche_limit')
        for record in records:
            self.validate_record(record)
        if any(not isinstance(item, str) or not item or len(item) > 4096 for item in removed):
            raise ValueError('invalid_tombstone')
        expected = batch.get('expected_tombstone_revisions')
        if expected is not None and (not isinstance(expected, dict) or set(expected) != set(removed)
                or any(not isinstance(v, str) or not re.fullmatch('[0-9a-f]{64}', v) for v in expected.values())):
            raise ValueError('invalid_expected_tombstone_revisions')
        identifiers = [item['id'] for item in records] + removed
        if len(identifiers) != len(set(identifiers)):
            raise ValueError('duplicate_or_conflicting_record')
        missing = batch.get('missing_file_candidates')
        if missing is not None and (not source.startswith('files:') or not isinstance(missing, list)
                or len(missing) > MAX_COLLECTION_RECORDS or any(not isinstance(key, str) or not re.fullmatch('[0-9a-f]{64}', key) for key in missing)
                or len(set(missing)) != len(missing)):
            raise ValueError('invalid_missing_file_candidates')
        before, after = batch.get('cursor_before'), batch.get('cursor_after')
        if any(v is not None and (not isinstance(v, str) or len(v) > 32768) for v in (before, after)):
            raise ValueError('invalid_cursor')
        receipt = {'schema_version': 1, 'batch_id': batch_id, 'batch_sha256': digest(batch),
                   'records': len(records), 'tombstones': len(removed), 'checkpoint_advanced': before != after,
                   'observed_at': observed, 'external_effects': False}
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            previous = self.db.execute('SELECT digest,receipt FROM batches WHERE id=?', (batch_id,)).fetchone()
            if previous:
                if previous[0] != digest(batch):
                    raise ValueError('batch_id_reused_with_different_content')
                return {**json.loads(previous[1]), 'replayed': True}
            if self.cursor(source) != before:
                raise ValueError('checkpoint_conflict')
            for source_id, revision in (expected or {}).items():
                row = self.db.execute('SELECT revision,active FROM records WHERE id=?', (digest([source, source_id]),)).fetchone()
                if row != (revision, 1):
                    raise ValueError('withdrawal_revision_conflict')
            for record in records:
                identifier = digest([source, record['id']])
                revision, payload = digest(record), canonical(record)
                self.db.execute('INSERT INTO records VALUES(?,?,?,?,?,1) ON CONFLICT(id) DO UPDATE '
                                'SET revision=excluded.revision,payload=excluded.payload,active=1',
                                (identifier, source, record['id'], revision, payload))
                self.db.execute('INSERT OR IGNORE INTO versions VALUES(?,?,?,?)',
                                (identifier, revision, payload, observed))
                self.db.execute('DELETE FROM vectors WHERE id=? AND revision!=?', (identifier, revision))
            for source_id in removed:
                identifier = digest([source, source_id])
                self.db.execute('UPDATE records SET active=0 WHERE id=?', (identifier,))
                self.db.execute('DELETE FROM vectors WHERE id=?', (identifier,))
                self.db.execute('DELETE FROM missing_files WHERE id=?', (identifier,))
            count = self.db.execute('SELECT count(*) FROM records WHERE active=1').fetchone()[0]
            if count > MAX_COLLECTION_RECORDS:
                raise ValueError('collection_limit_split_into_explicit_collections')
            if missing is not None:
                self.db.execute('DELETE FROM missing_files WHERE source=?', (source,))
                for key in missing:
                    if self.db.execute("SELECT 1 FROM records WHERE id=? AND source=? AND active=1 AND json_extract(payload,'$.kind')='file'", (key, source)).fetchone() is None:
                        raise ValueError('missing_candidate_not_active_source_file')
                    self.db.execute('INSERT INTO missing_files VALUES(?,?,?)', (source, key, observed))
            self.db.execute('INSERT INTO checkpoints VALUES(?,?) ON CONFLICT(source) DO UPDATE SET cursor=excluded.cursor',
                            (source, after))
            self.db.execute('INSERT INTO batches VALUES(?,?,?)', (batch_id, digest(batch), canonical(receipt)))
        return receipt

    def withdraw(self, record_id, expected_revision, observed_at):
        """Withdraw a reviewed local revision from retrieval, not its historical bytes."""
        if any(not isinstance(v, str) or not re.fullmatch('[0-9a-f]{64}', v)
               for v in (record_id, expected_revision)):
            raise ValueError('invalid_withdrawal_identity')
        row = self.db.execute('SELECT source,source_id FROM records WHERE id=?', (record_id,)).fetchone()
        if row is None:
            raise ValueError('withdrawal_record_unavailable')
        source, source_id = row
        batch = new_batch(self, source, [], observed_at, after=self.cursor(source), removed=[source_id])
        # Do not advance acquisition checkpoints. The ingest transaction checks both
        # the selected record revision and the existing checkpoint before mutation.
        batch['cursor_after'] = batch['cursor_before']
        batch['expected_tombstone_revisions'] = {source_id: expected_revision}
        batch['batch_id'] = digest(batch)
        return {**self.ingest(batch), 'withdrawn_record_id': record_id,
                'expected_revision': expected_revision, 'historical_bytes_retained': True}

    def active(self, *, metadata_only=False):
        payload = "json_remove(payload,'$.text')" if metadata_only else 'payload'
        return {row[0]: {**json.loads(row[2]), 'record_id': row[0], 'revision': row[1]}
                for row in self.db.execute('SELECT id,revision,' + payload + ' FROM records WHERE active=1 ORDER BY id')}

    def search(self, query, limit=10, model_directory=None, graph=True, *, encoder=None, model=None):
        if not isinstance(query, str) or not query.strip() or len(query) > 4096 or not 1 <= limit <= 50:
            raise ValueError('invalid_query')
        if not model_directory and encoder is None:
            return self.lexical_search(query, limit, graph)
        if encoder is not None and (model_directory or not isinstance(model, str) or not re.fullmatch(r"[0-9a-f]{64}", model)):
            raise ValueError("reviewed_model_fingerprint_required")
        if self.db.execute('SELECT count(*) FROM records WHERE active=1').fetchone()[0] > MAX_RECORDS:
            raise ValueError('vector_collection_limit_use_lexical_or_split_scope')
        engine = archive_module(self.archive_root, 'intelligence')
        # Read the authoritative rows and matching vectors in one snapshot.
        with self.db:
            self.db.execute('BEGIN')
            records = self.active()
            fingerprint = model if encoder is not None else self.model_fingerprint(model_directory)
            vectors = {key: json.loads(value) for key, value in self.db.execute(
                'SELECT v.id,v.value FROM vectors v JOIN records r ON r.id=v.id '
                'WHERE r.active=1 AND v.revision=r.revision AND v.model=?', (fingerprint,))}
        if len(vectors) != len(records):
            raise ValueError('embedding_index_incomplete_run_embed')
        if encoder is None:
            encoder = engine.BGEEmbedder(model_directory)
        query_vector = encoder.encode(query, query=True)
        memory = engine.Memory(':memory:')  # Rebuilt from current scope; no stale derived state.
        try:
            for identifier, record in records.items():
                memory.put(identifier, record['title'] + '\n' + record['text'], vectors.get(identifier))
                for edge in record.get('edges', []):
                    memory.relate(edge['source'], edge['relation'], edge['target'], identifier)
            ranked = memory.search(query, embedding=query_vector, limit=limit)
            seed_ids = {hit['id'] for hit in ranked}
            edges = []
            if graph:
                entities = {edge[key] for identifier in seed_ids for edge in records[identifier].get('edges', [])
                            for key in ('source', 'target')}
                seen = set()
                for entity in sorted(entities):
                    for edge in memory.neighbors(entity):
                        encoded = canonical(edge)
                        if encoded not in seen and len(edges) < 100:
                            edges.append(edge)
                            seen.add(encoded)
            related = sorted({edge['document'] for edge in edges} - seed_ids)[:limit]
            selected = [(hit['id'], hit['score'], 'ranked') for hit in ranked] + [(key, None, 'graph_neighbor') for key in related]
            if {r[0]:r[1] for r in self.db.execute('SELECT id,revision FROM records WHERE active=1')} != {key:value['revision'] for key,value in records.items()}:
                raise ValueError('records_changed_during_search')
            return {'mode': 'lexical_vector_graph', 'model_sha256': fingerprint,
                    'generation': 'not_requested', 'active_records': len(records),
                    'hits': [search_hit(records[key], key, records[key]['revision'], score, basis)
                             for key, score, basis in selected],
                    'edges': [{**edge, 'evidence': {'id': edge['document'],
                              'revision': records[edge['document']]['revision'],
                              'uri': records[edge['document']]['uri']}} for edge in edges],
                    'graph_basis': 'explicit_source_metadata_not_inferred_truth'}
        finally:
            memory.close()

    def lexical_search(self, query, limit, graph):
        terms = list(dict.fromkeys(re.findall(r'[^\W_]+', query)))[:64]
        owns_transaction = not self.db.in_transaction
        with self.db if owns_transaction else nullcontext():
            if owns_transaction: self.db.execute('BEGIN')
            if not self.index_health()['consistent']:
                raise ValueError('lexical_index_incomplete_run_rebuild_index')
            ranked = [] if not terms else self.db.execute(
                "SELECT r.id,-bm25(lexical_index) FROM lexical_index i JOIN records r ON r.id=i.id AND r.revision=i.revision WHERE lexical_index MATCH ? AND r.active=1 AND i.text=json_extract(r.payload,'$.title')||char(10)||json_extract(r.payload,'$.text') ORDER BY bm25(lexical_index),r.id LIMIT ?",
                (' OR '.join('"'+term+'"' for term in terms), limit)).fetchall()
            seeds = {row[0] for row in ranked}
            selected = [(key, score, 'ranked') for key, score in ranked]
            edges, related = [], set()
            if graph and seeds:
                placeholders = ','.join('?' for _ in seeds)
                seed_edges = self.db.execute("SELECT json_extract(payload,'$.edges') FROM records WHERE id IN (" + placeholders + ')', tuple(sorted(seeds)))
                entities = {edge[key] for row in seed_edges for edge in json.loads(row[0] or '[]') for key in ('source','target')}
                if entities:
                    # ponytail: bounded one-hop expansion over authoritative metadata; no second graph database.
                    rows = self.db.execute("SELECT id,revision,json_extract(payload,'$.uri'),json_extract(payload,'$.edges') FROM records WHERE active=1 ORDER BY id")
                    for key, revision, uri, raw in rows:
                        for edge in json.loads(raw or '[]'):
                            if entities.intersection((edge['source'], edge['target'])) and len(edges) < 100:
                                item = {**edge, 'document': key, 'evidence': {'id':key,'revision':revision,'uri':uri}}
                                if item not in edges:
                                    edges.append(item)
                                    if key not in seeds: related.add(key)
                        if len(edges) == 100: break
                    selected.extend((key,None,'graph_neighbor') for key in sorted(related)[:limit])
            hits = []
            for key, score, basis in selected:
                revision, raw = self.db.execute('SELECT revision,payload FROM records WHERE id=? AND active=1', (key,)).fetchone()
                record = json.loads(raw)
                hits.append(search_hit(record, key, revision, score, basis))
            count = self.db.execute('SELECT count(*) FROM records WHERE active=1').fetchone()[0]
        return {'mode':'lexical_fts5_graph' if graph else 'lexical_fts5','generation':'not_requested','active_records':count,
                'hits':hits,'edges':edges,'graph_basis':'explicit_source_metadata_not_inferred_truth'}

    def evaluate(self, benchmark, limit=10):
        """Compare actual retrieval outputs against independent, exact-revision labels."""
        if (not isinstance(benchmark, dict) or benchmark.get('schema_version') != 1
                or not isinstance(benchmark.get('cases'), list) or not 1 <= len(benchmark['cases']) <= 100
                or type(limit) is not int or not 1 <= limit <= 50):
            raise ValueError('invalid_evaluation_contract')
        results, seen = [], set()
        with self.db:
            self.db.execute('BEGIN')
            if not self.authoritative_health()['ok']:
                raise ValueError('authoritative_database_requires_recovery')
            active = dict(self.db.execute('SELECT id,revision FROM records WHERE active=1 ORDER BY id'))
            for case in benchmark['cases']:
                if (not isinstance(case, dict) or not isinstance(case.get('id'), str) or not case['id']
                        or len(case['id']) > 128 or case['id'] in seen
                        or not isinstance(case.get('query'), str) or not case['query'].strip() or len(case['query']) > 4096
                        or not isinstance(case.get('expected'), list) or len(case['expected']) > 100):
                    raise ValueError('invalid_evaluation_case')
                seen.add(case['id'])
                expected = set()
                for reference in case['expected']:
                    if (not isinstance(reference, dict) or set(reference) != {'id','revision'}
                            or any(not isinstance(v, str) or not re.fullmatch('[0-9a-f]{64}',v) for v in reference.values())
                            or active.get(reference['id']) != reference['revision']):
                        raise ValueError('evaluation_reference_stale_or_out_of_scope')
                    if reference['id'] in expected: raise ValueError('duplicate_evaluation_reference')
                    expected.add(reference['id'])
                result = {'id':case['id'],'expected':len(expected)}
                for name, graph in (('lexical', False), ('graph', True)):
                    start = perf_counter_ns()
                    hits = self.lexical_search(case['query'],limit,graph)['hits']
                    elapsed = (perf_counter_ns()-start)/1_000_000
                    def measures(selected):
                        retrieved = {hit['id'] for hit in selected}
                        matched = len(expected & retrieved)
                        first = next((i for i,hit in enumerate(selected,1) if hit['id'] in expected),None)
                        return {'returned':len(retrieved),'relevant':matched,
                                'precision':matched/len(retrieved) if retrieved else None,
                                'recall':matched/len(expected) if expected else None,
                                'false_positives':len(retrieved-expected),
                                'reciprocal_rank':(1/first if first else 0) if expected else None}
                    result[name] = {**measures(hits),'at_k':measures(hits[:limit]),'elapsed_ms':elapsed}
                results.append(result)
        summary = {}
        for name in ('lexical','graph'):
            def aggregate(rows):
                matched = sum(item['relevant'] for item in rows)
                returned = sum(item['returned'] for item in rows)
                relevant = sum(row['expected'] for row in results)
                ranks = [item['reciprocal_rank'] for item in rows if item['reciprocal_rank'] is not None]
                return {'returned':returned,'relevant':matched,
                        'micro_precision':matched/returned if returned else None,
                        'micro_recall':matched/relevant if relevant else None,
                        'mean_reciprocal_rank':sum(ranks)/len(ranks) if ranks else None,
                        'no_answer_cases':sum(not row['expected'] for row in results),
                        'no_answer_false_retrievals':sum(not row['expected'] and item['returned']>0 for row,item in zip(results,rows))}
            summary[name] = {**aggregate([row[name] for row in results]),
                             'at_k':aggregate([row[name]['at_k'] for row in results]),
                             'elapsed_ms':sum(row[name]['elapsed_ms'] for row in results)}
        return {'schema_version':1,'snapshot_sha256':digest(sorted(active.items())),
                'benchmark_sha256':digest(benchmark),'cases':results,'summary':summary,
                'lexical_limit':limit,'graph_context_limit':limit,'equal_result_budget':limit,
                'qualification':'selected_labels_not_independently_verified; graph_may_return_extra_context',
                'external_effects':False}

    @staticmethod
    def model_fingerprint(directory):
        directory = Path(directory).resolve(strict=True)
        files = sorted(path for path in directory.rglob('*') if path.is_file())
        if not files or any(path.is_symlink() for path in directory.rglob('*')):
            raise ValueError('empty_or_symlink_model')
        hashes = []
        for path in files:
            checksum = hashlib.sha256()
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    checksum.update(block)
            hashes.append([path.relative_to(directory).as_posix(), checksum.hexdigest()])
        return digest(hashes)

    def embed(self, directory=None, *, encoder=None, model=None):
        engine = archive_module(self.archive_root, 'intelligence')
        if encoder is None:
            model = self.model_fingerprint(directory)
            encoder = engine.BGEEmbedder(directory)
        elif directory or not isinstance(model, str) or not re.fullmatch(r'[0-9a-f]{64}', model):
            raise ValueError('reviewed_model_fingerprint_required')
        with self.db:
            self.db.execute('BEGIN')
            records = self.active()
            if len(records) > MAX_RECORDS:
                raise ValueError('vector_collection_limit_use_lexical_or_split_scope')
            current = {key: json.loads(value) for key, value in self.db.execute(
                'SELECT v.id,v.value FROM vectors v JOIN records r ON r.id=v.id '
                'WHERE r.active=1 AND v.revision=r.revision AND v.model=?', (model,))}
        values = []
        dimensions = set()
        for key, value in records.items():
            if key in current:
                vector = engine._vector(current[key])
            else:
                vector = engine._vector(encoder.encode(value['title'] + '\n' + value['text']))
                values.append((key, value['revision'], model, canonical(vector)))
            dimensions.add(len(vector))
        if len(dimensions) > 1:
            raise ValueError('embedding_dimension_mismatch')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if {r[0]:r[1] for r in self.db.execute('SELECT id,revision FROM records WHERE active=1')} != {key:value['revision'] for key,value in records.items()}:
                raise ValueError('records_changed_during_embedding')
            self.db.executemany('INSERT OR REPLACE INTO vectors VALUES(?,?,?,?)', values)
        return {'embedded': len(values), 'reused': len(current), 'model_sha256': model,
                'network': False, 'basis': 'local_encoder_requested_not_os_egress_proof'}

    def proposals(self):
        records, proposals = self.active(metadata_only=True), []
        duplicates, senders, folders = defaultdict(list), defaultdict(list), defaultdict(list)
        events = []
        for key, record in records.items():
            metadata = record.get('metadata', {})
            if record['kind'] == 'file':
                if metadata.get('content_sha256'):
                    duplicates[metadata['content_sha256']].append(key)
                folders[metadata.get('suffix', '')].append(key)
            elif record['kind'] == 'email' and metadata.get('sender'):
                senders[metadata['sender']].append(key)
            elif (record['kind'] == 'calendar' and not metadata.get('cancelled') and not metadata.get('all_day')
                  and metadata.get('event_type') != 'seriesMaster' and metadata.get('availability') != 'free'):
                try:
                    start, end = timestamp(metadata['start']), timestamp(metadata['end'])
                    if end > start:
                        events.append((start, end, key))
                except (KeyError, TypeError, ValueError):
                    pass  # Floating times / unexpanded recurrence are not known busy intervals.
        for checksum, keys in sorted(duplicates.items()):
            if len(keys) > 1:
                proposals.append({'kind': 'duplicate_review', 'evidence': keys,
                                  'suggestion': 'Review identical content; retain all paths until explicitly decided.',
                                  'content_sha256': checksum})
        for suffix, keys in sorted(folders.items()):
            if suffix and len(keys) >= 3:
                proposals.append({'kind': 'file_group', 'evidence': keys, 'suggestion': 'Consider a saved view for ' + suffix})
        for sender, keys in sorted(senders.items()):
            if len(keys) >= 3:
                proposals.append({'kind': 'mail_rule', 'evidence': keys,
                                  'suggestion': 'Consider a category for this sender; simulate on a holdout tranche.',
                                  'condition': {'sender': sender}, 'action': {'category': 'Review'},
                                  'confidence': 'frequency_only'})
        for key, observed in self.db.execute('SELECT m.id,m.observed_at FROM missing_files m JOIN records r ON r.id=m.id WHERE r.active=1 ORDER BY m.id'):
            proposals.append({'kind':'missing_file_review','evidence':[key],'observed_at':observed,
                              'suggestion':'Not observed in final eligible enumeration; review original path. No deletion inferred.'})
        events.sort()
        for index, (start, end, key) in enumerate(events):
            if len(proposals) > 100:
                break
            for other_start, other_end, other_key in events[index + 1:]:
                if other_start >= end:
                    break
                proposals.append({'kind': 'calendar_conflict', 'evidence': [key, other_key],
                                  'suggestion': 'Review overlap; consider a conflict-check or buffer rule.',
                                  'window': [max(start, other_start), min(end, other_end)]})
                if len(proposals) > 100:
                    break
        truncated = len(proposals) > 100
        proposals = proposals[:100]
        for proposal in proposals:
            proposal.update(id=digest(proposal), status='proposed', executable=False,
                            revisions={key: records[key]['revision'] for key in proposal['evidence']})
        return {'proposals': proposals, 'applied': 0, 'coverage': 'current_collection_only',
                'truncated': truncated, 'limit': 100}

    def calendar_window(self, start, end, buffer_minutes=0):
        lo, hi = (datetime.fromisoformat(timestamp(value)) for value in (start,end))
        if not lo < hi or hi-lo > timedelta(days=366) or type(buffer_minutes) is not int or not 0 <= buffer_minutes <= 120:
            raise ValueError('invalid_calendar_window')
        intervals, padded, unknown, evidence = [], [], [], []
        snapshot = []
        ignored = 0
        pad=timedelta(minutes=buffer_minutes)
        for key, record in self.active(metadata_only=True).items():
            if record['kind'] != 'calendar': continue
            citation = {'id':key,'revision':record['revision'],'uri':record['uri']}
            snapshot.append([key,record['revision']])
            meta = record.get('metadata',{})
            if meta.get('cancelled') or meta.get('availability') == 'free':
                ignored += 1
                continue
            if meta.get('all_day') or meta.get('event_type') == 'seriesMaster':
                reason = 'all_day_unexpanded' if meta.get('all_day') else 'recurrence_unexpanded'
                unknown.append({**citation,'reason':reason})
                continue
            try:
                a,b = (datetime.fromisoformat(timestamp(meta[field])) for field in ('start','end'))
                if b <= a: raise ValueError('invalid_interval')
            except (KeyError, TypeError, ValueError):
                unknown.append({**citation,'reason':'missing_or_invalid_interval'})
                continue
            if a < hi and b > lo:
                intervals.append((max(a,lo),min(b,hi)))
            if a-pad < hi and b+pad > lo:
                padded.append((max(lo,a-pad),min(hi,b+pad)))
                evidence.append(citation)
        def merge(values):
            result=[]
            for a,b in sorted(values):
                if result and a <= result[-1][1]: result[-1]=(result[-1][0],max(b,result[-1][1]))
                else: result.append((a,b))
            return result
        busy=merge(intervals)
        blocked=merge(padded)
        free=[]; cursor=lo
        for a,b in blocked:
            if cursor<a: free.append((cursor,a))
            cursor=max(cursor,b)
        if cursor<hi: free.append((cursor,hi))
        return {'scope':'observed_collection_not_provider_availability','busy_seconds':sum(int((b-a).total_seconds()) for a,b in busy),
                'free_candidate_seconds':sum(int((b-a).total_seconds()) for a,b in free),
                'free_candidates':[[a.isoformat(),b.isoformat()] for a,b in free], 'buffer_minutes':buffer_minutes,
                'unknown_event_ids':[row['id'] for row in unknown],'evidence':evidence,'external_effects':False,
                'window':[lo.isoformat(),hi.isoformat()],
                'busy_intervals':[[a.isoformat(),b.isoformat()] for a,b in busy],
                'blocked_intervals':[[a.isoformat(),b.isoformat()] for a,b in blocked],
                'unknown_events':unknown,'availability_confirmed':False,
                'snapshot_sha256':digest(sorted(snapshot)),
                'snapshot_basis':'active_calendar_record_ids_and_revisions_in_selected_collection',
                'coverage':{'calendar_records':len(snapshot),'ignored_free_or_cancelled':ignored,
                            'unknown_events':len(unknown),'intersecting_blocked_events':len(evidence)}}

    def authoritative_health(self):
        check = self.db.execute('PRAGMA quick_check').fetchall()
        tables = {row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = {'records', 'versions', 'checkpoints', 'batches', 'vectors', 'missing_files'} - tables
        if missing:
            return {'ok': False, 'reason': 'incomplete_schema', 'missing_tables': sorted(missing)}
        # A valid SQLite file and a consistent derived index cannot establish source integrity.
        checked, mismatches = 0, 0
        for key, source, source_id, revision, payload, active, historical in self.db.execute(
                'SELECT r.id,r.source,r.source_id,r.revision,r.payload,r.active,v.payload '
                'FROM records r LEFT JOIN versions v ON r.id=v.id AND r.revision=v.revision'):
            checked += 1
            try:
                record = json.loads(payload)
                self.validate_record(record)
                if (key != digest([source,source_id]) or record['id'] != source_id
                        or revision != digest(record) or active not in (0,1) or historical != payload):
                    mismatches += 1
            except (ValueError, TypeError, KeyError):
                mismatches += 1
        return {'ok':check == [('ok',)] and mismatches == 0,
                'sqlite':[row[0] for row in check], 'current_rows_checked':checked,
                'current_row_mismatches':mismatches,
                'scope':'current_rows_and_matching_history_not_authenticity_or_complete_history'}

    def health(self):
        with self.db:
            self.db.execute('BEGIN')
            authority = self.authoritative_health()
            if 'missing_tables' in authority:
                return authority
            tables = {row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            stale = self.db.execute('SELECT count(*) FROM vectors v LEFT JOIN records r ON r.id=v.id '
                                   'WHERE r.id IS NULL OR v.revision!=r.revision OR r.active=0').fetchone()[0]
            index = self.index_health() if 'lexical_index' in tables else {'consistent':False,'reason':'migration_required'}
            return {'ok':authority['ok'], 'sqlite':authority['sqlite'],'authoritative':authority,
                    'active_records':self.db.execute('SELECT count(*) FROM records WHERE active=1').fetchone()[0],
                    'stale_embeddings':stale,'lexical_index':index,'derived_search':'transactional_fts5; graph_from_current_records',
                    'repair_policy':'reimport_verified_sources_for_corruption; explicit_rebuild_index_or_embed_for_derivatives'}


def new_batch(collection, source, records, observed_at, *, after=None, removed=None):
    batch = {'schema_version': 1, 'source': source, 'observed_at': timestamp(observed_at),
             'cursor_before': collection.cursor(source), 'cursor_after': after,
             'records': records, 'tombstones': removed or []}
    batch['batch_id'] = digest(batch)
    return batch


def scan(collection, root, observed_at, *, limit=250, after=None, restart=False, optional_python=None):
    root = Path(root).absolute()
    check_optional_interpreter(optional_python)
    if any(path.is_symlink() for path in (root, *root.parents)) or not root.is_dir() or not 1 <= limit <= MAX_RECORDS:
        raise ValueError('invalid_scan_root_or_limit')
    if root.resolve().is_relative_to(collection.root):
        raise ValueError('scan_root_inside_data_root')
    source = 'files:' + root.as_uri()
    previous_cursor = collection.cursor(source)
    saved = json.loads(previous_cursor) if previous_cursor else {}
    continuing = not restart and saved.get('has_more', False)
    if after is not None and after != saved.get('after', '') and not restart:
        raise ValueError('scan_cursor_mismatch_use_restart')
    after = (after if after is not None else saved.get('after', '')) if continuing else ''
    previous_errors = saved.get('error_count', 0) if continuing else 0
    previous_examples = saved.get('error_examples', []) if continuing else []
    extractor = archive_module(collection.archive_root, 'document_extract')
    records, errors, more = [], [], False
    extraction_status=defaultdict(int)
    candidates, seen_paths, inventory = [], set(), []
    enumeration_errors = []
    for current, directories, files in os.walk(root, followlinks=False, onerror=enumeration_errors.append):
        directories[:] = sorted(name for name in directories if name not in ('.git', '.venv', 'node_modules')
                                and not (Path(current) / name).is_symlink()
                                and (Path(current) / name).resolve() != collection.root)
        for name in sorted(files):
            path = Path(current) / name
            relative = path.relative_to(root).as_posix()
            seen_paths.add(relative)
            try:
                info = path.stat(follow_symlinks=False)
            except OSError as error:
                enumeration_errors.append(error)
                continue
            identity = (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns)
            inventory.append((relative, identity))
            if relative > after:
                candidates.append((relative, path, identity))
        if len(seen_paths) > 100000:
            raise ValueError('inventory_limit_choose_smaller_root')
    if enumeration_errors:
        raise ValueError('source_enumeration_failed_checkpoint_unchanged')
    # A path/metadata fingerprint is a drift guard, not a filesystem snapshot.
    fingerprint = digest(sorted(inventory))
    if continuing and saved.get('inventory_sha256') != fingerprint:
        raise ValueError('inventory_changed_use_restart')
    candidates.sort()
    more = len(candidates) > limit
    for relative, path, identity in candidates[:limit]:
        try:
            content = read_bytes(path)
            mime = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
            result = extract_file(collection.archive_root, extractor, content, mime, optional_python)
            extraction_status[result['status']]+=1
            if result['status'] == 'failed':
                errors.append({'path': relative, 'reason': 'extraction_failed'})
                continue
            info = path.stat(follow_symlinks=False)
            if (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns) != identity:
                raise ValueError('source_changed_since_enumeration')
            text, derivative = file_derivative(result)
            records.append({'id': relative, 'kind': 'file', 'uri': path.as_uri(), 'title': path.name,
                            'text': text, 'metadata': {'relative_path': relative, 'suffix': path.suffix.lower(),
                            'size': len(content), 'content_sha256': digest(content), **derivative},
                            'edges': [{'source': path.as_uri(), 'relation': 'in_folder', 'target': path.parent.as_uri()}]})
        except (OSError, ValueError):
            errors.append({'path': relative, 'reason': 'unreadable_changed_symlink_or_limit'})
    resume = candidates[min(limit, len(candidates)) - 1][0] if candidates else after
    scan_state = {'version': 1, 'after': resume, 'has_more': more, 'inventory_sha256': fingerprint,
                  'error_count': previous_errors + len(errors),
                  'error_examples': (previous_examples + errors)[:100]}
    batch = new_batch(collection, source, records, observed_at, after=canonical(scan_state))
    batch['cursor_before'] = previous_cursor
    missing = [] if more or scan_state['error_count'] else [key for key,relative in collection.db.execute(
        'SELECT id,source_id FROM records WHERE active=1 AND source=? ORDER BY id',(source,)) if relative not in seen_paths]
    batch['missing_file_candidates']=missing
    batch['batch_id'] = digest(batch)
    return {**collection.ingest(batch), 'missing_candidates':len(missing), 'extraction_status_counts':dict(extraction_status), 'complete': not more and not scan_state['error_count'],
            'page_complete': not errors, 'has_more': more, 'resume_after': resume,
            'errors': scan_state['error_examples'], 'error_count': scan_state['error_count'],
            'resume_persisted': True, 'missing_is_deleted': False}


def check_browser_source_url(source_url):
    if not isinstance(source_url, str) or len(source_url) > 8192 or '\\' in source_url:
        raise ValueError('invalid_browser_source_url')
    if any(character.isspace() or ord(character) < 32 or ord(character) == 127 for character in source_url):
        raise ValueError('invalid_browser_source_url')
    try:
        parts = urlsplit(source_url)
        parts.port  # Validate the port without resolving or opening the URL.
    except ValueError:
        raise ValueError('invalid_browser_source_url') from None
    forbidden = {'access_token', 'authkey', 'id_token', 'sig', 'signature', 'token'}
    keys = [key.lower() for value in (parts.query, parts.fragment) for key, _ in parse_qsl(value)]
    if (parts.scheme not in ('http', 'https') or not parts.hostname
            or parts.username is not None or parts.password is not None
            or any(key in forbidden or key.startswith(('x-amz-', 'x-goog-')) for key in keys)):
        raise ValueError('invalid_browser_source_url')


def save_browser_capture(collection, path, source_url, captured_at):
    """Publish the downloaded bytes and their receipt together on one volume."""
    directory = collection.directory / 'browser-downloads'
    if directory.is_symlink() or directory.is_junction():
        raise ValueError('linked_browser_capture_directory_refused')
    directory.mkdir(mode=0o700, exist_ok=True)
    capture_id = digest([source_url, captured_at])
    destination = directory / capture_id
    relative = destination.relative_to(collection.directory).as_posix()
    checksum = hashlib.sha256()
    with TemporaryDirectory(prefix='.incoming-', dir=directory) as staging:
        prepared = Path(staging)
        with open_source(path) as (stream, size), (prepared / 'original').open('wb') as output:
            remaining = size
            while remaining:
                chunk = stream.read(min(remaining, 1024 * 1024))
                if not chunk:
                    raise ValueError('source_changed_or_size_limit')
                output.write(chunk)
                checksum.update(chunk)
                remaining -= len(chunk)
            if stream.read(1):
                raise ValueError('source_changed_or_size_limit')
            output.flush()
            os.fsync(output.fileno())
        capture = {
            'schema_version': 1,
            'capture_id': capture_id,
            'source_url': source_url,
            'captured_at': captured_at,
            'original_name': path.name,
            'content_sha256': checksum.hexdigest(),
            'size': size,
            'original_path': relative + '/original',
            'receipt_path': relative + '/capture.json',
        }
        with (prepared / 'capture.json').open('wb') as output:
            output.write(canonical(capture).encode() + b'\n')
            output.flush()
            os.fsync(output.fileno())
        if not destination.exists() and not destination.is_symlink() and not destination.is_junction():
            try:
                prepared.rename(destination)
            except OSError:
                if not destination.exists():
                    raise
            else:
                return capture
        if json.loads(read_bytes(destination / 'capture.json', 32 * 1024)) != capture:
            raise ValueError('browser_capture_conflict')
        with open_source(destination / 'original') as (stored, stored_size):
            if stored_size != size or hashlib.file_digest(stored, 'sha256').hexdigest() != capture['content_sha256']:
                raise ValueError('browser_capture_integrity_error')
    return capture


def import_browser_download(collection, path, source_url, captured_at, *, optional_python=None):
    check_browser_source_url(source_url)
    captured_at = timestamp(captured_at)
    check_optional_interpreter(optional_python)
    path = Path(path)
    if path.suffix.lower() in ('.crdownload', '.part', '.download'):
        raise ValueError('completed_browser_download_required')
    capture = save_browser_capture(collection, path, source_url, captured_at)
    extractor = archive_module(collection.archive_root, 'document_extract')
    mime = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
    if capture['size'] <= MAX_BYTES:
        content = read_bytes(collection.directory / capture['original_path'])
        if digest(content) != capture['content_sha256']:
            raise ValueError('browser_capture_integrity_error')
        result = extract_file(collection.archive_root, extractor, content, mime, optional_python)
    else:
        result = extractor.outcome('unsupported', 'size_limit')
    outcome = {'capture': capture, 'extraction': result['status'], 'extraction_reason': result.get('reason')}
    if result['status'] == 'failed':
        return {**outcome, 'ok': False}
    text, derivative = file_derivative(result)
    capture_id = capture['capture_id']
    source = 'browser-downloads'
    record = {'id': capture_id, 'kind': 'file', 'uri': source_url, 'title': capture['original_name'],
              'text': text, 'metadata': {'browser_capture': capture, 'suffix': path.suffix.lower(),
                                         'size': capture['size'], 'content_sha256': capture['content_sha256'],
                                         **derivative}}
    batch = new_batch(collection, source, [record], captured_at)
    return {**collection.ingest(batch), **outcome, 'record_id': digest([source, capture_id]),
            'revision': digest(record)}


def eml_record(path, archive_root):
    path = Path(path).absolute()
    return email_record(read_bytes(path),path.as_uri(),path.as_uri(),archive_root)


def email_record(content, identifier, uri, archive_root):
    message = BytesParser(policy=policy.default).parsebytes(content)
    body = message.get_body(preferencelist=('plain', 'html'))
    text = body.get_content() if body else ''
    if not isinstance(text, str):
        text = ''
    if body and body.get_content_type() == 'text/html':
        text = extract_body(archive_module(archive_root, 'document_extract'), text.encode(), 'text/html')
    sender = parseaddr(str(message.get('From', '')))[1]
    message_id = str(message.get('Message-ID', uri))
    references = str(message.get('References', '')).split()[-30:]
    return {'id': identifier, 'kind': 'email', 'uri': uri,
            'title': str(message.get('Subject', ''))[:4096], 'text': text[:262144],
            'metadata': {'sender': sender, 'message_id': message_id,
                         'date_header_claim': str(message.get('Date', '')),
                         'content_sha256': digest(content), 'text_truncated': len(text) > 262144},
            'edges': [{'source': message_id, 'relation': 'references', 'target': target} for target in references]}


def graph_page(collection, envelope):
    """Import an explicitly exported Graph delta page, never fetch a URL."""
    kind = envelope['kind']
    if kind not in ('email', 'calendar') or envelope.get('id_type') != 'ImmutableId':
        raise ValueError('graph_kind_and_immutable_ids_required')
    page = envelope['page']
    if not isinstance(page,dict) or not isinstance(page.get('value'),list) or any(not isinstance(item,dict) for item in page['value']):
        raise ValueError('invalid_graph_page')
    links = [page[key] for key in ('@odata.nextLink', '@odata.deltaLink') if key in page]
    if len(links) != 1 or not isinstance(links[0], str):
        raise ValueError('one_checkpoint_link_required')
    url = urlsplit(links[0])
    if url.scheme != 'https' or url.hostname != 'graph.microsoft.com' or url.username or url.port not in (None, 443):
        raise ValueError('invalid_graph_checkpoint_origin')
    batch_id = digest(envelope)
    applied = collection.db.execute('SELECT receipt FROM batches WHERE id=?', (batch_id,)).fetchone()
    if applied:
        return {**json.loads(applied[0]), 'replayed': True}
    identifiers = [item['id'] for item in page['value']]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError('multiple_graph_versions_require_explicit_reconciliation')
    if len(identifiers)>MAX_RECORDS: raise ValueError('tranche_limit')
    existing = {}
    for identifier in identifiers:
        row=collection.db.execute('SELECT payload FROM records WHERE id=? AND active=1',(digest([envelope['source'],identifier]),)).fetchone()
        if row: existing[identifier]=json.loads(row[0])
    extractor = archive_module(collection.archive_root, 'document_extract')
    records, removed = [], []
    for item in page['value']:
        if '@removed' in item:
            removed.append(item['id'])
            continue
        record = existing.get(item['id'], {'id': item['id'], 'kind': kind,
            'uri': 'urn:aegis:graph:' + item['id'], 'title': '', 'text': '', 'metadata': {}, 'edges': []})
        if record['kind'] != kind:
            raise ValueError('graph_source_kind_changed')
        if 'body' in item or 'bodyPreview' in item:
            body = item.get('body') or {}
            raw = (body.get('content') or '') if 'body' in item else (item.get('bodyPreview') or '')
            record['text'] = extract_body(extractor, raw.encode(), 'text/html'
                if body.get('contentType', '').lower() == 'html' else 'text/plain')[:262144]
        if 'subject' in item: record['title'] = (item['subject'] or '')[:4096]
        if 'webLink' in item: record['uri'] = item['webLink'] or 'urn:aegis:graph:' + item['id']
        metadata = record['metadata']
        metadata['provider_id'] = item['id']
        if 'changeKey' in item: metadata['change_key'] = item['changeKey']
        for source_key,target_key in (('receivedDateTime','received_at'),('isRead','is_read'),('categories','categories')):
            if source_key in item: metadata[target_key]=item[source_key]
        if 'from' in item: metadata['sender'] = ((item['from'] or {}).get('emailAddress') or {}).get('address', '')
        if kind == 'calendar':
            for field in ('start', 'end'):
                if field not in item:
                    continue
                value = item[field] or {}
                moment = value.get('dateTime', '')
                if value.get('timeZone') == 'UTC' and moment and not re.search(r'(Z|[+-]\d\d:\d\d)$', moment):
                    moment += '+00:00'
                metadata[field] = moment
                metadata[field + '_timezone'] = value.get('timeZone')
            for source_key, target_key in (('isCancelled', 'cancelled'), ('isAllDay', 'all_day'),
                                           ('recurrence', 'recurrence'), ('type', 'event_type'), ('showAs','availability')):
                if source_key in item: metadata[target_key] = item[source_key]
        entity_key = 'conversationId' if kind == 'email' else 'iCalUId'
        if entity_key in item:
            entity = item[entity_key]
            record['edges'] = [{'source': digest([envelope['source'], item['id']]),
                               'relation': 'in_thread' if kind == 'email' else 'calendar_uid',
                               'target': digest([envelope['source'], entity])}] if entity else []
        records.append(record)
    batch = new_batch(collection, envelope['source'], records, envelope['observed_at'], after=links[0], removed=removed)
    batch['cursor_before'] = envelope.get('cursor_before')
    batch['batch_id'] = batch_id
    return collection.ingest(batch)


def scoped_profile(profile, fields):
    if not isinstance(profile, dict) or set(profile) != set(fields):
        raise ValueError('invalid_provider_profile')
    if any(not isinstance(value,str) or not value.strip() or len(value)>1024 or any(ord(c)<32 for c in value) for value in profile.values()):
        raise ValueError('invalid_provider_profile')
    return profile


def sync_graph(collection, profile, observed_at, get):
    """One folder/calendarView delta page. Caller supplies a consented read token."""
    if not isinstance(profile,dict): raise ValueError('invalid_provider_profile')
    kind=profile.get('kind')
    if kind=='email':
        scoped_profile(profile,('kind','account','folder'))
        path='/v1.0/users/'+quote(profile['account'],safe='')+'/mailFolders/'+quote(profile['folder'],safe='')+'/messages/delta'
        query=urlencode({'$select':'id,subject,body,from,webLink,changeKey,conversationId,receivedDateTime,isRead,categories'})
    elif kind=='calendar':
        scoped_profile(profile,('kind','account','start','end'))
        start,end=timestamp(profile['start']),timestamp(profile['end'])
        if not start<end or datetime.fromisoformat(end)-datetime.fromisoformat(start)>timedelta(days=366): raise ValueError('invalid_calendar_window')
        path='/v1.0/users/'+quote(profile['account'],safe='')+'/calendarView/delta'
        query=urlencode({'startDateTime':start,'endDateTime':end})
    else: raise ValueError('invalid_graph_kind')
    source='graph-live:'+digest(profile)
    cursor=collection.cursor(source)
    def check(url):
        if not isinstance(url,str): raise ValueError('graph_scope_mismatch')
        parts=urlsplit(url)
        if (parts.scheme!='https' or parts.hostname!='graph.microsoft.com' or parts.username or parts.password or
                parts.port not in (None,443) or parts.fragment or unquote(parts.path)!=unquote(path)):
            raise ValueError('graph_scope_mismatch')
    url=cursor or 'https://graph.microsoft.com'+path+'?'+query
    check(url)
    page=get(url,{'Prefer':'IdType="ImmutableId", outlook.timezone="UTC", odata.maxpagesize=50'})
    for link in ('@odata.nextLink','@odata.deltaLink'):
        if link in page: check(page[link])
    result=graph_page(collection,{'kind':kind,'source':source,'observed_at':observed_at,'cursor_before':cursor,'id_type':'ImmutableId','page':page})
    return {**result,'source':source,'round_complete':'@odata.deltaLink' in page,'provider':'microsoft_graph'}


def google_calendar_url(profile):
    scoped_profile(profile,('account','calendar'))
    if profile['calendar']=='primary': raise ValueError('explicit_calendar_id_required')
    return 'https://www.googleapis.com/calendar/v3/calendars/'+quote(profile['calendar'],safe='')+'/events'


def sync_google_calendar(collection, profile, observed_at, get):
    google_calendar_url(profile)
    source='google-calendar:'+digest(profile)
    before=collection.cursor(source)
    state=json.loads(before) if before else {}
    params={'singleEvents':'true','showDeleted':'true','maxResults':'50'}
    if state.get('sync'): params['syncToken']=state['sync']
    if state.get('page'): params['pageToken']=state['page']
    page=get(params)
    next_page,next_sync=page.get('nextPageToken'),page.get('nextSyncToken')
    if bool(next_page)==bool(next_sync) or not isinstance(next_page or next_sync,str): raise ValueError('invalid_calendar_checkpoint')
    records,removed=[],[]
    for event in page['items']:
        identifier=event['id']
        if event.get('status')=='cancelled': removed.append(identifier); continue
        start,end=event['start'],event['end']
        meta={'start':start.get('dateTime',start.get('date','')),'end':end.get('dateTime',end.get('date','')),
              'all_day':'date' in start,'availability':'free' if event.get('transparency')=='transparent' else 'busy',
              'provider_id':identifier,'event_type':'occurrence' if event.get('recurringEventId') else 'singleInstance'}
        if not meta['all_day']:
            timestamp(meta['start']); timestamp(meta['end'])
        entity=event.get('recurringEventId') or event.get('iCalUID')
        records.append({'id':identifier,'kind':'calendar','uri':event.get('htmlLink') or 'urn:aegis:google-calendar:'+identifier,
            'title':(event.get('summary') or '')[:4096],'text':(event.get('description') or '')[:262144],
            'metadata':meta,'edges':[{'source':digest([source,identifier]),'relation':'calendar_uid','target':digest([source,entity])}] if entity else []})
    after=canonical({'sync':state.get('sync'),'page':next_page} if next_page else {'sync':next_sync})
    batch=new_batch(collection,source,records,observed_at,after=after,removed=removed)
    batch['cursor_before']=before; batch['batch_id']=digest(batch)
    return {**collection.ingest(batch),'source':source,'round_complete':not next_page,'provider':'google_calendar'}


def sync_gmail(collection,profile,observed_at,get):
    """One bounded list/history page, then fetch current raw versions by ID.

    Baseline history is captured before the initial census so intervening changes
    remain eligible for the subsequent history pass. No inference from absence.
    """
    scoped_profile(profile,('account',))
    account=get('profile',{})
    if account.get('emailAddress','').casefold()!=profile['account'].casefold(): raise ValueError('gmail_account_mismatch')
    source='gmail:'+digest({'account':profile['account'].casefold()})
    before=collection.cursor(source)
    state=json.loads(before) if before else {'phase':'full','start':account['historyId']}
    if state['phase']=='full':
        params={'maxResults':'25','includeSpamTrash':'true'}
        if state.get('page'): params['pageToken']=state['page']
        page=get('messages',params)
        ids={item['id'] for item in page.get('messages',[])}; removed=set()
        after={'phase':'full','start':state['start'],'page':page['nextPageToken']} if page.get('nextPageToken') else {'phase':'history','start':state['start']}
    elif state['phase']=='history':
        params={'maxResults':'20','startHistoryId':state['start']}
        if state.get('page'): params['pageToken']=state['page']
        page=get('history',params)
        ids=set(); removed=set()
        for change in page.get('history',[]):
            for name in ('messagesAdded','messagesDeleted','labelsAdded','labelsRemoved'):
                for item in change.get(name,[]):
                    identifier=item['message']['id']
                    if name=='messagesDeleted': removed.add(identifier); ids.discard(identifier)
                    elif identifier in removed:
                        raise ValueError('gmail_conflicting_history_requires_reconciliation')
                    else: ids.add(identifier)
            for item in change.get('messages',[]):
                if item['id'] not in removed: ids.add(item['id'])
        after={'phase':'history','start':state['start'],'page':page['nextPageToken']} if page.get('nextPageToken') else {'phase':'history','start':page['historyId']}
    else: raise ValueError('invalid_gmail_checkpoint')
    if len(ids|removed)>100: raise ValueError('gmail_page_change_limit_checkpoint_unchanged')
    records=[]
    for identifier in sorted(ids):
        if not isinstance(identifier,str) or not re.fullmatch('[A-Za-z0-9_-]{1,256}',identifier): raise ValueError('invalid_gmail_id')
        raw=get('messages/'+identifier,{'format':'raw'})
        if raw.get('id')!=identifier or not isinstance(raw.get('raw'),str): raise ValueError('gmail_message_identity_mismatch')
        body=base64.b64decode(raw['raw']+'='*(-len(raw['raw'])%4),altchars=b'-_',validate=True)
        if len(body)>MAX_BYTES: raise ValueError('gmail_message_size_limit')
        record=email_record(body,identifier,'urn:aegis:gmail:'+identifier,collection.archive_root)
        record['metadata'].update(provider_id=identifier,labels=raw.get('labelIds',[]),history_id=raw.get('historyId'))
        if raw.get('threadId'): record['edges'].append({'source':digest([source,identifier]),'relation':'in_thread','target':digest([source,raw['threadId']])})
        records.append(record)
    batch=new_batch(collection,source,records,observed_at,after=canonical(after),removed=sorted(removed))
    batch['cursor_before']=before; batch['batch_id']=digest(batch)
    return {**collection.ingest(batch),'source':source,'round_complete':not page.get('nextPageToken'),'next_phase':after['phase'],'provider':'gmail'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', default=os.environ.get('AEGIS_DATA_ROOT', str(DEFAULT_ROOT)))
    parser.add_argument('--collection', default='default')
    parser.add_argument('--archive-root', default=str(Path(__file__).resolve().parent.parent / 'aegisarchive'))
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('health')
    commands.add_parser('propose')
    commands.add_parser('capabilities')
    commands.add_parser('rebuild-index')
    withdraw = commands.add_parser('withdraw'); withdraw.add_argument('record_id'); withdraw.add_argument('--expect-revision',required=True); withdraw.add_argument('--observed-at',required=True)
    window = commands.add_parser('calendar-window'); window.add_argument('start'); window.add_argument('end'); window.add_argument('--buffer-minutes',type=int,default=0)
    for command in ('sync-graph','sync-google-calendar','sync-gmail'):
        provider = commands.add_parser(command); provider.add_argument('profile'); provider.add_argument('--observed-at',required=True)

    ingest = commands.add_parser('import-batch'); ingest.add_argument('file')
    page = commands.add_parser('import-graph-page'); page.add_argument('file')
    download = commands.add_parser('import-browser-download', help='preserve and index one completed download')
    download.add_argument('file')
    download.add_argument('--source-url', required=True)
    download.add_argument('--captured-at', required=True)
    download.add_argument('--optional-python')
    inventory = commands.add_parser('scan'); inventory.add_argument('root')
    inventory.add_argument('--limit', type=int, default=250); inventory.add_argument('--after')
    inventory.add_argument('--restart', action='store_true')
    inventory.add_argument('--observed-at', required=True)
    inventory.add_argument('--optional-python')
    mail = commands.add_parser('import-eml'); mail.add_argument('files', nargs='+')
    mail.add_argument('--source', required=True); mail.add_argument('--observed-at', required=True)
    search = commands.add_parser('search'); search.add_argument('query')
    search.add_argument('--limit', type=int, default=10); search.add_argument('--model-directory'); search.add_argument('--no-graph',action='store_true')
    evaluate = commands.add_parser('evaluate'); evaluate.add_argument('benchmark'); evaluate.add_argument('--limit',type=int,default=10)
    embed = commands.add_parser('embed'); embed.add_argument('model_directory')
    args = parser.parse_args(argv)
    if args.command == 'capabilities':
        print((Path(__file__).parent / 'capabilities.json').read_text())
        return 0
    if args.command in ('sync-graph','sync-google-calendar','sync-gmail'):
        raise ValueError('live_provider_deferred')
    if args.command == 'rebuild-index':
        existing=Collection(args.data_root,args.collection,args.archive_root,read_only=True)
        try:
            if not existing.health()['ok']: raise ValueError('authoritative_database_requires_recovery')
        finally: existing.close()
    collection = Collection(args.data_root, args.collection, args.archive_root,
                            read_only=args.command in ('health','search','propose','calendar-window','evaluate'))
    try:
        if args.command == 'health': result = collection.health()
        elif args.command == 'rebuild-index': result = collection.rebuild_index()
        elif args.command == 'calendar-window': result = collection.calendar_window(args.start,args.end,args.buffer_minutes)
        elif args.command == 'withdraw': result = collection.withdraw(args.record_id,args.expect_revision,args.observed_at)
        elif args.command == 'propose': result = collection.proposals()
        elif args.command == 'import-batch': result = collection.ingest(json.loads(read_bytes(args.file, 32 * 1024 * 1024)))
        elif args.command == 'import-graph-page': result = graph_page(collection, json.loads(read_bytes(args.file, 32 * 1024 * 1024)))
        elif args.command == 'import-browser-download':
            result = import_browser_download(collection, args.file, args.source_url, args.captured_at,
                                             optional_python=args.optional_python)
        elif args.command == 'scan': result = scan(collection, args.root, args.observed_at, limit=args.limit, after=args.after, restart=args.restart, optional_python=args.optional_python)
        elif args.command == 'import-eml': result = collection.ingest(new_batch(collection, args.source,
            [eml_record(path, collection.archive_root) for path in args.files], args.observed_at))
        elif args.command == 'embed': result = collection.embed(args.model_directory)
        elif args.command == 'evaluate': result = collection.evaluate(json.loads(read_bytes(args.benchmark, 1024*1024)),args.limit)
        else: result = collection.search(args.query, args.limit, args.model_directory,not args.no_graph)
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
        return 2 if result.get('ok') is False else 0
    finally:
        collection.close()


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, ImportError) as error:
        print(json.dumps({'error': type(error).__name__, 'detail': str(error)[:200]}), file=sys.stderr)
        sys.exit(2)
