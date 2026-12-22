"""Exercise installed worktrees, exact READY and restart behavior with a simulated host."""
import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import test_session_registration as sessions

spec=importlib.util.spec_from_file_location('approved_worker',sessions.BASE/'assets/scripts/approved_worker.py')
worker=importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


def fixture(case):
    f=case.f
    case.event()
    worker.grants.configure(f.plan,'allow')
    worker.grants.result_choice(f.plan,'allow')
    document,_=f.card()
    sha=f.git('rev-parse','HEAD')
    f.run_cmd('python3','scripts/workflow_control.py','handoff','--kind','WORK_READY','--target-role','dev',
              '--commit',sha,'--document',str(document),'--summary','Isolated approved card',
              '--next-action','Verify the fixture and record completion')
    f.git('add','docs/progress/handoffs/plan')
    f.git('commit','-m','Commit reviewed delivery')
    event=next((f.plan/'docs/progress/handoffs/plan').glob('*.json')).stem
    return event


class WorkerTests(unittest.TestCase):
    def test_registered_writer_revocation_and_unknown(self):
        case=sessions.SessionTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        event=fixture(case)
        plan,dev=case.f.plan.resolve(),case.f.dev.resolve()
        self.assertEqual(worker.submit(plan,event),'pending')
        with patch.object(worker.registry,'inventory_for_claude',return_value=[dict(cwd=str(dev))]):
            self.assertIn('writer',worker.step(dev,'codex'))
        original=subprocess.run
        commands=[]
        def invoke(cmd,**kwargs):
            if cmd[:2]==['codex','exec']:
                commands.append(cmd)
                return subprocess.CompletedProcess(cmd,1)
            return original(cmd,**kwargs)
        with patch.object(worker.registry,'inventory_for_claude',return_value=[]), patch.object(subprocess,'run',side_effect=invoke):
            self.assertEqual(worker.step(dev,'codex'),'unknown')
            self.assertIn('inspect',worker.step(dev,'codex'))
            self.assertEqual(worker.submit(plan,event),'unknown')
            self.assertEqual(len(commands),1)
            worker.grants.configure(plan,'revoke')
            with self.assertRaises(ValueError):
                worker.step(dev,'codex')

    def test_followup_arrives_while_first_worker_runs_then_idle_wakes(self):
        case=sessions.SessionTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        first=fixture(case)
        f=case.f
        plan,dev=f.plan.resolve(),f.dev.resolve()
        worker.submit(plan,first)
        tasks=[]
        def register(number):
            card=Path(f'docs/planning/plans/{number}.md')
            body=(plan/'docs/planning/plans/P001.md').read_text().replace('P001',number)
            (plan/card).write_text(body)
            f.git('add',str(card))
            f.git('commit','-m','Approve '+number)
            sha=f.git('rev-parse','HEAD')
            f.run_cmd('python3','scripts/workflow_control.py','handoff','--kind','WORK_READY',
                      '--target-role','dev','--commit',sha,'--document',str(card),
                      '--summary',number,'--next-action','Implement exact fixture')
            f.git('add','docs/progress/handoffs/plan')
            f.git('commit','-m','Register '+number)
            event=next(p.stem for p in (plan/'docs/progress/handoffs/plan').glob('*.json')
                       if json.loads(p.read_text())['commit']==sha)
            worker.submit(plan,event)
            return sha
        original=subprocess.run
        def execute(cmd,**kwargs):
            if cmd[:2]!=['codex','exec']:
                return original(cmd,**kwargs)
            import re
            task,sha=re.search(r'approved (P\d+) from exact reviewed commit ([0-9a-f]{40})',cmd[-1]).groups()
            tasks.append(task)
            if task=='P001':
                register('P002')
            else:
                f.git('merge','--no-commit','--no-ff',sha,cwd=dev)
                f.adopt(sha)
            card=Path(f'docs/planning/plans/{task}.md')
            proof=Path(f'docs/verification/{task}/result.md')
            (dev/proof).parent.mkdir(parents=True,exist_ok=True)
            (dev/proof).write_text(task+' checked\n')
            logs=''.join(f'- 2026-01-01T00:00:00+00:00 | C{i} | PASS | {proof} | Fixture check.\n'
                         for i in (1,2,3))
            (dev/card).write_text((dev/card).read_text().replace('> 실행: 미착수','> 실행: 완료')
                                  .replace('- [ ]','- [x]').replace('<!-- EXECUTION:END -->',logs+'<!-- EXECUTION:END -->'))
            f.git('add',str(card),str(proof),cwd=dev)
            f.git('commit','-m','Complete '+task,cwd=dev)
            return subprocess.CompletedProcess(cmd,0)
        with patch.object(worker.registry,'inventory_for_claude',return_value=[]), patch.object(subprocess,'run',side_effect=execute):
            self.assertEqual(worker.step(dev,'codex'),'completed')
            self.assertEqual(worker.step(dev,'codex'),'completed')
            self.assertIn('idle',worker.step(dev,'codex'))
            register('P003')
            self.assertEqual(worker.step(dev,'codex'),'completed')
            self.assertEqual(tasks,['P001','P002','P003'])
            import result_inbox
            rows=result_inbox.inspect(plan,'plan')
            self.assertEqual({r['task'] for r in rows},{'P001','P002','P003'})

    def test_waiting_job_accepts_only_exact_committed_plan_answer(self):
        case=sessions.SessionTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        event=fixture(case)
        f=case.f
        plan,dev=f.plan.resolve(),f.dev.resolve()
        worker.submit(plan,event)
        import result_inbox
        command=worker.shared_runtime.child
        question=f.root/'question'
        question.write_text('The fixture needs one output choice. Which output is required?')
        decision=[]
        original=subprocess.run
        def simulate(cmd,**kwargs):
            if cmd[:2]!=['codex','exec']:
                return original(cmd,**kwargs)
            if not decision:
                f.run_cmd(*command(dev,'workflow_control'),'decision','--task','P001','--key','P001-output',
                          '--impact','P001 output only','--question-file',str(question),cwd=dev)
                path=next((dev/'docs/feedback/dev').glob('P001-decision-*.md')).relative_to(dev)
                decision.append(str(path))
                f.git('add',str(path),cwd=dev)
                f.git('commit','-m','Ask plan for fixture output',cwd=dev)
            else:
                sha=cmd[-1].split('decision commit ')[1].split()[0]
                f.git('merge','--no-ff','--no-commit',sha,cwd=dev)
                f.adopt(sha)
                f.run_cmd(*command(dev,'workflow_control'),'resolve',decision[0],'--plan-commit',sha,cwd=dev)
                f.git('add',decision[0],cwd=dev)
                f.git('commit','-m','Apply reviewed answer',cwd=dev)
            return subprocess.CompletedProcess(cmd,0)
        with patch.object(worker.registry,'inventory_for_claude',return_value=[]), patch.object(subprocess,'run',side_effect=simulate):
            self.assertEqual(worker.step(dev,'codex'),'waiting')
            row=result_inbox.inspect(plan,'plan','P001-output')[0]
            result_inbox.process(plan,row['key'],row['version'],'ask','Which fixture output?')
            result_inbox.process(plan,row['key'],row['version'],'answer','Use JSON')
            self.assertIn('idle',worker.step(dev,'codex'))
            ledger=result_inbox.ledger_path(plan,row['key']).relative_to(plan)
            f.git('add',str(ledger))
            f.git('commit','-m','Review fixture answer')
            sha=f.git('rev-parse','HEAD')
            f.run_cmd(*command(plan,'workflow_control'),'handoff','--kind','DECISION_READY','--target-role','dev',
                      '--commit',sha,'--document',str(ledger),'--summary','P001 answer','--next-action','Resolve exact question')
            f.git('add','docs/progress/handoffs/plan')
            f.git('commit','-m','Deliver exact answer')
            self.assertEqual(worker.step(dev,'codex'),'pending')
            self.assertIn('> 상태: RESOLVED',(dev/decision[0]).read_text())
