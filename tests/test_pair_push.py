"""Exercise one-request personal refs with real Git worktrees and independent writers."""
from concurrent.futures import ThreadPoolExecutor
import json
import hashlib
from pathlib import Path
import sys
import unittest

import test_personal_workspace as personal


class PairPushTests(unittest.TestCase):
    setUp = personal.PersonalWorkspaceTests.setUp
    run_at = personal.PersonalWorkspaceTests.run_at
    install = personal.PersonalWorkspaceTests.install
    seed = personal.PersonalWorkspaceTests.seed

    def command(self, tree, operation, *args, ok=True):
        return self.run_at(tree,'git','harness','pair_push',operation,*args,ok=ok)

    def prepare(self, name):
        repo=self.root/name
        self.run_at(self.root,'git','clone',str(self.remote),str(repo))
        self.run_at(repo,sys.executable,str(personal.BASE/'scripts/bootstrap_workspace.py'),'--target','current',
                    '--directory',str(repo),'--confirm-path',str(repo),'--personal-name',name,'--apply','--connection','later')
        plan,dev=[self.root/'personal'/name/r for r in ('plan','dev')]
        card='docs/planning/plans/P901.md'
        template=(plan/Path(card).parent/'_TEMPLATE.md').read_text()
        (plan/card).write_text(template.replace('P001','P901').replace('> 준비: 초안','> 준비: 준비 완료')
                               .replace('> 승인 근거: 미확정','> 승인 근거: fixture'))
        if name=='mina':
            # Install the historical managed hook that discarded remote arguments.
            hook=plan/'.githooks/pre-push'
            hook.write_bytes(hook.read_bytes().replace(b' "$@"',b''))
            manifest=plan/'.harness/installation.json'
            install=json.loads(manifest.read_text())
            install['files']['.githooks/pre-push']=hashlib.sha256(hook.read_bytes()).hexdigest()
            manifest.write_text(json.dumps(install,indent=2)+'\n')
            self.run_at(plan,'git','add','.githooks/pre-push','.harness/installation.json')
        self.run_at(plan,'git','add',card)
        self.run_at(plan,'git','commit','-m','P901 plan')
        key='P901-final'
        self.command(plan,'request',key,'--remote','origin','--reference','User requested P901')
        sha=self.run_at(plan,'git','rev-parse','HEAD').strip()
        self.run_at(dev,'git','merge','--no-commit','--no-ff',sha)
        self.run_at(dev,sys.executable,'scripts/contract_guard.py','adopt',sha,'--review-reference','P901 test')
        self.run_at(dev,'git','add','.harness/adopted-plan.json')
        self.run_at(dev,'git','commit','-m','Adopt P901')
        self.assertIn('completion',self.command(dev,'inspect',key,ok=False))
        evidence='docs/verification/P901/result.md'
        (dev/evidence).parent.mkdir(parents=True)
        (dev/evidence).write_text(name+' implementation verified\n')
        rows=''.join('- 2026-12-01T01:00:00+00:00 | C%d | PASS | %s | Fixture verified.\n'%(i,evidence) for i in (1,2,3))
        (dev/card).write_text((dev/card).read_text().replace('> 실행: 미착수','> 실행: 완료')
                              .replace('- [ ]','- [x]').replace('<!-- EXECUTION:END -->',rows+'<!-- EXECUTION:END -->'))
        self.run_at(dev,'git','add',card,evidence)
        self.run_at(dev,'git','commit','-m','Implement P901 and verify')
        return plan,dev

    def publish(self, tree, key='P901-final'):
        inspection=json.loads(self.command(tree,'inspect',key))
        self.command(tree,'publish',key,'--review',inspection['review'])
        return inspection['target']

    def test_two_people_partial_retry_and_scoped_requests(self):
        self.seed()
        main=self.run_at(self.b,'git','rev-parse','HEAD').strip()
        self.run_at(self.b,'git','push','origin',main+':refs/heads/main')
        a,b=self.prepare('alice'),self.prepare('bob')
        # An unrelated staged or untracked change remains the writer's.
        dirty=a[1]/'private-note'
        dirty.write_text('local')
        self.assertIn('in-scope',self.command(a[1],'inspect','P901-final',ok=False))
        self.publish(a[0])
        status=json.loads(self.command(a[0],'status','P901-final'))
        self.assertEqual([status[r]['status'] for r in ('plan','dev')],['verified','pending'])
        self.assertEqual(dirty.read_text(),'local')
        dirty.unlink()
        for tree in (*a,*b):
            self.assertEqual(self.run_at(tree,'git','config','--get','harness.personalPushReference',ok=False),'')
        with ThreadPoolExecutor(max_workers=4) as workers:
            targets=list(workers.map(self.publish,(*a,*b)))
        for tree,target in zip((*a,*b),targets):
            branch=self.run_at(tree,'git','branch','--show-current').strip()
            self.assertEqual(self.run_at(self.remote,'git','rev-parse',branch).strip(),target)
        self.assertEqual(self.run_at(self.remote,'git','rev-parse','main').strip(),main)
        for scope in ('dev','plan'):
            key='P901-'+scope
            self.command(a[0],'request',key,'--scope',scope,'--remote','origin','--reference','Scoped request')
            allowed=a[scope=='dev']
            self.publish(allowed,key)
            self.assertIn('Role',self.command(a[allowed==a[0]],'inspect',key,ok=False))
        self.run_at(a[1],'git','config','branch.personal/alice/dev.merge','refs/heads/main')
        self.assertIn('Upstream',self.command(a[1],'inspect','P901-final',ok=False))
        self.run_at(a[1],'git','config','--unset','branch.personal/alice/dev.merge')
        self.run_at(a[0],'git','remote','set-url','--push','origin',str(self.root/'other.git'))
        self.assertIn('destination',self.command(a[0],'inspect','P901-final',ok=False))

    def test_first_claim_divergence_pause_and_remote_rejection(self):
        self.seed()
        plan,dev=self.prepare('mina')
        key='P901-final'
        inspection=json.loads(self.command(plan,'inspect',key))
        base=self.run_at(self.b,'git','rev-parse','HEAD').strip()
        ref=inspection['ref']
        self.run_at(self.b,'git','push','origin',base+':'+ref)
        self.assertIn('Remote ref changed',self.command(plan,'publish',key,'--review',inspection['review'],ok=False))
        self.assertEqual(self.run_at(self.remote,'git','rev-parse',ref).strip(),base)
        # A deliberately scoped follow-up can review that existing ancestor.
        self.command(plan,'request','P901-follow','--scope','plan','--remote','origin','--reference','Reviewed existing remote branch')
        reject=self.remote/'hooks/update'
        reject.write_text('#!/bin/sh\nexit 1\n')
        reject.chmod(0o755)
        preview=json.loads(self.command(plan,'inspect','P901-follow'))
        self.command(plan,'publish','P901-follow','--review',preview['review'],ok=False)
        self.assertEqual(self.run_at(self.remote,'git','rev-parse',ref).strip(),base)
        reject.unlink()
        self.publish(plan,'P901-follow')
        # A future remote commit outside the local role history is never replaced.
        self.run_at(self.b,'git','switch','-c','fixture-other')
        self.run_at(self.b,'git','commit','--allow-empty','-m','Other remote writer')
        other=self.run_at(self.b,'git','rev-parse','HEAD').strip()
        self.run_at(self.b,'git','push','origin',other+':refs/heads/personal/mina/dev')
        self.command(plan,'request','P901-diverged','--scope','dev','--remote','origin','--reference','Check divergent ref')
        self.command(dev,'inspect','P901-diverged',ok=False)
        self.assertEqual(self.run_at(self.remote,'git','rev-parse','refs/heads/personal/mina/dev').strip(),other)
        self.run_at(dev,sys.executable,'scripts/workflow_control.py','pause','--scope','role','--request','Fixture stop')
        self.run_at(dev,'git','add','docs/progress')
        self.run_at(dev,'git','commit','-m','Record fixture pause')
        self.assertIn('pause',self.command(dev,'inspect','P901-diverged',ok=False))
        self.assertIn('personal branch pair',self.run_at(self.a,sys.executable,'scripts/pair_push.py',
                                                       'status',key,ok=False))
