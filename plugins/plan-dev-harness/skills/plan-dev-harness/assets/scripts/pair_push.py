#!/usr/bin/env python3
"""Review and publish one requested P on each named personal role branch."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import shlex
import sys
from urllib.parse import urlsplit

from personal_workspace import common, git, profile
import plan_cards
import result_inbox
import shared_runtime

ROLES = ('plan', 'dev')


def identity(repo):
    pair = profile(repo)
    if not pair or pair['legacy']:
        raise ValueError('An explicit personal branch pair is required. For shared branches use the existing project grant.')
    for role in ROLES:
        if not pair['branches'][role].startswith('personal/' + pair['name'] + '/'):
            raise ValueError('Review the nonstandard branch mapping before pushing')
    matches = [r for r in ROLES if Path(pair['paths'][r]) == repo and
               git(repo, 'branch', '--show-current') == pair['branches'][r]]
    if len(matches) != 1:
        raise ValueError('Run from the registered role worktree')
    return pair, matches[0]


def destination(repo, remote, branch):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', remote):
        raise ValueError('Invalid remote name')
    fetch = git(repo, 'remote', 'get-url', '--all', remote).splitlines()
    push = git(repo, 'remote', 'get-url', '--push', '--all', remote).splitlines()
    if len(fetch) != 1 or fetch != push:
        raise ValueError('Push and fetch must identify the same single destination')
    if fetch[0].startswith(('http://','https://')) and urlsplit(fetch[0]).username is not None:
        raise ValueError('Use a credential helper and a remote URL without embedded credentials')
    def setting(key):
        return git(repo, 'config', '--get-all', key, optional=True)
    if setting('remote.'+remote+'.mirror').lower() == 'true' or setting('remote.'+remote+'.push'):
        raise ValueError('Custom push mappings require separate review')
    for key in ('remote.pushDefault', 'branch.'+branch+'.pushRemote', 'branch.'+branch+'.remote'):
        if setting(key) not in ('', remote):
            raise ValueError('Remote tracking configuration differs')
    if setting('branch.'+branch+'.merge') not in ('', 'refs/heads/'+branch):
        raise ValueError('Upstream branch differs')
    return fetch[0]


def remote_tip(repo, remote, ref):
    rows = git(repo, 'ls-remote', '--refs', remote, ref).splitlines()
    if not rows:
        return '0'*40
    if len(rows) != 1 or rows[0].split()[1] != ref:
        raise ValueError('Unexpected remote ref')
    return rows[0].split()[0]


def layout(repo, key):
    if not re.fullmatch(r'P[0-9]{3,}-[a-zA-Z0-9_.-]+', key):
        raise ValueError('Use a project request key beginning with its P number')
    store = common(repo)/'plan-dev-push'
    if store.is_symlink():
        raise ValueError('Linked request store')
    return store, store/(key+'.json')


def pending_requests(repo,role):
    store=common(repo)/'plan-dev-push'
    if not store.exists():
        return []
    pair,actual=identity(repo)
    if role!=actual:
        return []
    results=[]
    for path in sorted(store.glob('P*.json')):
        data=shared_runtime.read(path)
        if data['branches']!=pair['branches'] or data['paths']!=pair['paths']:
            continue
        row=data['results'].get(role)
        if row and row['status']!='verified':
            results.append(dict(key=data['key'],task=data['task'],role=role,status=row['status']))
    return results


def request(repo, pair, role, args, path):
    if role != 'plan':
        raise ValueError('The plan writer records the user request')
    task = args.key.split('-')[0]
    card = 'docs/planning/plans/'+task+'.md'
    reviewed = git(repo, 'rev-parse', 'HEAD:'+card)
    if plan_cards.parse(git(repo, 'show', 'HEAD:'+card))['preparation'] != '준비 완료':
        raise ValueError('Commit the reviewed plan first')
    roles = ROLES if args.scope == 'both' else (args.scope,)
    branch = pair['branches']['plan']
    url = destination(repo, args.remote, branch)
    data = dict(key=args.key, task=task, card=card, reviewed=reviewed,
                remote=args.remote, url=url, reference=args.reference, roles=list(roles),
                branches=pair['branches'], paths=pair['paths'])
    if not args.reference.strip():
        raise ValueError('Reference the actual single push request')
    if path.exists():
        old = shared_runtime.read(path)
        if any(old.get(k)!=v for k,v in data.items()):
            raise ValueError('Request key already names a different scope')
        return old
    data['results'] = {r:dict(status='pending') for r in roles}
    try:
        refs = git(repo,'ls-remote','--heads',args.remote)
    except ValueError:
        refs = None
    if refs is not None:
        heads = {line.split()[1]:line.split()[0] for line in refs.splitlines()}
        data['initial'] = {r:heads.get('refs/heads/'+pair['branches'][r],'0'*40) for r in roles}
    shared_runtime.write(path, data)
    return data


def controls(repo):
    raw = subprocess.check_output([*shared_runtime.child(repo,'work_queue'),'--owner','all','--json'],cwd=repo)
    queue = json.loads(raw)
    if queue.get('owner') != 'all' or queue.get('branch') != git(repo,'branch','--show-current'):
        raise ValueError('Cannot verify role controls in this worktree')
    if queue.get('paused_sessions') or queue.get('pending_decisions'):
        raise ValueError('A pause or OPEN decision requires review')


def review(repo, pair, role, data):
    if role not in data['roles'] or data['branches'] != pair['branches'] or data['paths'] != pair['paths']:
        raise ValueError('Role or project binding differs')
    branch = pair['branches'][role]
    remote = data['remote']
    if destination(repo, remote, branch) != data['url']:
        raise ValueError('Configured remote destination changed')
    controls(repo)
    if git(repo, 'status', '--porcelain'):
        raise ValueError('Review and commit only in-scope work before pushing')
    head = git(repo, 'rev-parse', 'HEAD')
    card = data['card']
    if role == 'dev':
        baseline = json.loads(git(repo,'show',head+':.harness/adopted-plan.json'))['commit']
        if git(repo,'rev-parse',baseline+':'+card) != data['reviewed']:
            raise ValueError('Requested card has not been adopted')
        if not result_inbox.completed_card(repo, head, card):
            raise ValueError('Requested dev work has not reached a verified completion commit')
    elif git(repo,'rev-parse',head+':'+card) != data['reviewed']:
        raise ValueError('Reviewed plan changed')
    ref = 'refs/heads/'+branch
    old = remote_tip(repo,remote,ref)
    result=data['results'][role]
    expected=data.get('initial',{}).get(role)
    if expected is not None and old != expected and old not in (result.get('target'),result.get('observed')):
        raise ValueError('Remote ref changed since this request. Preserve it and review a new request.')
    if expected is None and old != '0'*40:
        tracked=git(repo,'rev-parse','--verify','refs/remotes/'+remote+'/'+branch,optional=True)
        if tracked!=old and old!=result.get('target'):
            raise ValueError('Remote branch ownership could not be verified after offline setup')
    base = pair['base'] if old == '0'*40 else old
    git(repo,'merge-base','--is-ancestor',base,head)
    if old == '0'*40:
        # The base history must already be published at this destination.
        tips = git(repo,'ls-remote','--heads',remote).splitlines()
        if not any(subprocess.run(['git','merge-base','--is-ancestor',base,t.split()[0]],
                                  cwd=repo,capture_output=True).returncode==0 for t in tips):
            raise ValueError('Cannot establish an already published personal base')
    commits = git(repo,'rev-list','--reverse',base+'..'+head).splitlines()
    changes = [git(repo,'show','--format=%H %s','--name-status','-m',sha) for sha in commits]
    material = [data['key'],role,remote,data['url'],ref,old,head,commits]
    token = hashlib.sha256(json.dumps(material).encode()).hexdigest()
    return dict(target=head,expected=old,ref=ref,review=token,history=changes)


def check_hook(repo, key, sha, ref, old, remote_args):
    pair,role = identity(repo)
    _,path = layout(repo,key)
    data = shared_runtime.read(path)
    item = data['results'][role]
    if (remote_args != [data['remote'], data['url']] or item.get('status') != 'sending' or item.get('target') != sha or
        item.get('expected') != old or item.get('ref') != ref or
        ref != 'refs/heads/'+pair['branches'][role] or role not in data['roles'] or
        destination(repo,data['remote'],pair['branches'][role]) != data['url']):
        raise ValueError('Push does not match the reserved remote ref transaction')
    if git(repo,'rev-parse','HEAD') != sha or git(repo,'status','--porcelain'):
        raise ValueError('Worktree changed after reviewing the push')
    controls(repo)


def push_with_hooks(repo, remote, item, hook_dir, legacy, key):
    cmd=['git','-c','push.followTags=false','-c','push.recurseSubmodules=no']
    env=dict(os.environ,PLAN_DEV_PUSH_REQUEST=key)
    with tempfile.TemporaryDirectory(prefix='personal-push-') as tmp:
        if legacy:
            # Older managed hooks call the same guard but discard Git's two
            # arguments. Forward them for this transaction and chain every
            # other configured hook at its original path.
            hooks=Path(tmp)
            current=(repo/hook_dir).resolve()
            for original in current.iterdir():
                if original.name!='pre-push' and original.is_file() and os.access(original,os.X_OK):
                    wrapper=hooks/original.name
                    wrapper.write_text('#!/bin/sh\nexec '+shlex.quote(str(original))+' "$@"\n')
                    wrapper.chmod(0o700)
            entry=common(repo)/shared_runtime.STORE/'entry.py'
            if not entry.is_file():
                raise ValueError('Configure the shared runtime before using a legacy pre-push hook')
            guard=[sys.executable,'-B',str(entry),'--repo',str(repo),'contract_guard','pre-push']
            wrapper=hooks/'pre-push'
            wrapper.write_text('#!/bin/sh\nexec '+shlex.join(guard)+' "$@"\n')
            wrapper.chmod(0o700)
            cmd.extend(['-c','core.hooksPath='+str(hooks)])
        cmd.extend(['push','--porcelain',remote,item['target']+':'+item['ref']])
        subprocess.run(cmd,cwd=repo,env=env,check=True)


def publish(repo, pair, role, args, path, data):
    previous = data['results'][role]
    if previous.get('status') == 'verified':
        if destination(repo,data['remote'],pair['branches'][role]) != data['url']:
            raise ValueError('Configured remote destination changed')
        observed = remote_tip(repo,data['remote'],previous['ref'])
        git(repo,'merge-base','--is-ancestor',previous['target'],observed)
        return
    item = review(repo,pair,role,data)
    if previous.get('target') and previous['target'] != item['target']:
        raise ValueError('This request already reserved a different exact target')
    if item['review'] != args.review:
        raise ValueError('Review the current outgoing commits and remote ref again')
    hook_dir = git(repo,'config','--get','core.hooksPath',optional=True)
    bridge = common(repo)/shared_runtime.STORE/'hooks'
    hook = repo/'.githooks/pre-push'
    expected_hook = b'#!/bin/sh\nset -eu\nexec python3 scripts/contract_guard.py pre-push "$@"\n'
    legacy_hook = expected_hook.replace(b' "$@"',b'')
    allowed_hooks = (expected_hook,legacy_hook)
    if (hook_dir not in ('.githooks',str(bridge)) or hook.is_symlink() or not os.access(hook,os.X_OK)
        or hook.read_bytes() not in allowed_hooks):
        raise ValueError('Integrate the existing pre-push hook before using the one-request guard')
    guard = repo/'scripts/contract_guard.py'
    # The actual checkout guard must implement the reservation or dispatch through
    # the verified shared runtime that supplies it.
    raw_guard = guard.read_bytes()
    if b'pair_push.check_hook(' not in raw_guard and not (
            b'from shared_runtime import direct' in raw_guard and os.environ.get('PLAN_DEV_RUNTIME_PIN')):
        if hook_dir != str(bridge) or not os.environ.get('PLAN_DEV_RUNTIME_PIN'):
            raise ValueError('Upgrade the managed pre-push guard before using one-request authorization')
    data['results'][role] = {k:v for k,v in item.items() if k != 'history'}
    result=data['results'][role]
    result['status']='sending'
    data.setdefault('attempts',[]).append(dict(role=role,target=item['target'],expected=item['expected'],ref=item['ref']))
    shared_runtime.write(path,data)
    if item['expected'] != item['target']:
        push_with_hooks(repo,data['remote'],item,hook_dir,hook.read_bytes()==legacy_hook,args.key)
    result['observed']=remote_tip(repo,data['remote'],item['ref'])
    git(repo,'merge-base','--is-ancestor',item['target'],result['observed'])
    result['status']='verified'
    shared_runtime.write(path,data)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    create=sub.add_parser('request')
    create.add_argument('--remote', required=True)
    create.add_argument('--reference', required=True)
    create.add_argument('--scope',choices=('both',*ROLES),default='both')
    for cmd in (create,sub.add_parser('status'),sub.add_parser('inspect'),sub.add_parser('publish')):
        cmd.add_argument('key')
        if cmd.prog.endswith(' publish'):
            cmd.add_argument('--review',required=True)
    args=p.parse_args()
    repo=Path(git(Path.cwd(),'rev-parse','--show-toplevel')).resolve()
    pair,role=identity(repo)
    store,path=layout(repo,args.key)
    store.mkdir(mode=0o700,exist_ok=True)
    with (store/(args.key+'.lock')).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if args.command=='request':
            data=request(repo,pair,role,args,path)
        else:
            data=shared_runtime.read(path)
            if args.command=='inspect':
                try:
                    snapshot = review(repo,pair,role,data)
                except (OSError,ValueError,subprocess.SubprocessError) as error:
                    if role in data['results']:
                        data['results'][role]['detail']=str(error)
                        shared_runtime.write(path,data)
                    raise
                print(json.dumps(snapshot,indent=2))
                return
            if args.command=='publish':
                if role not in data['roles']:
                    raise ValueError('Role outside requested scope')
                was_verified = data['results'][role].get('status') == 'verified'
                try:
                    publish(repo,pair,role,args,path,data)
                except (OSError,ValueError,subprocess.SubprocessError) as error:
                    data['results'][role].update(status='verified' if was_verified else 'pending',detail=str(error))
                    shared_runtime.write(path,data)
                    raise
        print(json.dumps(data['results'],indent=2))


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as error:
        sys.exit(str(error))
