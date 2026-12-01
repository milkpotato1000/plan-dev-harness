"""Run the selected-target and first-session interfaces from delivered skill layouts."""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SetupTargetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def invoke(self, *args, ok=True):
        p = subprocess.run(args, cwd=self.root, stdin=subprocess.DEVNULL, text=True, capture_output=True)
        self.assertEqual(p.returncode == 0, ok, p.stdout + p.stderr)
        return p.stdout + p.stderr

    def test_both_deliveries_and_host_actions(self):
        self.invoke(sys.executable, '-B', str(ROOT/'scripts/install_skill.py'), '--agent','codex',
                    '--skills-dir', str(self.root/'skills'), '--apply')
        targets = [(self.root/'skills/plan-dev-harness', 'current'),
                   (ROOT/'plugins/plan-dev-harness/skills/plan-dev-harness','new')]
        for skill, mode in targets:
            root = self.root / mode
            project = root / 'atlas'
            root.mkdir()
            if mode == 'current':
                project.mkdir()
            call = [sys.executable,'-B',str(skill/'scripts/bootstrap_workspace.py')]
            args = ['--target',mode,'--directory',str(root if mode=='new' else project),
                    '--personal-name','mina','--author-name','Fixture','--author-email','fixture@example.invalid']
            if mode=='new':
                self.invoke(*call,*args,ok=False)
                args.extend(['--name','atlas'])
            self.invoke(*call,*args)
            self.assertFalse((project/'personal').exists())
            self.invoke(*call,*args,'--apply','--confirm-path',str(root),ok=False)
            result = self.invoke(*call,*args,'--apply','--confirm-path',str(project))
            paths = {role:str(project/'personal/mina'/role) for role in ('plan','dev')}
            self.assertIn(paths['dev'],result)
            self.assertIn('첫 plan',result)
            self.assertEqual(self.invoke('git','-C',paths['dev'],'branch','--show-current').strip(),'personal/mina/dev')
            self.assertIn('KEEP', self.invoke(*call,'--target','current','--directory',str(project),
                                             '--confirm-path',str(project),'--apply'))
            if mode=='new':
                self.invoke(*call,*args,ok=False)
            guide = [sys.executable,'-B',str(skill/'scripts/first_session.py'),'--plan',paths['plan'],
                     '--dev',paths['dev'],'--plan-branch','personal/mina/plan','--dev-branch','personal/mina/dev',
                     '--host','codex','--create-requested','--verified-dev-project',paths['dev']]
            manual=json.loads(self.invoke(*guide))
            self.assertEqual(manual['actions'],dict(plan='handoff-planning-context', dev='manual-verify-before-start'))
            obs=self.root/'host.json'
            for existing, action in [(False,'create-one-dev-and-verify'),(True,'reuse-verified-dev')]:
                sessions=[dict(sessionId=r,cwd=p,status='idle') for r,p in paths.items() if r=='plan' or existing]
                obs.write_text(json.dumps(dict(source='codex_app_tools',host='codex',complete=True,
                    worktrees=paths,observed_at=datetime.now(timezone.utc).isoformat(),sessions=sessions)))
                answer=json.loads(self.invoke(*guide,'--verified-plan-context',paths['plan'],'--host-observation',str(obs)))
                self.assertEqual(answer['actions'],dict(plan='continue-current-plan',dev=action))

    def test_workspace_monorepo_and_cancel(self):
        call=[sys.executable,'-B',str(ROOT/'scripts/bootstrap_workspace.py')]
        for name in ('one','two'):
            self.invoke('git','init',str(self.root/name))
        result=self.invoke(*call,'--target','inspect','--directory',str(self.root))
        self.assertIn('one, two',result)
        self.invoke(*call,'--target','current','--directory',str(self.root),'--personal-name','mina','--apply',ok=False)
        self.invoke(*call,'--target','cancel','--apply')
        self.assertEqual(sorted(x.name for x in self.root.iterdir()),['one','two'])
        repo=self.root/'one'
        for name in ('a','b'):
            (repo/name).mkdir()
        self.assertNotIn('Workspace candidates',self.invoke(*call,'--target','inspect','--directory',str(repo)))
        result=self.invoke(*call,'--target','current','--directory',str(repo/'a'),ok=False)
        self.assertIn(str(repo),result)
        self.assertFalse((repo/'a/.git').exists())
        self.invoke(*call,'--target','new','--directory',str(repo),'--name','x','--personal-name','m',ok=False)
        self.assertFalse((repo/'x').exists())

        sub = repo/'vendor'
        self.invoke('git','init',str(sub))
        self.invoke('git','-C',str(sub),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid',
                    'commit','--allow-empty','-m','fixture')
        self.invoke('git','-C',str(repo),'add','vendor')
        self.assertNotIn('Workspace candidates',self.invoke(*call,'--target','inspect','--directory',str(repo)))
        self.assertIn('no commit',self.invoke(*call,'--target','current','--directory',str(repo),ok=False))
        before=self.invoke('git','-C',str(repo),'status','--porcelain')
        result=self.invoke(*call,'--target','current','--directory',str(self.root),'--apply',
                           '--confirm-path',str(self.root),'--personal-name','mina','--author-name','Fixture',
                           '--author-email','fixture@example.invalid')
        self.assertIn(str(self.root/'personal/mina/plan'),result)
        self.assertEqual(before,self.invoke('git','-C',str(repo),'status','--porcelain'))
