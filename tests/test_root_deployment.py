"""Selective deployment against an isolated bare remote; never contact a real role session."""
import json
import datetime
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
CARD='docs/planning/plans/P001.md'


class RootDeploymentTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve()
        self.root=self.base/'product'
        self.env=dict(os.environ,GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1',
                      GIT_AUTHOR_NAME='Fixture',GIT_AUTHOR_EMAIL='test@example.invalid',
                      GIT_COMMITTER_NAME='Fixture',GIT_COMMITTER_EMAIL='test@example.invalid',
                      PYTHONDONTWRITEBYTECODE='1')
        self.cmd(self.base,sys.executable,'-B',str(ROOT/'scripts/bootstrap_workspace.py'),'--target','new',
                 '--directory',str(self.base),'--name','product','--personal-name','mina','--confirm-path',str(self.root),
                 '--plan-to-dev','allow','--apply')
        self.plan,self.dev=(self.root/'personal/mina'/r for r in ('plan','dev'))
        self.remote=self.base/'remote.git'
        self.git(self.base,'init','--bare','-b','main',str(self.remote))
        self.git(self.root,'remote','add','origin',str(self.remote))
        self.git(self.root,'push','-u','origin','main')
        self.baseline=self.git(self.root,'rev-parse','HEAD')

    def cmd(self,cwd,*args,ok=True):
        r=subprocess.run(args,cwd=cwd,env=self.env,text=True,capture_output=True,timeout=90)
        self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr)
        return (r.stdout+r.stderr).strip()

    def git(self,cwd,*args):
        return self.cmd(cwd,'git',*args)

    def commit(self,repo,message,*paths):
        self.git(repo,'add','--',*paths)
        self.git(repo,'commit','-qm',message)
        return self.git(repo,'rev-parse','HEAD')

    def seed(self, mixed=False, missing=False):
        template=(self.plan/'docs/planning/plans/_TEMPLATE.md').read_text()
        adopted=template.replace('> 준비: 초안','> 준비: 준비 완료').replace('> 승인 근거: 미확정','> 승인 근거: reviewed fixture')
        if missing:
            adopted=adopted.replace('> 선행: 없음','> 선행: P002')
        (self.plan/CARD).write_text(adopted)
        (self.plan/'docs/planning/adopted.md').write_text('reviewed details\n')
        other='docs/planning/plans/P002.md'
        (self.plan/other).write_text(template.replace('P001','P002').replace('> 준비: 초안','> 준비: 준비 완료').replace('> 승인 근거: 미확정','> 승인 근거: fixture'))
        self.adopted=self.commit(self.plan,'Prepare reviewed scope',CARD,other,'docs/planning/adopted.md')
        self.git(self.dev,'merge','--no-commit',self.adopted)
        self.cmd(self.dev,sys.executable,'-B','scripts/contract_guard.py','adopt',self.adopted,'--review-reference',CARD)
        self.commit(self.dev,'Adopt exact plan','.harness/adopted-plan.json')
        if mixed:
            (self.dev/'product.txt').write_text('unrelated P002 text\n')
            self.commit(self.dev,'Unrelated change','product.txt')
        text='unrelated P002 text\n' if mixed else ''
        (self.dev/'product.txt').write_text(text+'complete P001\n')
        impl=self.commit(self.dev,'Implement chosen P\n\nHarness-P: P001','product.txt')
        proof='docs/verification/P001.txt'
        (self.dev/proof).parent.mkdir(exist_ok=True,parents=True)
        (self.dev/proof).write_text('fixture check passed\n')
        s=adopted.replace('> 실행: 미착수','> 실행: 완료').replace('- [ ] C','- [x] C')
        (self.dev/CARD).write_text(s.replace('<!-- EXECUTION:END -->',''.join(
            f'- 2026-12-01T00:00:00Z | C{i} | PASS | {proof} | Verified\n' for i in range(1,4))+'<!-- EXECUTION:END -->'))
        done=self.commit(self.dev,'Record completion',CARD,proof)
        self.record=dict(adopted=self.adopted,completion=done,planning_files=['docs/planning/adopted.md'],
                         implementation=[json.loads(self.cmd(self.root,sys.executable,'-B','scripts/deploy_completed.py','--describe',impl))])
        path=self.plan/'docs/planning/deployments/P001.json'
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(self.record))
        (self.plan/'docs/planning/adopted.md').write_text('future unreleased details\n')
        draft='docs/planning/plans/P003.md'
        (self.plan/draft).write_text(template.replace('P001','P003'))
        self.commit(self.plan,'Review exact changes while preparing following plan',str(path),'docs/planning/adopted.md',draft)
        (self.dev/'product.txt').write_text('uncommitted work\n')
        (self.plan/'pending.md').write_text('local draft\n')

    def publish(self,ok=True,check=None):
        return self.cmd(self.root,sys.executable,'-B','scripts/deploy_completed.py','--publish','--verify',
                        sys.executable,'-c',check or "from pathlib import Path; assert Path('product.txt').read_text()=='complete P001\\n'",ok=ok)

    def test_exact_tree_and_repeat(self):
        self.seed()
        self.publish()
        tip=self.git(self.remote,'rev-parse','main')
        self.assertEqual(self.git(self.root,'rev-parse','HEAD'),tip)
        changed=set(self.git(self.remote,'diff','--name-only',self.baseline,tip).splitlines())
        self.assertEqual(changed,{CARD,'docs/planning/adopted.md','product.txt','.harness/deployed/P001.json'})
        self.assertEqual(self.git(self.remote,'show','main:'+CARD),self.git(self.plan,'show',self.adopted+':'+CARD))
        self.assertEqual(self.git(self.remote,'show','main:docs/planning/adopted.md'),'reviewed details')
        self.assertEqual(self.git(self.remote,'show','main:product.txt'),'complete P001')
        self.assertEqual(json.loads(self.git(self.remote,'show','main:.harness/deployed/P001.json')),self.record)
        self.assertIn('Nothing to deploy',self.publish())
        self.assertEqual(self.git(self.remote,'rev-parse','main'),tip)
        self.assertEqual(self.git(self.remote,'for-each-ref','--format=%(refname)','refs/heads'),'refs/heads/main')
        self.assertEqual((self.dev/'product.txt').read_text(),'uncommitted work\n')
        self.assertTrue((self.plan/'pending.md').exists())

    def test_mixed_file(self):
        self.seed(mixed=True)
        self.assertIn('Mixed or missing',self.publish(ok=False))
        self.assertEqual(self.git(self.remote,'rev-parse','main'),self.baseline)

    def test_missing_dependency(self):
        self.seed(missing=True)
        self.assertIn('dependency',self.publish(ok=False))

    def test_rejection_and_partial_reconciliation(self):
        self.seed()
        hooks=self.remote/'hooks'
        reject=hooks/'pre-receive'
        reject.write_text('#!/bin/sh\nexit 1\n')
        reject.chmod(0o755)
        self.assertIn('declined',self.publish(ok=False))
        self.assertEqual(self.git(self.remote,'rev-parse','main'),self.baseline)
        reject.unlink()
        post=hooks/'post-receive'
        dirty=self.root/'local-work.txt'
        post.write_text('#!/bin/sh\necho local > '+shlex.quote(str(dirty))+'\n')
        post.chmod(0o755)
        self.assertIn('dirty',self.publish(ok=False))
        tip=self.git(self.remote,'rev-parse','main')
        self.assertNotEqual(tip,self.baseline)
        self.assertTrue(dirty.exists())
        self.assertEqual(self.git(self.root,'rev-parse','HEAD'),self.baseline)
        dirty.rename(self.base/'saved-local-work.txt')
        self.assertIn('Already published',self.publish())
        self.assertEqual(self.git(self.root,'rev-parse','HEAD'),tip)

    def test_remote_race_and_stop(self):
        self.seed()
        peer=self.base/'peer'
        self.git(self.base,'clone','-q',str(self.remote),str(peer))
        self.git(peer,'commit','--allow-empty','-m','Concurrent release')
        check="import subprocess; subprocess.run(['git','-C',"+repr(str(peer))+",'push','origin','main'],check=True)"
        self.assertIn('inputs changed',self.publish(ok=False,check=check))
        self.assertEqual(self.git(self.remote,'rev-parse','main'),self.git(peer,'rev-parse','HEAD'))
        self.assertEqual(self.git(self.root,'rev-parse','HEAD'),self.baseline)
        self.cmd(self.dev,sys.executable,'-B','scripts/workflow_control.py','pause','--scope','role','--request','Fixture pause')
        self.assertIn('Stop/OPEN',self.publish(ok=False))
        status=json.loads(self.cmd(self.plan,sys.executable,'-B','scripts/handoff_grant.py','status'))
        self.assertEqual(status['choice'],'allow')

    def test_split_layout_and_session_proof(self):
        parent=self.base/'split'
        parent.mkdir()
        self.cmd(parent,sys.executable,'-B',str(ROOT/'scripts/bootstrap_workspace.py'),'--parent',str(parent),
                 '--name','legacy','--plan-branch','design','--dev-branch','build','--release-branch','stable','--apply')
        container=parent/'legacy'
        plan,dev=(container/('legacy_'+r) for r in ('plan','dev'))
        (dev/'draft.txt').write_text('staged local work')
        self.git(dev,'add','draft.txt')
        cli=[sys.executable,'-B',str(ROOT/'scripts/project_root.py'),'dev','--root',str(container)]
        info=json.loads(self.cmd(container,*cli))
        self.assertEqual((info['branch'],info['worktree']),('build',str(dev)))
        obs=self.base/'official-fixture.json'
        def observation(identity):
            obs.write_text(json.dumps(dict(host='claude',source='claude_native_tools',complete=True,
                observed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),current_session_id=identity,
                worktrees={'plan':str(plan),'dev':str(dev)},
                sessions=[dict(sessionId=r,cwd=str(w),status='idle') for r,w in [('p',plan),('d',dev)]])))
        opts=['--host','claude','--host-observation',str(obs),'--verify-session']
        observation('d')
        self.assertIn('Verified dev',self.cmd(dev,*cli,*opts))
        observation('p')
        self.cmd(dev,*cli,*opts,ok=False)
        self.cmd(container,*cli,*opts,ok=False)
        self.assertEqual(self.git(dev,'diff','--cached','--name-only'),'draft.txt')

    def test_split_project_without_release_checkout(self):
        self.seed()
        # Switch only the fixture release checkout away before simulating a plan-primary layout.
        self.git(self.root,'switch','-c','fixture-maintenance')
        container=self.root/'personal/mina'
        cli=[sys.executable,'-B',str(ROOT/'scripts/project_root.py'),'plan','--root',str(container)]
        self.assertIsNone(json.loads(self.cmd(container,*cli))['main'])
        self.cmd(container,sys.executable,'-B',str(ROOT/'scripts/deploy_completed.py'),'--root',str(container),
                 '--publish','--verify',sys.executable,'-c',"from pathlib import Path; assert Path('product.txt').exists()")
        self.assertEqual(self.git(self.root,'branch','--show-current'),'fixture-maintenance')
        self.assertEqual(self.git(self.root,'rev-parse','main'),self.baseline)
        self.assertEqual(self.git(self.remote,'show','main:product.txt'),'complete P001')

    def test_missing_review_and_dirty_release(self):
        self.seed()
        review='docs/planning/deployments/P001.json'
        self.git(self.plan,'rm',review)
        self.git(self.plan,'commit','-m','Withdraw implementation review')
        self.assertIn('P001 has no reviewed',self.publish(ok=False))
        (self.root/'draft.txt').write_text('local release work')
        self.git(self.root,'add','draft.txt')
        self.assertIn('dirty',self.publish(ok=False))
        self.assertEqual(self.git(self.root,'diff','--cached','--name-only'),'draft.txt')
        self.assertEqual(self.git(self.remote,'rev-parse','main'),self.baseline)

    def test_two_independent_terminal_entries(self):
        bindir=self.base/'bin'
        bindir.mkdir()
        # Test terminal programs stay open until stdin closes and report their effective cwd.
        for host in ('claude','codex'):
            tool=bindir/host
            tool.write_text('#!/bin/sh\nif [ "$1" = agents ]; then echo "[]"; exit; fi\npwd\nread line\nexit 0\n')
            tool.chmod(0o755)
        env=dict(self.env,PATH=str(bindir)+os.pathsep+self.env['PATH'])
        procs=[]
        try:
            for role,host in [('plan','claude'),('dev','codex')]:
                p=subprocess.Popen([sys.executable,'-B','scripts/project_root.py',role,'--host',host,'--start','--confirmed-absent'],
                                   cwd=self.root,env=env,text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                procs.append(p)
                path=getattr(self,role)
                self.assertEqual(json.loads(p.stdout.readline())['worktree'],str(path))
                self.assertEqual(p.stdout.readline().strip(),str(path))
                (path/(role+'.txt')).write_text(role)
                self.git(path,'add',role+'.txt')
            self.assertEqual(self.git(self.plan,'diff','--cached','--name-only'),'plan.txt')
            self.assertEqual(self.git(self.dev,'diff','--cached','--name-only'),'dev.txt')
            self.git(self.root,'add','.')
            self.assertEqual(self.git(self.root,'status','--porcelain'),'')
            self.assertEqual(self.git(self.root,'branch','--show-current'),'main')
        finally:
            for proc in procs:
                proc.communicate('\n',timeout=10)
