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
