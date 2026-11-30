"""Synthetic parent-console fixture and optional sandboxed Python browser smoke."""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('r8',ROOT/'extensions.py')
r8=importlib.util.module_from_spec(spec);spec.loader.exec_module(r8)
w=r8.w


def fixture(base, portal_fixture=False):
    """Only fictional records; preserve the actual module and dispatcher boundaries."""
    base=Path(base).resolve()
    if base==ROOT or ROOT in base.parents or not base.is_dir() or any(base.iterdir()):
        raise ValueError('require_empty_fixture_directory_outside_source')
    data=base/'data'
    collection=w.module_owner('knowledge').Collection(data,'demo',w.archive_root())
    batch={'schema_version':1,'source':'fixture','observed_at':'2026-01-01T00:00:00Z',
           'cursor_before':None,'cursor_after':None,'tombstones':[],
           'records':[{'id':'sample','kind':'file','uri':'urn:example:sample',
                       'title':'Water report','text':'Water use was observed.'},
                      {'id':'meeting','kind':'calendar','uri':'urn:example:meeting',
                       'title':'Planning meeting','text':'Fictional planning meeting',
                       'metadata':{'start':'2026-01-01T09:00:00Z','end':'2026-01-01T10:00:00Z'}}]}
    batch['batch_id']=w.canonical_hash(batch)
    try:collection.ingest(batch)
    finally:collection.close()
    archive=data/'aegisarchive';archive.mkdir(parents=True)
    catalogue=archive/'catalogue.sqlite'
    script="""from portable.document_catalogue import Catalogue
from portable.document_search import SearchIndex
from portable.document_extract import extract
import sys
c=Catalogue(sys.argv[1])
r=c.register('https://example.invalid/source',b'archiveneedle','text/plain',handling='public')
SearchIndex(c).add(extract(b'archiveneedle'),r['source_id'],r['revision_id'])
c.close()
"""
    proc=subprocess.run([sys.executable,'-B','-c',script,str(catalogue)],
                        cwd=ROOT/'modules/aegisarchive',capture_output=True,timeout=30)
    if proc.returncode:raise ValueError('synthetic_archive_fixture_failed')
    owner=w.module_owner('forge')
    plan=base/'plan.json'
    plan.write_text(json.dumps(owner.make_plan(base,[sys.executable,'-c','pass'])),encoding='utf-8')
    options = ({'portal_search_url':'https://portal.example.test/search?type=guide',
                'portal_query_param':'q'} if portal_fixture else {})
    return r8.make_server(data,['demo'],archive_catalogues=[str(catalogue)],
                          session='manual',queue=[str(plan)],**options)


def smoke(base):
    from playwright.sync_api import sync_playwright
    with fixture(base) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=shutil.which('chromium'),headless=True,chromium_sandbox=True)
                try:
                    page=browser.new_page();origin='http://'+server.host
                    page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
                    page.goto(origin+'/#'+server.token)
                    page.get_by_role('button',name='Search',exact=True).wait_for()
                    page.wait_for_function("!document.querySelector('[data-action=search]').disabled")
                    page.locator('#query').fill('water')
                    page.get_by_role('button',name='Grounded context').click()
                    page.get_by_role('heading',name='Water report').wait_for()
                    page.get_by_role('button',name='Graph explorer').click()
                    page.get_by_role('button',name='Load current graph').click()
                    page.get_by_role('button',name='document · Water report').wait_for()
                    page.get_by_role('button',name='Task recording').click()
                    page.get_by_role('button',name='Load session').click()
                    page.locator('#result').get_by_text('Revision: none',exact=True).wait_for()
                    page.locator('#case').fill('case1');page.locator('#task').fill('task1');page.locator('#label').fill('Review')
                    page.get_by_role('button',name='Record explicit event').click()
                    page.get_by_role('heading',name='Observation recorded').wait_for()
                    page.locator('#kind').select_option('task_complete')
                    page.get_by_role('button',name='Record explicit event').click()
                    page.get_by_role('heading',name='Observation recorded').wait_for()
                    page.get_by_role('button',name='Analyse selected session').click()
                    page.get_by_role('table',name='Observed tasks').wait_for()
                    page.get_by_role('button',name='Review queue').click()
                    page.get_by_role('button',name='Refresh review status').click()
                    page.get_by_role('table',name='Review steps').wait_for()
                    print('PASS: sandboxed parent console; synthetic data only')
                finally:browser.close()
        finally:server.shutdown();thread.join()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture-dir',type=Path)
    parser.add_argument('--portal-fixture',action='store_true',
                        help='Expose a fictional portal destination for blocked-navigation checks')
    args=parser.parse_args()
    if args.fixture_dir is not None:
        # Test transport is a private subprocess pipe; never emit the URL in CI logs.
        with fixture(args.fixture_dir,portal_fixture=args.portal_fixture) as server:
            print('http://'+server.host+'/#'+server.token,flush=True)
            server.serve_forever()
    else:
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as d:
            smoke(d)


if __name__=='__main__':main()
