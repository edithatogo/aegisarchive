"""Synthetic local console browser smoke. Requires an installed sandbox-capable Chromium."""
import importlib.util
from pathlib import Path
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('r8',ROOT/'extensions.py');r8=importlib.util.module_from_spec(spec);spec.loader.exec_module(r8)
with tempfile.TemporaryDirectory() as d:
    data=Path(d)/'data';w=r8.w;c=w.module_owner('knowledge').Collection(data,'demo',w.archive_root())
    batch={'schema_version':1,'source':'fixture','observed_at':'2026-01-01T00:00:00Z','cursor_before':None,'cursor_after':None,'records':[{'id':'sample','kind':'file','uri':'urn:example:sample','title':'Water report','text':'Water use was observed.'}],'tombstones':[]};batch['batch_id']=w.canonical_hash(batch)
    try:c.ingest(batch)
    finally:c.close()
    with r8.make_server(data,['demo'],session='manual') as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=shutil.which('chromium'),headless=True,chromium_sandbox=True)
                try:
                    page=browser.new_page();origin='http://'+server.host
                    page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
                    page.goto(origin+'/#'+server.token);page.wait_for_function("document.querySelector('#status').textContent.includes('demo')")
                    page.locator('#query').fill('water');page.get_by_role('button',name='Grounded context').click();page.get_by_role('heading',name='Water report').wait_for()
                    page.get_by_role('button',name='Graph explorer').click();page.get_by_role('button',name='Load current graph').click();page.get_by_role('button',name='document · Water report').wait_for()
                    page.get_by_role('button',name='Task recording').click();page.get_by_role('button',name='Load session').click();page.locator('#result').get_by_text('"revision": "none"',exact=False).wait_for()
                    page.locator('#case').fill('case1');page.locator('#task').fill('task1');page.locator('#label').fill('Review');page.get_by_role('button',name='Record explicit event').click();page.locator('#result').get_by_text('"status": "recorded"',exact=False).wait_for()
                    page.locator('#kind').select_option('task_complete');page.get_by_role('button',name='Record explicit event').click()
                    page.wait_for_function("document.querySelector('#message').textContent === ''")
                    assert r8.w.module_owner('motion').session_health(data,'manual')['revisions']==2
                    page.get_by_role('button',name='Review queue').click();page.get_by_role('button',name='Refresh review status').click();page.locator('#result').get_by_text('[]',exact=True).wait_for()
                    print('PASS: browser search, graph explorer, two manual revisions, queue; sandbox requested; loopback only')
                finally:browser.close()
        finally:server.shutdown();thread.join()
