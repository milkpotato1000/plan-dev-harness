"""Exercise installed report hooks, recovery and review through independent processes."""
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ResultInboxTests(unittest.TestCase):
    def test_offline_review_and_directional_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            def run(cwd, *argv, ok=True):
                r = subprocess.run(argv,cwd=cwd,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),
                                   stdin=subprocess.DEVNULL,capture_output=True,text=True)
                self.assertEqual(r.returncode==0,ok,r.stderr+r.stdout)
                return r.stdout
            def cli(repo, *args, ok=True):
                raw = run(repo,sys.executable,'-B','scripts/result_inbox.py',*args,ok=ok)
                return json.loads(raw) if ok else None
            def commit(repo, *paths):
                run(repo,'git','add','--',*paths)
                run(repo,'git','commit','-m','Fixture evidence')
            init=[sys.executable,'-B',str(ROOT/'scripts/bootstrap_workspace.py'),'--parent',str(base),
                  '--name','sample','--author-name','Fixture','--author-email','test@example.invalid']
            run(base,*init,'--dev-to-plan','allow')
            self.assertFalse((base/'sample').exists())
            run(base,*init,'--apply','--dev-to-plan','allow','--plan-to-dev','later')
            plan=base/'sample/sample_plan'; dev=base/'sample/sample_dev'
            def grant(*args):
                return json.loads(run(plan,sys.executable,'-B','scripts/handoff_grant.py',*args))
            self.assertEqual(grant('status')['choice'],'later')
            ref=grant('--direction','dev-to-plan','status')['reference']
            self.assertEqual(grant('--direction','dev-to-plan','later')['reference'],ref)
            cli(dev,'list',ok=False)
            paths=['docs/feedback/dev/reviews/P001-review.md','docs/feedback/dev/reviews/P002-review.md']
            for path in paths:
                p=dev/path;p.parent.mkdir(exist_ok=True,parents=True)
                p.write_text('# Verified\nVerification-Scope: CLI\n')
            commit(dev,*paths)
            rows=cli(plan,'list')
            self.assertEqual(len(rows),2)
            first,second=rows
            self.assertEqual(first['scope'],'CLI')
            native=cli(dev,'transport',first['version'],'--host','codex')
            self.assertEqual(native['state'],'available_in_inbox')
            def act(row,mode,note=''):
                return cli(plan,'process',row['key'],row['version'],mode,'--note',note)
            self.assertTrue(act(first,'defer')['new'])
            self.assertTrue(act(second,'include')['new'])
            self.assertEqual(len(cli(plan,'list')),1)
            self.assertTrue(act(first,'notify')['new'])
            self.assertFalse(act(first,'notify')['new'])
            self.assertEqual(cli(plan,'list'),[])
            (dev/paths[0]).write_text('# Corrected artifact\nVerification-Scope: CLI\n')
            commit(dev,paths[0])
            updated,=cli(plan,'list')
            self.assertEqual(updated['key'],first['key'])
            self.assertNotEqual(updated['sha256'],first['sha256'])
            dec='docs/feedback/dev/P001-decision-123.md'
            (dev/dec).write_text('# Decision request\n\n> 유형: PLAN_DECISION\n> 상태: OPEN\n> 작업: P001\n> 결정 plan: -\n\nChoose a scope.\n')
            commit(dev,dec)
            decision=next(r for r in cli(plan,'list') if r['kind']=='decision')
            self.assertTrue(act(decision,'ask','Which scope?')['new'])
            self.assertFalse(act(decision,'ask','Which scope?')['new'])
            other='docs/feedback/dev/P001-decision-456.md'
            (dev/other).write_text((dev/dec).read_text().replace('Choose a scope.','Choose an output.'))
            commit(dev,other)
            second_decision=next(r for r in cli(plan,'list') if r['document']==other)
            self.assertEqual(act(second_decision,'ask','Which output?')['pending']['key'],decision['key'])
            self.assertEqual(cli(plan,'interview')['pending']['key'],decision['key'])
            self.assertTrue(act(decision,'answer','User chose scope A in the plan turn')['new'])
            self.assertEqual(cli(plan,'interview')['next']['key'],second_decision['key'])
            self.assertTrue(act(updated,'reply','CLI scope verified, read the corrected artifact')['new'])
            self.assertIn('Corrected',cli(plan,'evidence',first['key'])[-1]['body'])
            self.assertFalse(cli(dev,'replies',decision['key'])[0]['review'])
            commit(plan,'docs/planning/reviews/user-reviews')
            self.assertEqual(cli(dev,'replies',decision['key'])[0]['review'][-1]['mode'],'answer')
            self.assertIn('corrected',cli(dev,'replies',updated['key'])[-1]['review'][-1]['note'])
            clone=base/'other'
            run(base,'git','clone','-q',str(plan),str(clone))
            cli(clone,'list',ok=False)
            grant('--direction','dev-to-plan','revoke')
            cli(plan,'list',ok=False)
            cli(dev,'replies',ok=False)
            grant('--direction','dev-to-plan','allow')
            self.assertEqual(cli(plan,'list'),[])
            self.assertEqual(grant('status')['choice'],'later')

    def test_native_action_dedup_and_stops(self):
        import test_numbered_queue as fixtures
        sys.path.insert(0,str(ROOT/'scripts'))
        import configure_sessions
        import handoff_grant
        import result_inbox
        import session_registry as registry
        f=fixtures.NumberedQueueTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        configure_sessions.install(f.plan,f.dev,'existing fixture grant',apply=True)
        handoff_grant.result_choice(f.dev,'allow')
        for role,path in [('plan',f.plan),('dev',f.dev)]:
            registry.lifecycle(path,role,'codex',dict(session_id=role,cwd=str(path),hook_event_name='SessionStart'))
        path='docs/feedback/dev/reviews/P001-note.md'
        (f.dev/path).parent.mkdir(parents=True,exist_ok=True)
        (f.dev/path).write_text('Fixture report\n')
        subprocess.run(['git','add','--',path],cwd=f.dev,check=True)
        subprocess.run(['git','commit','-qm','Fixture result'],cwd=f.dev,check=True)
        row,=result_inbox.inspect(f.plan,'plan')
        inventory=Path(f.dev).parent/'observed.json'
        def observe(busy):
            inventory.write_text(json.dumps(dict(host='codex',source='codex_app_tools',
                observed_at=registry.moment().isoformat(),sessions=[dict(sessionId=r,cwd=str(getattr(f,r)),
                status='busy' if busy else 'idle') for r in ('plan','dev')])))
        observe(True)
        def send():
            try:
                return result_inbox.transport(f.dev,row['version'],'codex',inventory)
            except ValueError as e:
                self.assertIn('busy',str(e).lower())
                return {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            attempts=list(pool.map(lambda _:send(),range(2)))
        sent,=[r for r in attempts if r.get('new')]
        self.assertEqual(sent['action']['arguments']['threadId'],'plan')
        self.assertIn(row['sha256'],sent['action']['arguments']['prompt'])
        self.assertFalse(result_inbox.transport(f.dev,row['version'],'codex',inventory,'unknown')['new'])
        observe(False)
        self.assertEqual(result_inbox.transport(f.dev,row['version'],'codex',inventory)['state'],'unknown')
        result_inbox.process(f.plan,row['key'],row['version'],'defer','unrelated')
        self.assertEqual(result_inbox.inspect(f.plan,'plan')[0]['review'][-1]['mode'],'defer')
        (f.dev/path).write_text('Revised evidence\n')
        subprocess.run(['git','commit','-qam','Correct report'],cwd=f.dev,check=True)
        subprocess.run([sys.executable,'-B','scripts/workflow_control.py','pause','--scope','role','--request','Fixture stop'],cwd=f.dev,check=True,capture_output=True)
        latest=result_inbox.inspect(f.plan,'plan')[-1]
        res=result_inbox.transport(f.dev,latest['version'],'codex',inventory)
        self.assertEqual(res['state'],'available_in_inbox')
        self.assertIn('workflow_stops_or_open_require_scoped_review',res['issues'])

    def test_existing_completion_and_decision_commands(self):
        import test_numbered_queue as fixtures
        sys.path.insert(0,str(ROOT/'scripts'))
        import handoff_grant
        import result_inbox
        f=fixtures.NumberedQueueTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        handoff_grant.result_choice(f.plan,'allow')
        f.test_dev_completion_visible_without_merge_back()
        packet,=result_inbox.inspect(f.plan,'plan')
        self.assertEqual(packet['key'],'P001-completion')
        self.assertIn('docs/verification/p001.md',packet['artifacts'])
        q=f.root/'question.txt'
        q.write_text('Confirm the new scope.')
        f.run_cmd('python3','scripts/workflow_control.py','decision','--task','P001','--question-file',str(q),cwd=f.dev)
        f.git('add','docs/feedback/dev',cwd=f.dev)
        f.git('commit','-m','Record scope decision',cwd=f.dev)
        rows=result_inbox.inspect(f.plan,'plan')
        decision=next(r for r in rows if r['kind']=='decision')
        ledger=f.plan/'docs/planning/reviews/user-reviews'/(decision['key']+'.md')
        ledger.parent.mkdir(parents=True,exist_ok=True)
        ledger.write_text('The user already chose the scope in the previous planning turn.')
        with self.assertRaisesRegex(ValueError,'existing review'):
            result_inbox.process(f.plan,decision['key'],decision['version'],'ask','Confirm scope?')
        result_inbox.process(f.plan,decision['key'],decision['version'],'reuse','Earlier plan turn: chosen scope')
        self.assertFalse(result_inbox.process(f.plan,decision['key'],decision['version'],'ask','Confirm scope?')['new'])
