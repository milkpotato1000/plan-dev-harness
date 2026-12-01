#!/usr/bin/env python3
"""Resolve existing role checkouts from one project root and start a verified terminal role."""
if __name__ == '__main__':
    from shared_runtime import skill_command
    skill_command(__file__)

import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys

import handoff_grant
import personal_workspace as personal
import session_registry as registry
import terminal_start


def layout(root):
    root = personal.checked_path(root)
    if not (root/'.git').exists():
        projects = {}
        for child in root.iterdir():
            if child.is_symlink() or not (child/'.git').exists() or not (child/'.harness/policy.json').is_file():
                continue
            row = registry.repository(child)
            policy = json.loads((child/'.harness/policy.json').read_text())
            if row[2] in (policy['planning_branch'],policy['development_branch'],policy['release_branch']):
                if row[1] not in projects or row[2]==policy['planning_branch']:
                    projects[row[1]]=child
        if len(projects) != 1:
            raise ValueError('Select one existing harness project root')
        root = next(iter(projects.values()))
    binding = handoff_grant.pair(root)
    policy = json.loads(personal.git(root,'show','HEAD:.harness/policy.json'))
    branch = policy['release_branch']
    matches = [t['worktree'] for t in personal.worktrees(root) if t.get('branch')=='refs/heads/'+branch]
    if not matches:
        return None,branch,binding
    if len(matches)!=1:
        raise ValueError('Release worktree is missing or ambiguous')
    main = Path(matches[0])
    if registry.repository(main)[1]!=personal.common(root):
        raise ValueError('Release worktree identity mismatch')
    return main, branch, binding


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role',choices=('plan','dev'))
    parser.add_argument('--root',default='.')
    terminal_start.add_options(parser)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--start',action='store_true')
    mode.add_argument('--verify-session',action='store_true',help='Verify this host session and role after entry')
    parser.add_argument('--confirmed-absent',action='store_true',help='Operator verified there is no existing writer in the host')
    args=parser.parse_args()
    release, _, binding=layout(args.root)
    role=args.role
    path=Path(binding['paths'][role])
    states=terminal_start.states(binding['paths'],binding['branches'],args.host,args.host_observation)
    state=states[role]
    info=dict(role=role,worktree=str(path),branch=binding['branches'][role],main=str(release) if release else None,writer=state)
    print(json.dumps(info,ensure_ascii=False),flush=True)
    if args.verify_session:
        if not args.host_observation or state!='open' or Path.cwd().resolve()!=path:
            raise ValueError('Verify this session in the exact role worktree: '+str(path))
        observation=registry.read_json(Path(args.host_observation))
        sessions=terminal_start.validate_host_observation(observation,args.host)
        caller=os.environ.get('CODEX_THREAD_ID') if args.host=='codex' else None
        caller=caller or observation.get('current_session_id')
        if not caller or not any(row.get('sessionId')==caller and Path(row['cwd']).resolve()==path for row in sessions):
            raise ValueError('Current host identity does not match the verified writer')
        print('Verified',role,path,binding['branches'][role])
        return
    if not args.start:
        return
    if not args.host or (state!='absent' and not (state=='unknown' and args.confirmed_absent)):
        raise ValueError('Verify the host writer or reuse the existing session at '+str(path))
    common=personal.common(path)
    with (common/('plan-dev-terminal-'+role+'.lock')).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        # The parent owns the lock throughout the independent CLI session.
        directory=common/'plan-dev-sessions'
        if (directory/'config.json').exists():
            _,directory,cfg=registry.config_for(path)
            store=registry.load_registry(directory,cfg)
            record=store['records'].get(role)
            if (record and record['state']!='ended') or any(row['role']==role for row in store['conflicts'].values()):
                raise ValueError('Existing role writer needs reconciliation')
        root,shared,branch=registry.repository(path)
        if root!=path or shared!=common or branch!=binding['branches'][role]:
            raise ValueError('Role checkout changed')
        prompt=f'Use the {role} role in {path} on {branch}. Verify current host identity and writer using project_root.py --verify-session with official host evidence. Check stops and current work. Read status and wait.'
        raise SystemExit(subprocess.call([args.host,prompt],cwd=path))


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,KeyError) as error:
        sys.exit(str(error))
