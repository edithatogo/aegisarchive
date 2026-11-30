"""Archive relocation must not turn completed dependencies into unknown tracks."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts import track_health


class ArchiveLookupTests(unittest.TestCase):
    def test_archived_dependencies_and_external_delegations(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / 'tracks').mkdir()
            pack = root / 'archive' / 'done'
            pack.mkdir(parents=True)
            (pack / 'metadata.json').write_text(json.dumps({'status': 'completed'}))
            backlog = root / 'backlog.md'
            backlog.write_text('## Approved\n| P0 | done | T1 | done | - | - |\n## G2 companion-program delegations\n| P3 | companion_g2 | task | blocked | companion | G2 |\n')
            with patch.object(track_health, 'TRACKS', str(root / 'tracks')), patch.object(track_health, 'BACKLOG', str(backlog)):
                self.assertEqual([t['id'] for t in track_health.load_tracks()], ['done'])
                self.assertEqual(track_health.backlog_track_ids(), ['done'])

    def test_unknown_backlog_reference_reports_count_without_raw_text(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / 'tracks').mkdir()
            backlog = root / 'backlog.md'
            backlog.write_text('## Approved\n| P0 | private fixture label | T1 | open | - | - |\n')
            output = StringIO()
            with (patch.object(track_health, 'TRACKS', str(root / 'tracks')),
                  patch.object(track_health, 'BACKLOG', str(backlog)),
                  redirect_stdout(output)):
                self.assertEqual(track_health.main(['--strict']), 1)
        self.assertIn('1 backlog row(s) reference unknown tracks', output.getvalue())
        self.assertNotIn('private fixture label', output.getvalue())
