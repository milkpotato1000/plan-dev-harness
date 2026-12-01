"""Resolve first-session actions from verified role worktrees and official host evidence."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import terminal_start


def actions(plan_here, dev_state, creation_requested, can_create):
    if dev_state == 'open':
        dev = 'reuse-verified-dev'
    elif dev_state == 'absent' and creation_requested and can_create:
        dev = 'create-one-dev-and-verify'
    elif dev_state in ('conflict', 'paused', 'controls_unknown'):
        dev = 'hold'
    else:
        dev = 'manual-verify-before-start'
    return dict(plan='continue-current-plan' if plan_here else 'handoff-planning-context', dev=dev)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--dev', type=Path, required=True)
    p.add_argument('--plan-branch', required=True)
    p.add_argument('--dev-branch', required=True)
    p.add_argument('--verified-plan-context', type=Path, help='Current plan role path verified by the host')
    p.add_argument('--verified-dev-project', type=Path, help='Exact project/worktree selectable by official creation API')
    p.add_argument('--create-requested', action='store_true')
    terminal_start.add_options(p)
    a = p.parse_args()
    paths = {'plan': a.plan.resolve(strict=True), 'dev': a.dev.resolve(strict=True)}
    branches = {'plan': a.plan_branch, 'dev': a.dev_branch}
    state = terminal_start.states(paths, branches, a.host, a.host_observation)
    if state['dev'] == 'absent':
        for path in paths.values():
            report = subprocess.run([sys.executable, '-B', 'scripts/work_queue.py', '--owner', 'all', '--json'],
                                    cwd=path, text=True, capture_output=True, timeout=20)
            if report.returncode or json.loads(report.stdout).get('pending_decisions', True):
                state['dev'] = 'controls_unknown'
                break
    plan_here = (a.verified_plan_context == paths['plan'] and state['plan'] == 'open')
    result = actions(plan_here, state['dev'], a.create_requested, a.verified_dev_project == paths['dev'])
    print(json.dumps(dict(paths={r:str(path) for r,path in paths.items()}, refs=branches,
                          states=state, actions=result), indent=2))


if __name__ == '__main__':
    main()
