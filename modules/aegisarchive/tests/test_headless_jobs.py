from contextlib import closing
from pathlib import Path
import tempfile, unittest
from cli.jobs import JobStore
from unittest.mock import patch
import mcp.server as mcp_server
class Jobs(unittest.TestCase):
 def test_idempotent_lifecycle_and_lease(self):
  with tempfile.TemporaryDirectory() as folder, closing(JobStore(Path(folder) / 'jobs.sqlite')) as store:
   profile = {'profile_id': 'fixture'}
   run_id = store.start(profile)['run_id']
   self.assertEqual(store.start(profile)['run_id'], run_id)
   self.assertTrue(store.acquire(run_id))
   self.assertFalse(store.acquire(run_id))
   store.transition(run_id, 'paused')
   self.assertTrue(store.acquire(run_id))
   store.transition(run_id, 'complete')
   self.assertFalse(store.acquire(run_id))
 def test_opt_in_schedule_and_redacted_notification(self):
  with tempfile.TemporaryDirectory() as folder, closing(JobStore(Path(folder) / 'jobs.sqlite')) as store:
   state = store.start({'profile_id': 'fixture'})
   self.assertNotIn('profile_id', store.notification(state))
   self.assertRaises(ValueError, JobStore.schedule, {'enabled': False})
   self.assertEqual(JobStore.schedule({'enabled': True, 'interval_seconds': 60})['overlap_policy'], 'skip')
 def test_mcp_lifecycle_is_scoped(self):
  with tempfile.TemporaryDirectory() as d, patch.object(mcp_server, 'REPO_ROOT', d):
   st=mcp_server.handle_tool_call('job_start', {'spec':{'profile_id':'fixture'}})
   self.assertEqual(mcp_server.handle_tool_call('job_status', {'run_id':st['run_id']})['state'],'queued')
   self.assertEqual(mcp_server.handle_tool_call('job_transition', {'run_id':st['run_id'],'state':'cancelled'})['state'],'cancelled')
if __name__=='__main__': unittest.main()
