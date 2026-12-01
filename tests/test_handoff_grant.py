"""Exercise local user choices, exact dispatch, and revocation across process boundaries."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import test_numbered_queue as fixtures

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import configure_sessions
import handoff_grant
import session_registry as registry
import session_handoff


class HandoffGrantTests(unittest.TestCase):
    def test_new_and_existing_pairs(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve()
            tool=ROOT/'scripts/bootstrap_workspace.py'
            def run(*args, ok=True):
                r=subprocess.run(args,cwd=base,stdin=subprocess.DEVNULL,capture_output=True,text=True,
                                 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
                self.assertEqual(r.returncode==0,ok,r.stderr+r.stdout)
                return r.stdout
            for choice in ('allow','later',None):
                name=choice or 'unspecified'
                root=base/name
                args=[sys.executable,'-B',str(tool),'--target','new','--directory',str(base),'--name',name,
                      '--personal-name','mina','--author-name','Fixture','--author-email','fixture@example.invalid']
                if choice:
                    args.extend(['--plan-to-dev',choice])
                run(*args)
                self.assertFalse(root.exists())
                run(*args,'--apply','--confirm-path',str(root))
                plan=root/'personal/mina/plan'
                cli=[sys.executable,'-B',str(plan/'scripts/handoff_grant.py'),'--repo',str(plan)]
                self.assertEqual(json.loads(run(*cli,'status'))['choice'],choice or 'unset')
                run(sys.executable,'-B',str(tool),'--target','current','--directory',str(root),
                    '--confirm-path',str(root),'--plan-to-dev','allow')
                self.assertEqual(json.loads(run(*cli,'status'))['choice'],choice or 'unset')
                run(sys.executable,'-B',str(tool),'--target','current','--directory',str(root),
                    '--confirm-path',str(root),'--apply','--plan-to-dev','allow')
                saved=json.loads(run(*cli,'status'))
                self.assertEqual(saved['choice'],'allow')
                run(*cli,'allow')
                self.assertEqual(saved,json.loads(run(*cli,'status')))
                run(*cli,'revoke')
                self.assertFalse(handoff_grant.local_reference(plan))
                self.assertEqual(json.loads(run(*cli,'status'))['choice'],'revoke')
            run(sys.executable,'-B',str(tool),'--target','cancel','--plan-to-dev','allow','--apply')

    def test_codex_dispatch(self):
        self.dispatch_scope_and_revocation('codex')

    def test_claude_dispatch(self):
        self.dispatch_scope_and_revocation('claude')

    def dispatch_scope_and_revocation(self,host):
        f=fixtures.NumberedQueueTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        configure_sessions.install(f.plan,f.dev,'verified test pair',apply=True)
        doc='docs/planning/plans/P001.md'
        card=(f.plan/'docs/planning/plans/_TEMPLATE.md').read_text().replace('> 준비: 초안','> 준비: 준비 완료').replace('> 승인 근거: 미확정','> 승인 근거: Fixture approval')
        (f.plan/doc).write_text(card)
        f.git('add',doc)
        f.git('commit','-m','Prepare reviewed P001')
        sha=f.git('rev-parse','HEAD')
        f.run_cmd('python3','scripts/workflow_control.py','handoff','--kind','WORK_READY','--target-role','dev',
                  '--commit',sha,'--document',doc,'--summary','Fixture work','--next-action','Exact adoption')
        event=next((f.plan/'docs/progress/handoffs/plan').glob('*.json')).relative_to(f.plan)
        f.git('add',str(event))
        f.git('commit','-m','Pending event')
        rows=[]
        for role in ('plan','dev'):
            wt=getattr(f,role).resolve()
            sid='fixture-'+role
            registry.lifecycle(wt,role,host,dict(session_id=sid,cwd=str(wt),hook_event_name='SessionStart'))
            rows.append(dict(sessionId=sid,cwd=str(wt),status='idle'))
        roles=registry.config_for(f.plan)[2]['roles']
        grant=f.run_cmd('python3','scripts/handoff_grant.py','allow')
        reference=json.loads(grant.stdout)['reference']
        obs=f.root/'obs.json'
        obs.write_text(json.dumps(dict(host=host,source='codex_app_tools' if host=='codex' else 'claude_native_tools',observed_at=registry.moment().isoformat(),sessions=rows)))
        packet=json.loads(f.run_cmd('python3','scripts/session_handoff.py','--host',host,'--event',str(event),
                                    '--host-observation',str(obs)).stdout)
        self.assertEqual((packet['exact_commit'],packet['target_id']),(sha,'fixture-dev'))
        action=packet['action']
        prompt=action['app_arguments']['prompt'] if host=='codex' else action['arguments']['message']
        self.assertIn('No duplicate human adoption prompt',prompt)
        if host=='codex':
            f.run_cmd('python3','scripts/handoff_grant.py','revoke')
            with self.assertRaisesRegex(ValueError,'grant'):
                session_handoff.enqueue(f.plan,packet)
            reference=json.loads(f.run_cmd('python3','scripts/handoff_grant.py','allow').stdout)['reference']
            packet=session_handoff.prepare(f.plan,host,str(event),None,rows)
            self.assertEqual(packet['authority_reference'],reference)
        with self.assertRaises(ValueError):
            handoff_grant.resolve(f.plan,roles,'plan','dev','DECISION_READY',reference)
        with self.assertRaises(ValueError):
            handoff_grant.resolve(f.plan,roles,'dev','plan','WORK_READY',reference)
        other=dict(roles,dev=dict(roles['dev'],worktree=str(f.plan)))
        with self.assertRaises(ValueError):
            handoff_grant.resolve(f.plan,other,'plan','dev','WORK_READY',None)
        f.git('clone','--quiet',str(f.plan),str(f.root/'clone'))
        self.assertIsNone(handoff_grant.read(f.root/'clone'))
        with self.assertRaises(ValueError):
            handoff_grant.resolve(f.root/'clone',roles,'plan','dev','WORK_READY',reference)
        f.git('merge','--no-commit',packet['exact_commit'],cwd=f.dev)
        f.adopt(packet['exact_commit'])
        f.run_cmd('python3','scripts/workflow_control.py','pause','--scope','role','--request','Fixture dev stop',cwd=f.dev)
        with self.assertRaises(ValueError):
            session_handoff.prepare(f.plan,host,str(event),None,rows)
        original=(f.plan/event).read_bytes()
        f.run_cmd('python3','scripts/handoff_grant.py','revoke')
        with self.assertRaisesRegex(ValueError,'grant'):
            session_handoff.prepare(f.plan,host,str(event),reference,rows)
        self.assertEqual(original,(f.plan/event).read_bytes())
        f.git('config','--local',handoff_grant.KEY,'existing human reference')
        f.run_cmd('python3','scripts/handoff_grant.py','allow')
        self.assertEqual(handoff_grant.local_reference(f.plan),'existing human reference')
        f.run_cmd('python3','scripts/handoff_grant.py','revoke')
        self.assertEqual(handoff_grant.local_reference(f.plan),'existing human reference')
