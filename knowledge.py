#!/usr/bin/env python3
"""Bounded local collections, transactional tranches and cited retrieval.

Source files are read only. AegisArchive owns extraction and hybrid retrieval.
No account discovery, network request, model download or task execution occurs.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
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
from urllib.parse import urlsplit

MAX_BYTES = 8 * 1024 * 1024
MAX_RECORDS = 2000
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


def read_bytes(path, limit=MAX_BYTES):
    """Reject symlinks/nonregular sources and changes during this bounded read."""
    path = Path(path).absolute()
    if any(parent.is_symlink() for parent in (path, *path.parents)):
        raise ValueError('symlink_source_refused')
    before = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
        raise ValueError('source_type_or_size_limit')
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(descriptor, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            raise ValueError('source_changed')
        content = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    if len(content) > limit or (opened.st_size, opened.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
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
        ''')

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
        identifiers = [item['id'] for item in records] + removed
        if len(identifiers) != len(set(identifiers)):
            raise ValueError('duplicate_or_conflicting_record')
        before, after = batch.get('cursor_before'), batch.get('cursor_after')
        if any(v is not None and (not isinstance(v, str) or len(v) > 32768) for v in (before, after)):
            raise ValueError('invalid_cursor')
        receipt = {'schema_version': 1, 'batch_id': batch_id, 'batch_sha256': digest(batch),
                   'records': len(records), 'tombstones': len(removed), 'checkpoint_advanced': True,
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
            count = self.db.execute('SELECT count(*) FROM records WHERE active=1').fetchone()[0]
            if count > MAX_RECORDS:
                raise ValueError('collection_limit_split_into_explicit_collections')
            self.db.execute('INSERT INTO checkpoints VALUES(?,?) ON CONFLICT(source) DO UPDATE SET cursor=excluded.cursor',
                            (source, after))
            self.db.execute('INSERT INTO batches VALUES(?,?,?)', (batch_id, digest(batch), canonical(receipt)))
        return receipt

    def active(self):
        return {row[0]: {**json.loads(row[2]), 'record_id': row[0], 'revision': row[1]}
                for row in self.db.execute('SELECT id,revision,payload FROM records WHERE active=1 ORDER BY id')}

    def search(self, query, limit=10, model_directory=None, graph=True):
        if not isinstance(query, str) or not query.strip() or len(query) > 4096 or not 1 <= limit <= 50:
            raise ValueError('invalid_query')
        engine = archive_module(self.archive_root, 'intelligence')
        records = self.active()
        memory = engine.Memory(':memory:')  # Rebuilt from current scope; no stale derived state.
        try:
            vectors = {}
            query_vector = None
            if model_directory:
                fingerprint = self.model_fingerprint(model_directory)
                vectors = {key: json.loads(value) for key, value in self.db.execute(
                    'SELECT v.id,v.value FROM vectors v JOIN records r ON r.id=v.id '
                    'WHERE r.active=1 AND v.revision=r.revision AND v.model=?', (fingerprint,))}
                if len(vectors) != len(records):
                    raise ValueError('embedding_index_incomplete_run_embed')
                query_vector = engine.BGEEmbedder(model_directory).encode(query, query=True)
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
            return {'mode': 'lexical_vector_graph' if model_directory else 'lexical_graph',
                    'generation': 'not_requested', 'active_records': len(records),
                    'hits': [{'id': key, 'revision': records[key]['revision'], 'uri': records[key]['uri'],
                              'title': records[key]['title'], 'excerpt': records[key]['text'][:1200],
                              'score': score, 'basis': basis} for key, score, basis in selected],
                    'edges': [{**edge, 'evidence': {'id': edge['document'],
                              'revision': records[edge['document']]['revision'],
                              'uri': records[edge['document']]['uri']}} for edge in edges],
                    'graph_basis': 'explicit_source_metadata_not_inferred_truth'}
        finally:
            memory.close()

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

    def embed(self, directory):
        engine = archive_module(self.archive_root, 'intelligence')
        model = self.model_fingerprint(directory)
        embedder = engine.BGEEmbedder(directory)
        records = self.active()
        values = [(key, value['revision'], model, canonical(embedder.encode(value['title'] + '\n' + value['text'])))
                  for key, value in records.items()]
        with self.db:
            self.db.executemany('INSERT OR REPLACE INTO vectors VALUES(?,?,?,?)', values)
        return {'embedded': len(values), 'model_sha256': model, 'network': False}

    def proposals(self):
        records, proposals = self.active(), []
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
                  and metadata.get('event_type') != 'seriesMaster'):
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

    def health(self):
        check = self.db.execute('PRAGMA quick_check').fetchall()
        tables = {row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = {'records', 'versions', 'checkpoints', 'batches', 'vectors'} - tables
        if missing:
            return {'ok': False, 'reason': 'incomplete_schema', 'missing_tables': sorted(missing)}
        stale = self.db.execute('SELECT count(*) FROM vectors v JOIN records r ON r.id=v.id '
                               'WHERE v.revision!=r.revision OR r.active=0').fetchone()[0]
        return {'ok': check == [('ok',)], 'sqlite': [row[0] for row in check],
                'active_records': len(self.active()), 'stale_embeddings': stale,
                'derived_search': 'rebuilt_from_current_records_per_query',
                'repair_policy': 'reimport_verified_sources_for_corruption; explicit_embed_for_stale_vectors'}


def new_batch(collection, source, records, observed_at, *, after=None, removed=None):
    batch = {'schema_version': 1, 'source': source, 'observed_at': timestamp(observed_at),
             'cursor_before': collection.cursor(source), 'cursor_after': after,
             'records': records, 'tombstones': removed or []}
    batch['batch_id'] = digest(batch)
    return batch


def scan(collection, root, observed_at, *, limit=250, after=None, restart=False):
    root = Path(root).absolute()
    if root.is_symlink() or not root.is_dir() or not 1 <= limit <= MAX_RECORDS:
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
    candidates = []
    enumeration_errors = []
    for current, directories, files in os.walk(root, followlinks=False, onerror=enumeration_errors.append):
        directories[:] = sorted(name for name in directories if name not in ('.git', '.venv', 'node_modules')
                                and not (Path(current) / name).is_symlink()
                                and (Path(current) / name).resolve() != collection.root)
        for name in sorted(files):
            path = Path(current) / name
            relative = path.relative_to(root).as_posix()
            if relative > after:
                candidates.append((relative, path))
        if len(candidates) > 100000:
            raise ValueError('inventory_limit_choose_smaller_root')
    if enumeration_errors:
        raise ValueError('source_enumeration_failed_checkpoint_unchanged')
    candidates.sort()
    more = len(candidates) > limit
    for relative, path in candidates[:limit]:
        try:
            content = read_bytes(path)
            mime = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
            result = extractor.extract(content, mime=mime)
            text = result['text'][:262144]
            records.append({'id': relative, 'kind': 'file', 'uri': path.as_uri(), 'title': path.name,
                            'text': text, 'metadata': {'relative_path': relative, 'suffix': path.suffix.lower(),
                            'size': len(content), 'content_sha256': digest(content),
                            'extraction': result['status'], 'text_truncated': len(result['text']) > len(text)},
                            'edges': [{'source': path.as_uri(), 'relation': 'in_folder', 'target': path.parent.as_uri()}]})
        except (OSError, ValueError):
            errors.append({'path': relative, 'reason': 'unreadable_changed_symlink_or_limit'})
    resume = candidates[min(limit, len(candidates)) - 1][0] if candidates else after
    scan_state = {'version': 1, 'after': resume, 'has_more': more,
                  'error_count': previous_errors + len(errors),
                  'error_examples': (previous_examples + errors)[:100]}
    batch = new_batch(collection, source, records, observed_at, after=canonical(scan_state))
    batch['cursor_before'] = previous_cursor
    batch['batch_id'] = digest(batch)
    return {**collection.ingest(batch), 'complete': not more and not scan_state['error_count'],
            'page_complete': not errors, 'has_more': more, 'resume_after': resume,
            'errors': scan_state['error_examples'], 'error_count': scan_state['error_count'],
            'resume_persisted': True, 'missing_is_deleted': False}


def eml_record(path, archive_root):
    path = Path(path).absolute()
    content = read_bytes(path)
    message = BytesParser(policy=policy.default).parsebytes(content)
    body = message.get_body(preferencelist=('plain', 'html'))
    text = body.get_content() if body else ''
    if not isinstance(text, str):
        text = ''
    if body and body.get_content_type() == 'text/html':
        text = extract_body(archive_module(archive_root, 'document_extract'), text.encode(), 'text/html')
    sender = parseaddr(str(message.get('From', '')))[1]
    message_id = str(message.get('Message-ID', path.as_uri()))
    references = str(message.get('References', '')).split()[-30:]
    return {'id': path.as_uri(), 'kind': 'email', 'uri': path.as_uri(),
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
    existing = {row[0]: json.loads(row[1]) for row in collection.db.execute(
        'SELECT source_id,payload FROM records WHERE source=? AND active=1', (envelope['source'],))}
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
            raw = body.get('content') or item.get('bodyPreview') or ''
            record['text'] = extract_body(extractor, raw.encode(), 'text/html'
                if body.get('contentType', '').lower() == 'html' else 'text/plain')[:262144]
        if 'subject' in item: record['title'] = (item['subject'] or '')[:4096]
        if 'webLink' in item: record['uri'] = item['webLink'] or 'urn:aegis:graph:' + item['id']
        metadata = record['metadata']
        metadata['provider_id'] = item['id']
        if 'changeKey' in item: metadata['change_key'] = item['changeKey']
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
                                           ('recurrence', 'recurrence'), ('type', 'event_type')):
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', default=os.environ.get('AEGIS_DATA_ROOT', str(DEFAULT_ROOT)))
    parser.add_argument('--collection', default='default')
    parser.add_argument('--archive-root', default=str(Path(__file__).resolve().parent.parent / 'aegisarchive'))
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('health')
    commands.add_parser('propose')
    commands.add_parser('capabilities')
    ingest = commands.add_parser('import-batch'); ingest.add_argument('file')
    page = commands.add_parser('import-graph-page'); page.add_argument('file')
    inventory = commands.add_parser('scan'); inventory.add_argument('root')
    inventory.add_argument('--limit', type=int, default=250); inventory.add_argument('--after')
    inventory.add_argument('--restart', action='store_true')
    inventory.add_argument('--observed-at', required=True)
    mail = commands.add_parser('import-eml'); mail.add_argument('files', nargs='+')
    mail.add_argument('--source', required=True); mail.add_argument('--observed-at', required=True)
    search = commands.add_parser('search'); search.add_argument('query')
    search.add_argument('--limit', type=int, default=10); search.add_argument('--model-directory')
    embed = commands.add_parser('embed'); embed.add_argument('model_directory')
    args = parser.parse_args(argv)
    if args.command == 'capabilities':
        print((Path(__file__).parent / 'capabilities.json').read_text())
        return 0
    collection = Collection(args.data_root, args.collection, args.archive_root, read_only=args.command == 'health')
    try:
        if args.command == 'health': result = collection.health()
        elif args.command == 'propose': result = collection.proposals()
        elif args.command == 'import-batch': result = collection.ingest(json.loads(read_bytes(args.file, 32 * 1024 * 1024)))
        elif args.command == 'import-graph-page': result = graph_page(collection, json.loads(read_bytes(args.file, 32 * 1024 * 1024)))
        elif args.command == 'scan': result = scan(collection, args.root, args.observed_at, limit=args.limit, after=args.after, restart=args.restart)
        elif args.command == 'import-eml': result = collection.ingest(new_batch(collection, args.source,
            [eml_record(path, collection.archive_root) for path in args.files], args.observed_at))
        elif args.command == 'embed': result = collection.embed(args.model_directory)
        else: result = collection.search(args.query, args.limit, args.model_directory)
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
