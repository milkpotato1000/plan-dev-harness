"""Verify branch-local policy and a shared executable revision through real entry points."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import shared_runtime as runtime


class SharedRuntimeTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name).resolve()
        self.project=self.base/'sample'
        self.first=self.source('1.0.0')
        self.new=self.source('1.1.0')
        self.call(self.base,sys.executable,'-B',str(self.first/'scripts/bootstrap_workspace.py'),
                  '--target','new','--directory',str(self.base),'--name','sample','--personal-name','worker',
                  '--author-name','Fixture','--author-email','fixture@example.invalid',
                  '--confirm-path',str(self.project),'--apply','--connection','later')
        self.dev=self.project/'personal/worker/dev'

    def source(self, value):
        path=self.base/value
        for name in ('scripts','assets'):
            shutil.copytree(ROOT/name,path/name,ignore=shutil.ignore_patterns('__pycache__'))
        (path/'VERSION').write_text(value+'\n')
        # Exercise changed implementation bytes through a normal managed Git hook.
        guard=path/'assets/scripts/contract_guard.py'
        guard.write_text(guard.read_text().replace('def main():',
            "def main():\n    import os\n    if os.getenv('RUNTIME_TEST_HOOK'):\n        pathlib.Path(os.environ['RUNTIME_TEST_HOOK']).write_text("+repr(value)+")"))
        tool=path/'assets/scripts/role_connection.py'
        marker="""if __name__=='__main__' and sys.argv[1:]==['--fixture-hold']:
    import subprocess
    print('started',flush=True)
    sys.stdin.readline()
    print(subprocess.check_output([sys.executable,'-B','scripts/role_connection.py','--runtime-info'],text=True))
    sys.exit(0)
