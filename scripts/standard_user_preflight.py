"""Read-only standard-user readiness preflight. This is not native sandbox qualification."""
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('wb',ROOT/'workbench.py');w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
report={'platform':platform.system(),'platform_release':platform.release(),'architecture':platform.machine(),'python':platform.python_version(),'application':w.verify(),'tools':{name:bool(shutil.which(name)) for name in ('git','uv','codex','llama-cli','llama-server','chromium','r4pm','mailweft','dapane','kairo-ecs-cli')},'native_execution_qualified':False,'sandbox_qualified':False,'ui_qualified':False,'model_bundle_qualified':False}
if os.name=='nt':
    # /groups exposes group membership even if disabled in a filtered admin token.
    result=subprocess.run(['whoami','/groups','/fo','csv','/nh'],capture_output=True,timeout=15,check=False,text=True)
    sids=result.stdout if result.returncode==0 else '';admin_membership='S-1-5-32-544' in sids if sids else None
    report['admin_membership']=admin_membership;report['elevated_admin']=bool(ctypes.windll.shell32.IsUserAnAdmin());report['windows_standard_user']='candidate_non_admin' if admin_membership is False and not report['elevated_admin'] else 'not_established'
else:report['windows_standard_user']='not_run_non_windows'
print(json.dumps(report,indent=2))
sys.exit(0 if report['application']['ok'] else 2)
