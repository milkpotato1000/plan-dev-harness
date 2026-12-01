import os
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import test_numbered_queue as fixtures

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import configure_sessions
import handoff_grant as grants
import result_inbox
import role_connection as connection
import session_registry as registry


class RoleConnectionTests(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.NumberedQueueTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.plan=self.f.plan.resolve()
        self.dev=self.f.dev.resolve()

    def test_migrate_and_disconnect(self):
        repo=self.plan
        grants.configure(repo,'allow')
        reference=grants.local_reference(repo)
        with patch('builtins.input',return_value='2') as ask, patch.object(sys.stdin,'isatty',return_value=True):
            from argparse import Namespace
            options=Namespace(connection=None,plan_to_dev=None,dev_to_plan=None)
            connection.setup(repo,options)
            connection.setup(repo,options)
            self.assertEqual(ask.call_count,1)
        self.assertEqual(connection.status(repo)['directions'],{'dev-to-plan':'later','plan-to-dev':'allow'})
        with patch.object(registry,'atomic_json',side_effect=OSError('write failure')):
            with self.assertRaises(OSError):
                connection.select(repo,'connect')
        self.assertFalse(connection.status(repo)['connected'])
        connection.select(repo,'connect')
        self.assertTrue(connection.status(repo)['connected'])
        self.assertEqual(grants.configure(repo,'status')['reference'],reference)
        roles={r:dict(worktree=str(tree),branch=self.f.git('branch','--show-current',cwd=tree))
               for r,tree in [('plan',self.plan),('dev',self.dev)]}
        self.assertEqual(grants.resolve(repo,roles,'plan','dev','WORK_READY',None),reference)
        self.assertEqual(result_inbox.inspect(repo,'plan'),[])
        clone=self.f.root/'other'
        self.f.git('clone','-q',str(repo),str(clone))
        self.assertFalse(connection.filename(clone).exists())
        grants.result_choice(repo,'revoke')
        self.assertEqual(grants.configure(repo,'status')['choice'],'allow')
        connection.select(repo,'disconnect')
        self.assertEqual(grants.result_choice(repo)['choice'],'revoke')
        self.assertEqual(grants.configure(repo,'status')['choice'],'revoke')

    def test_manual_inspection(self):
        connection.select(self.plan,'later')
        path=self.dev/'docs/feedback/dev/reviews/P001-check.md'
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text('first result')
        self.f.git('add','.',cwd=self.dev)
        self.f.git('commit','-m','Report',cwd=self.dev)
        def run(decision,key=None,**kwargs):
            return connection.manual(self.plan,'read','P001',decision,key,**kwargs)
        with patch.object(connection,'read_task',side_effect=AssertionError('Unauthorized read')):
            offer=run('offer')
            self.assertNotIn('reports',offer)
            run('decline',offer['key'])
            self.assertFalse(run('offer')['ask'])
            unrelated=self.dev/'unrelated'
            unrelated.write_text('new work')
            self.f.git('add','unrelated',cwd=self.dev)
            self.f.git('commit','-m','Independent work',cwd=self.dev)
            self.assertFalse(run('offer')['ask'])
        self.assertEqual(run('approve',direct=True)['reports'][0]['body'],'first result')
        self.assertEqual(run('approve',offer['key'])['state'],'consumed')
        path.write_text('corrected result')
        self.f.git('commit','-am','Correction',cwd=self.dev)
        self.assertTrue(run('offer')['ask'])
        with self.assertRaisesRegex(ValueError,'version changed'):
            run('approve',offer['key'])
        with self.assertRaises(ValueError):
            result_inbox.inspect(self.plan,'plan')
        connection.select(self.plan,'disconnect')
        with self.assertRaisesRegex(ValueError,'revoked'):
            run('approve',direct=True)

    def test_single_native_delivery(self):
        self.exercise_delivery(False)

    def test_single_queue_delivery(self):
        self.exercise_delivery(True)

    def exercise_delivery(self, enqueue):
        f=self.f
        configure_sessions.install(self.plan,self.dev,'fixture roles',apply=True)
        connection.select(self.plan,'later')
        path,_=f.card()
        sha=f.git('rev-parse','HEAD')
        f.run_cmd('python3','scripts/workflow_control.py','handoff','--kind','WORK_READY','--target-role','dev',
                  '--commit',sha,'--document',str(path),'--summary','ready','--next-action','adopt')
        event=next((self.plan/'docs/progress/handoffs/plan').glob('*.json')).relative_to(self.plan).as_posix()
        f.git('add',event)
        f.git('commit','-m','Work event')
        rows=[]
        for role,tree in [('plan',self.plan),('dev',self.dev)]:
            registry.lifecycle(tree,role,'codex',dict(session_id=role,cwd=str(tree),hook_event_name='SessionStart'))
            rows.append(dict(sessionId=role,cwd=str(tree),status='idle'))
        observation=f.root/'host.json'
        observation.write_text(json.dumps(dict(host='codex',source='codex_app_tools',observed_at=registry.moment().isoformat(),sessions=rows)))
        offer=connection.manual(self.plan,'send',event,'offer')
        if enqueue:
            log=f.root/'argv.jsonl'
            shim=f.root/'codex'
            shim.write_text('#!'+sys.executable+'\nimport json,sys\nif "--help" in sys.argv: print("--message --thread")\nelse:\n with open('+repr(str(log))+', "a") as f: print(json.dumps(sys.argv[1:]),file=f)\n')
            shim.chmod(0o755)
            with patch.dict(os.environ,PATH=str(f.root)+':'+os.environ['PATH']):
                f.run_cmd('python3','scripts/workflow_control.py','pause','--scope','role','--request','fixture pause',cwd=self.dev)
                with self.assertRaisesRegex(ValueError,'Stop/OPEN'):
                    connection.manual(self.plan,'send',event,'approve',offer['key'],'codex',observation,enqueue=True)
                self.assertFalse(log.exists())
                f.run_cmd('python3','scripts/workflow_control.py','resume','--request','fixture user resumed',cwd=self.dev)
                observation.write_text(json.dumps(dict(host='codex',source='codex_app_tools',observed_at=registry.moment().isoformat(),sessions=rows)))
                packet=connection.manual(self.plan,'send',event,'approve',offer['key'],'codex',observation,enqueue=True)
                self.assertEqual(packet['state'],'queued')
                argv=json.loads(log.read_text())
                self.assertEqual(argv[:4],['queue','--thread','dev','--message'])
                self.assertIn(sha,argv[4])
        else:
            packet=connection.manual(self.plan,'send',event,'approve',offer['key'],'codex',observation)
            self.assertEqual(packet['action']['app_arguments']['threadId'],'dev')
            self.assertIn(sha,packet['action']['app_arguments']['prompt'])
        self.assertFalse(connection.manual(self.plan,'send',event,'approve',offer['key'])['new'])
        self.assertFalse(connection.status(self.plan)['connected'])
        connection.select(self.plan,'connect')
        import session_handoff
        with self.assertRaisesRegex(ValueError,'already reserved'):
            session_handoff.prepare(self.plan,'codex',event,inventory=rows)

    def test_new_choice_and_legacy_bidirectional_pair(self):
        from argparse import Namespace
        options=Namespace(connection=None,plan_to_dev=None,dev_to_plan=None)
        with patch('builtins.input',return_value='1') as ask, patch.object(sys.stdin,'isatty',return_value=True):
            connection.setup(self.plan,options)
            connection.setup(self.plan,options)
            self.assertEqual(ask.call_count,1)
        self.assertTrue(connection.status(self.plan)['connected'])
        # A separate installation with two prior directional grants requires no migration prompt.
        old=fixtures.NumberedQueueTests()
        old.setUp()
        self.addCleanup(old.doCleanups)
        grants.configure(old.plan,'allow')
        grants.result_choice(old.plan,'allow')
        with patch('builtins.input',side_effect=AssertionError('duplicate migration prompt')), patch.object(sys.stdin,'isatty',return_value=True):
            connection.setup(old.plan,options)
        self.assertTrue(connection.status(old.plan)['connected'])