"""
        tool.write_text(tool.read_text().replace("if __name__=='__main__':",marker+"\nif __name__=='__main__':"))
        table={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (path/'assets/scripts').glob('*.py')}
        (path/'assets/runtime-manifest.json').write_text(json.dumps(table))
        return path

    def call(self,cwd,*cmd,env=None,ok=True):
        result=subprocess.run(cmd,cwd=cwd,capture_output=True,text=True,env=env)
        self.assertEqual(result.returncode==0,ok,result.stderr+result.stdout)
        return result.stdout

    def test_atomic_switch_pin_customizations_and_isolation(self):
        dirty=self.dev/'draft.md';dirty.write_text('user draft')
        cfg=self.dev/'.harness/policy.json'
        policy=cfg.read_bytes()
        repo,store=runtime.locate(self.dev)
        prior=(store/'active.json').read_bytes()
        with patch.object(runtime,'write',side_effect=OSError('fixture disk unavailable')):
            with self.assertRaises(OSError):
                runtime.configure(self.dev,self.new)
        self.assertEqual(prior,(store/'active.json').read_bytes())
        hold=subprocess.Popen([sys.executable,'-B','scripts/role_connection.py','--fixture-hold'],
                              cwd=self.dev,text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        try:
            self.assertEqual(hold.stdout.readline().strip(),'started')
            with ThreadPoolExecutor(max_workers=2) as pool:
                states=list(pool.map(lambda _:runtime.configure(self.dev,self.new), range(2)))
            self.assertEqual(states[0]['active'],states[1]['active'])
            tail,_=hold.communicate('\n',timeout=15)
            self.assertEqual(json.loads(tail)['version'],'1.0.0')
        finally:
            if hold.poll() is None:
                hold.kill()
                hold.wait()
        runtime.configure(self.dev,self.first)
        current=json.loads(self.call(self.dev,'git','harness','doctor'))
        self.assertEqual(current['version'],'1.1.0')
        self.assertEqual(current['installation_version'],'1.0.0')
        queue=json.loads(self.call(self.dev,'git','harness','work_queue','--owner','all','--json'))
        self.assertEqual(queue['branch'],'personal/worker/dev')
        self.assertEqual(queue['owner'],'all')
        hook_trace=self.base/'actual-hook'
        self.call(self.dev,'git','commit','--allow-empty','-m','Fixture hook execution',
                  env=dict(os.environ,RUNTIME_TEST_HOOK=str(hook_trace)))
        self.assertEqual(hook_trace.read_text(),'1.1.0')
        self.assertEqual(dirty.read_text(),'user draft')
        self.assertEqual(cfg.read_bytes(),policy)
        clone=self.base/'other'
        self.call(self.base,'git','clone','-q',str(self.project),str(clone))
        self.assertFalse(runtime.locate(clone)[1].exists())
        guard=self.dev/'scripts/contract_guard.py'
        guard.write_text(guard.read_text()+'\n# custom verification\n')
        self.call(self.dev,'git','harness','contract_guard','check',ok=False)
        self.assertIn('custom verification',guard.read_text())
        snapshot=Path(current['runtime'])/'scripts/role_connection.py'
        snapshot.write_text('raise RuntimeError("tampered")')
        self.call(self.dev,'git','harness','doctor',ok=False)

    def test_selected_plain_clone_and_split_root(self):
        plain=self.base/'plain'
        self.call(self.base,'git','init','-b','main',str(plain))
        self.call(plain,'git','-c','user.name=Fixture','-c','user.email=test@example.invalid','commit','--allow-empty','-m','base')
        self.call(self.base,sys.executable,'-B',str(self.first/'scripts/bootstrap_workspace.py'),
                  '--target','current','--directory',str(plain),'--confirm-path',str(plain),'--apply')
        self.assertEqual(json.loads(self.call(plain,'git','harness','doctor'))['version'],'1.0.0')
        self.assertEqual(self.call(plain,'git','status','--porcelain'),'')
        self.assertFalse((plain/'.harness').exists())
        self.call(self.base,sys.executable,'-B',str(self.first/'scripts/bootstrap_workspace.py'),'--parent',str(self.base),
                  '--name','split','--author-name','Fixture','--author-email','fixture@example.invalid','--apply')
        split=self.base/'split'
        self.assertEqual(json.loads(self.call(split,'./harness','doctor'))['version'],'1.0.0')
        runtime.configure(split,self.new)
        self.assertEqual(json.loads(self.call(split,'./harness','doctor'))['version'],'1.1.0')

    def test_previous_split_install_one_time_compatibility(self):
        import io
        import tarfile
        old=self.base/'previous-source';old.mkdir()
        previous='807f63160a4f0a7251f75945a2f42cc88ac57fb8'
        archive=subprocess.check_output(['git','archive',previous,'VERSION','assets','scripts'],cwd=ROOT)
        with tarfile.open(fileobj=io.BytesIO(archive)) as files:
            for entry in files:
                if entry.isfile():
                    path=old/entry.name
                    path.parent.mkdir(parents=True,exist_ok=True)
                    path.write_bytes(files.extractfile(entry).read())
                    path.chmod(entry.mode)
        self.call(self.base,sys.executable,'-B',str(old/'scripts/bootstrap_workspace.py'),'--parent',str(self.base),
                  '--name','legacy','--author-name','Fixture','--author-email','fixture@example.invalid','--apply')
        split=self.base/'legacy'
        dev=split/'legacy_dev'
        (dev/'.githooks/post-commit').write_text('#!/bin/sh\nprintf preserved > "$CUSTOM_TRACE"\n')
        before=self.call(dev,'git','status','--porcelain')
        runtime.configure(split,self.new)
        legacy=json.loads(self.call(split,'./harness','doctor'))
        self.assertEqual(legacy['version'],'1.1.0')
        self.assertIn('contract_guard.py',legacy['legacy_direct_commands'])
        self.assertEqual(self.call(dev,'git','status','--porcelain'),before)
        trace=self.base/'guard';custom=self.base/'custom'
        self.call(dev,'git','commit','--allow-empty','-m','Migrated hooks',
                  env=dict(os.environ,RUNTIME_TEST_HOOK=str(trace),CUSTOM_TRACE=str(custom)))
        self.assertEqual(trace.read_text(),'1.1.0')
        self.assertEqual(custom.read_text(),'preserved')
