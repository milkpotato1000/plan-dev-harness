"""Exercise opt-in using installed commands, two independent clones and a bare remote."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]


class PersonalWorkspaceTests(unittest.TestCase):
    def run_at(self, cwd, *args, ok=True, env=None):
        result = subprocess.run(args, cwd=cwd, env=dict(self.env, **(env or {})), stdin=subprocess.DEVNULL,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def install(self, source, *options):
        return self.run_at(self.a, sys.executable, str(source/'scripts/install_harness.py'),
                           '--repo', str(self.a), '--protect', 'specs', '--agent', 'both', *options)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
                        GIT_AUTHOR_NAME='Test', GIT_COMMITTER_NAME='Test', GIT_AUTHOR_EMAIL='a@example.invalid',
                        GIT_COMMITTER_EMAIL='a@example.invalid', PYTHONDONTWRITEBYTECODE='1')
        self.a, self.b, self.remote = [self.root/n for n in ('owner', 'member', 'team.git')]
        self.run_at(self.root, 'git', 'init', '--bare', '-b', 'dev', str(self.remote))
        self.run_at(self.root, 'git', 'clone', str(self.remote), str(self.a))
        self.run_at(self.a, 'git', 'switch', '--orphan', 'plan')

    def seed(self):
        self.install(BASE, '--apply')
        self.run_at(self.a, 'git', 'config', '--local', 'core.hooksPath', '.githooks')
        card = self.a/'docs/planning/plans/P001.md'
        card.write_text((card.parent/'_TEMPLATE.md').read_text().replace('> 준비: 초안', '> 준비: 준비 완료')
                        .replace('> 승인 근거: 미확정','> 승인 근거: Owner approval'))
        self.run_at(self.a,'git','add','.')
        self.run_at(self.a,'git','-c','core.hooksPath=/dev/null','commit','-m','Install and prepare owner P001')
        self.run_at(self.a,'git','config','harness.personalPushReference','owner only')
        dev = self.root/'owner-dev'
        self.run_at(self.a,'git','worktree','add','-b','dev',str(dev))
        sha=self.run_at(self.a,'git','rev-parse','HEAD').strip()
        self.run_at(dev,sys.executable,'-B','scripts/contract_guard.py','adopt',sha,'--review-reference','Owner test')
        self.run_at(dev,'git','add','.harness')
        self.run_at(dev,'git','commit','-m','Owner adoption')
        self.run_at(self.a,'git','push','origin','plan','dev')
        self.run_at(self.root,'git','clone',str(self.remote),str(self.b))
        return dev

    def setup_pair(self, *args, ok=True, env=None):
        return self.run_at(self.b,sys.executable,'-B','scripts/personal_workspace.py','--repo',str(self.b),
                           *args,ok=ok,env=env)

    def queue(self, root):
        return json.loads(self.run_at(root,sys.executable,'-B','scripts/work_queue.py','--owner','all','--json'))

    def test_independent_pair_and_team_workflow(self):
        dev_a = self.seed()
        refs = self.run_at(self.b,'git','ls-remote','origin')
        self.assertEqual(self.queue(self.b)['tasks'],[])
        protection=self.remote/'hooks/update'
        protection.write_text('#!/bin/sh\n[ "$1" != refs/heads/dev ]\n')
        protection.chmod(0o755)
        self.run_at(self.b,'git','switch','-c','feature/docs')
        (self.b/'team.txt').write_text('Team feature\n')
        self.run_at(self.b,'git','add','team.txt')
        self.run_at(self.b,'git','commit','-m','Team change')
        self.run_at(self.b,'git','push','origin','feature/docs')
        self.assertIn('hook declined',self.run_at(self.b,'git','push','origin','HEAD:dev',ok=False))
        self.assertEqual(self.run_at(self.b,'git','diff','--name-only','origin/dev...feature/docs').strip(),'team.txt')
        self.assertIn('--personal-name',self.setup_pair(ok=False))
        args=['--personal-name','mina']
        self.assertIn('personal/mina/plan',self.setup_pair(*args))
        import pty
        master, slave = pty.openpty()
        try:
            with subprocess.Popen([sys.executable,'-B','scripts/personal_workspace.py','--repo',str(self.b)],
                                  cwd=self.b,env=self.env,stdin=slave,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as child:
                os.write(master,b'mina\n')
                preview,error=child.communicate(timeout=20)
                self.assertEqual(child.returncode,0,error)
                self.assertEqual(preview.decode().count('개인 브랜치에 사용할 이름'),1)
                self.assertIn('personal/mina/dev',preview.decode())
        finally:
            os.close(master)
            os.close(slave)
        folder=self.root/'personal/mina'
        self.assertFalse(folder.exists())
        self.run_at(self.b,sys.executable,'-B',str(BASE/'scripts/bootstrap_workspace.py'),
                    '--target','current','--directory',str(self.b),'--confirm-path',str(self.b),*args,'--apply')
        plan,dev=folder/'plan',folder/'dev'
        self.assertEqual(self.setup_pair().count('KEEP'),2)
        self.assertEqual(self.queue(dev)['tasks'],[])
        self.assertEqual(self.queue(dev_a)['next']['dev'],'P001')
        self.assertEqual(self.run_at(self.b,'git','config','--get','core.hooksPath',ok=False),'')
        self.assertEqual(self.run_at(plan,'git','config','--worktree','--get','core.hooksPath').strip(),'.githooks')
        self.assertFalse((plan/'docs/planning/plans/P001.md').exists())
        card='docs/planning/plans/P001.md'
        (plan/card).write_text((self.a/card).read_text().replace('Owner approval','Mina approval'))
        self.run_at(plan,'git','add',card)
        self.run_at(plan,'git','commit','-m','Prepare independent P001')
        sha=self.run_at(plan,'git','rev-parse','HEAD').strip()
        self.run_at(dev,'git','merge','--no-commit',sha)
        self.run_at(dev,sys.executable,'-B','scripts/contract_guard.py','adopt',sha,'--review-reference','Mina approval')
        self.run_at(dev,'git','add','.harness/adopted-plan.json')
        self.run_at(dev,'git','commit','-m','Adopt personal P001')
        self.assertEqual(self.queue(dev)['next']['dev'],'P001')
        self.run_at(plan,sys.executable,'-B','scripts/configure_sessions.py','--plan',str(plan),'--dev',str(dev_a),
                    '--role-reference','Mina session',ok=False)
        self.run_at(plan,sys.executable,'-B','scripts/configure_sessions.py','--plan',str(plan),'--dev',str(dev),
                    '--role-reference','Mina session','--host','claude','--apply')
        for source, target, checkout in [('plan','dev',plan),('dev','plan',dev)]:
            self.run_at(checkout,sys.executable,'-B','scripts/workflow_control.py','handoff','--kind','WORK_READY',
                        '--target-role',target,'--commit',sha,'--document',card,'--summary','Mina P001',
                        '--next-action','Review exact SHA')
            event=next((checkout/'docs/progress/handoffs'/source).glob('*.json')).relative_to(checkout)
            self.run_at(checkout,'git','add',str(event))
            self.run_at(checkout,'git','commit','-m','Record personal handoff')
            failure=self.run_at(checkout,sys.executable,'-B','scripts/session_handoff.py','--repo',str(checkout),
                                '--event',str(event),'--host','codex','--authority-reference','owner only',ok=False)
            self.assertIn('clone-local directional grant',failure)
        self.assertEqual(self.queue(dev_a)['handoffs'],[])
        self.run_at(dev,sys.executable,'-B','scripts/workflow_control.py','pause','--scope','role','--request','Mina stop')
        question=self.root/'question'; question.write_text('Which format?')
        self.run_at(dev,sys.executable,'-B','scripts/workflow_control.py','decision','--task','P001','--question-file',str(question))
        self.assertIsNone(self.queue(dev)['next']['dev'])
        self.assertEqual(len(self.queue(dev)['pending_decisions']),1)
        self.assertEqual(self.queue(dev_a)['paused_sessions'],[])
        self.assertEqual(self.queue(dev_a)['pending_decisions'],[])
        self.run_at(plan,'git','push','origin','HEAD',ok=False)
        self.assertEqual(self.run_at(plan,'git','config','--local','--get','harness.personalPushReference',ok=False),'')
        self.assertEqual(self.run_at(self.b,'git','ls-remote','origin').split('refs/heads/dev')[0],
                         refs.split('refs/heads/dev')[0])
        self.run_at(self.a,sys.executable,'-B','scripts/workflow_control.py','pause','--scope','all','--request','Team stop')
        self.run_at(self.a,'git','add','docs/progress')
        self.run_at(self.a,'git','commit','-m','Team stop')
        self.run_at(self.a,'git','push','origin','plan')
        self.run_at(self.b,'git','fetch','origin')
        self.assertTrue(any(item['scope']=='all' for item in self.queue(plan)['paused_sessions']))

    def test_collisions_and_rollback(self):
        self.seed()
        args=['--personal-name','mina']
        self.setup_pair('--personal-name','../mina',ok=False)
        self.setup_pair(*args,'--dev-branch','PLAN',ok=False)
        self.run_at(self.a,'git','push','origin','plan:refs/heads/team/occupied')
        self.setup_pair(*args,'--plan-branch','team/occupied',ok=False)
        (self.b/'existing').write_text('local')
        self.setup_pair(*args,ok=False)
        (self.b/'existing').unlink()
        link=self.root/'linked';link.symlink_to(self.root,target_is_directory=True)
        self.setup_pair(*args,'--workspace',str(link),ok=False)
        self.run_at(self.b,'git','config','core.hooksPath','custom')
        self.setup_pair(*args,ok=False)
        self.run_at(self.b,'git','config','--unset','core.hooksPath')
        before=self.run_at(self.b,'git','show-ref')
        self.setup_pair(*args,'--apply',env={'GIT_AUTHOR_DATE':'invalid date'},ok=False)
        self.assertEqual(self.run_at(self.b,'git','show-ref'),before)
        self.assertFalse((self.root/'personal').exists())
        self.setup_pair(*args,'--plan-branch','mina/design','--dev-branch','mina/build','--apply')
        self.assertIn('mina/design',self.setup_pair())

    def test_installed_terminal_guidance(self):
        import datetime
        import shlex
        self.seed()
        workspace = self.root / "space ' and $shell"
        workspace.mkdir()
        output = self.setup_pair('--personal-name','mina','--workspace',str(workspace),'--apply',
                                 env={'CLAUDECODE':'','CODEX_THREAD_ID':''})
        paths = {role:str(workspace/'personal/mina'/role) for role in ('plan','dev')}
        self.assertIn('cd '+shlex.quote(paths['dev'])+' && codex',output)
        self.assertIn('cd '+shlex.quote(paths['dev'])+' && claude',output)
        self.assertIn('세션 확인 불가',output)
        export=self.root/'inventory.json'
        def inspect(roles, host='codex', stale=False, wrong_pair=False):
            observed=datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(seconds=100 if stale else 0)
            rows=[dict(sessionId='fixture-'+str(index),cwd=paths[role],status='idle') for index,role in enumerate(roles)]
            scope=paths if not wrong_pair else dict(paths,plan=str(self.a))
            export.write_text(json.dumps(dict(host=host,source={'codex':'codex_app_tools','claude':'claude_native_tools'}[host],
                observed_at=observed.isoformat(),sessions=rows,complete=True,worktrees=scope)))
            return self.setup_pair('--host',host,'--host-observation',str(export))
        for host in ('claude','codex'):
            for opened in [[],['plan'],['dev'],['dev','plan']]:
                output=inspect(opened,host)
                for role in paths:
                    command='cd '+shlex.quote(paths[role])+' && '+host
                    self.assertEqual(command in output, role not in opened)
                self.assertEqual(output.count('세션이 없습니다'),2-len(opened))
        self.assertIn('세션 확인 불가',inspect([],stale=True))
        self.assertIn('세션 확인 불가',inspect([],wrong_pair=True))
        output=inspect(['dev','dev'])
        self.assertIn('writer 충돌',output)
        self.assertNotIn('cd '+shlex.quote(paths['dev']),output)
        dev=Path(paths['dev'])
        self.run_at(dev,sys.executable,'-B','scripts/workflow_control.py','pause','--scope','role','--request','Existing stop')
        before=self.run_at(dev,'git','status','--porcelain')
        output=inspect([])
        self.assertIn('dev · 사용자 중지',output)
        self.assertNotIn('cd '+shlex.quote(paths['dev']),output)
        self.assertEqual(before,self.run_at(dev,'git','status','--porcelain'))

    def test_legacy_upgrade(self):
        old=self.root/'old';old.mkdir()
        raw=subprocess.check_output(['git','archive','cb5b529d082c204325b0222f02c5b24a1cf5f275'],cwd=BASE)
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            archive.extractall(old)
        options=['--plan-branch','design','--dev-branch','build']
        self.run_at(self.a,'git','switch','--orphan','design')
        self.install(old,*options,'--apply')
        self.run_at(self.a,'git','config','core.hooksPath','.githooks')
        (self.a/'my-work').write_text('preserved')
        self.run_at(self.a,'git','add','.')
        self.run_at(self.a,'git','-c','core.hooksPath=/dev/null','commit','-m','Old install')
        self.run_at(self.a,'git','worktree','add','-b','build',str(self.root/'legacy-dev'))
        before=(self.a/'.harness/installation.json').read_bytes()
        self.install(BASE,*options,'--upgrade')
        self.assertEqual((self.a/'.harness/installation.json').read_bytes(),before)
        self.install(BASE,*options,'--upgrade','--apply')
        self.assertNotIn('UPDATE ', self.install(BASE,*options,'--upgrade','--apply'))
        self.run_at(self.a,'git','add','.')
        self.run_at(self.a,'git','commit','-m','Reviewed upgrade')
        self.b=self.a
        result=self.setup_pair('--personal-name','owner','--connect-existing','--apply')
        self.assertIn('legacy-dev',result)
        self.assertIn('build',self.setup_pair())
        self.assertEqual((self.a/'my-work').read_text(),'preserved')
