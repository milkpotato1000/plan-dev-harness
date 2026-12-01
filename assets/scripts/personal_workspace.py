#!/usr/bin/env python3
"""Preview or create one personal plan/dev pair in an existing installed clone."""
import shared_runtime
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unicodedata


def git(root, *args, optional=False):
    p = subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True)
    if p.returncode and not optional:
        raise ValueError(p.stderr.strip() or 'Git operation failed')
    return p.stdout.strip()


def common(root):
    return Path(git(root, 'rev-parse', '--path-format=absolute', '--git-common-dir')).resolve()


def profile(root):
    path = common(root) / 'plan-dev-personal.json'
    if path.is_symlink():
        raise ValueError('Refusing linked participation record')
    return json.loads(path.read_text()) if path.is_file() else None


def policy(root, original):
    record = profile(root)
    if record is None:
        local_hooks = [git(root, 'config', scope, '--get', 'core.hooksPath', optional=True)
                       for scope in ('--local', '--worktree')]
        if '.githooks' in local_hooks:
            return original
        branches = {row.get('branch') for row in worktrees(root)}
        if all('refs/heads/' + original[field] in branches
               for field in ('planning_branch', 'development_branch')):
            return original
        return dict(original, planning_branch='', development_branch='')
    root = str(Path(root).resolve())
    branch = git(root, 'branch', '--show-current')
    allowed = any(root == path and branch == record['branches'][role]
                  for role, path in record['paths'].items())
    return dict(original, planning_branch=record['branches']['plan'] if allowed else '',
                development_branch=record['branches']['dev'] if allowed else '')


def folded(name):
    return unicodedata.normalize('NFC', name).casefold()


def overlaps(a, b):
    a, b = folded(a), folded(b)
    return a == b or a.startswith(b + '/') or b.startswith(a + '/')


def checked_path(raw):
    p = Path(raw).expanduser().absolute()
    if '..' in p.parts:
        raise ValueError('Parent traversal is unsupported')
    for part in [*reversed(p.parents), p]:
        if part.is_symlink() and not (sys.platform == 'darwin' and str(part) in ('/tmp','/var')
                                      and part.resolve() == Path('/private'+str(part))):
            raise ValueError('Refusing symlink: '+str(part))
        if part.parent.is_dir() and part != part.parent and any(
                folded(x.name)==folded(part.name) and x.name!=part.name for x in part.parent.iterdir()):
            raise ValueError('Path spelling collides: '+str(part))
    return p.resolve()


def worktrees(root):
    records = git(root, 'worktree', 'list', '--porcelain', '-z').strip('\0').split('\0\0')
    return [dict(line.split(' ', 1) for line in rec.split('\0') if ' ' in line) for rec in records]


def main(argv=None):
    import terminal_start
    import handoff_grant
    p = argparse.ArgumentParser(description=__doc__)
    terminal_start.add_options(p)
    p.add_argument('--connection',choices=('connect','later'))
    p.add_argument('--dev-to-plan', choices=('allow', 'later'))
    p.add_argument('--plan-to-dev', choices=('allow', 'later'))
    p.add_argument('--repo', required=True)
    p.add_argument('--workspace')
    p.add_argument('--personal-name')
    p.add_argument('--plan-branch')
    p.add_argument('--dev-branch')
    p.add_argument('--base-ref', default='HEAD')
    p.add_argument('--connect-existing', action='store_true')
    p.add_argument('--apply', action='store_true')
    a = p.parse_args(argv)
    if a.connection and (a.plan_to_dev or a.dev_to_plan):
        p.error('Choose either paired or directional setup flags')
    repo = checked_path(a.repo)
    if Path(git(repo,'rev-parse','--show-toplevel')).resolve()!=repo:
        raise ValueError('Use the checkout root')
    directory = common(repo)
    record_path = directory/'plan-dev-personal.json'
    saved = profile(repo)
    trees = worktrees(repo)
    if saved:
        if ((a.personal_name and a.personal_name!=saved['name']) or
            any(value and value!=saved['branches'][role] for role,value in [('plan',a.plan_branch),('dev',a.dev_branch)]) or
            (a.workspace and str(checked_path(a.workspace))!=saved.get('workspace'))):
            raise ValueError('Existing personal mapping differs; preserve it')
        for role, path in saved['paths'].items():
            if not any(t.get('worktree')==path and t.get('branch')=='refs/heads/'+saved['branches'][role] for t in trees):
                raise ValueError('Existing mapping changed; review manually')
            print('KEEP',role,path,saved['branches'][role])
        if a.apply:
            import role_connection
            role_connection.setup(repo, a)
        terminal_start.guidance(saved['paths'], saved['branches'], a.host, a.host_observation)
        return
    name = a.personal_name
    if name is None and sys.stdin.isatty():
        name = input('개인 브랜치에 사용할 이름: ').strip()
    if not name or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', name):
        raise ValueError('Supply --personal-name NAME, e.g. mina (letters, digits, _ or -)')
    base = git(repo,'rev-parse','--verify','--end-of-options',a.base_ref+'^{commit}')
    default = json.loads(git(repo,'show',base+':.harness/policy.json'))
    roles = ('plan','dev')
    branches = dict(plan=a.plan_branch,dev=a.dev_branch)
    for role,field in [('plan','planning_branch'),('dev','development_branch')]:
        branches[role] = branches[role] or (default[field] if a.connect_existing else 'personal/'+name+'/'+role)
        if git(repo,'check-ref-format','--branch',branches[role]) != branches[role]:
            raise ValueError('Use a literal branch name')
    if overlaps(*branches.values()):
        raise ValueError('Personal refs overlap')
    workspace = checked_path(a.workspace or repo.parent)
    folder = checked_path(workspace/'personal'/name)
    paths = {role:str(folder/role) for role in roles}
    if a.connect_existing:
        for role in roles:
            hits=[t['worktree'] for t in trees if t.get('branch')=='refs/heads/'+branches[role]]
            if len(hits)!=1 or branches[role]!=default[{'plan':'planning_branch','dev':'development_branch'}[role]]:
                raise ValueError('Existing configured role worktrees must both be present')
            paths[role]=hits[0]
    else:
        if not workspace.is_dir() or folder.exists() or any(checked_path(t['worktree']) in [folder,*folder.parents] for t in trees):
            raise ValueError('Choose an absent personal folder outside every checkout')
        if git(workspace,'rev-parse','--show-toplevel',optional=True):
            raise ValueError('Workspace is inside a checkout')
        if not git(repo,'show',base+':scripts/personal_workspace.py',optional=True):
            raise ValueError('First preview and install/upgrade the harness to 0.2.7 on the planning branch')
        if any(t.get('branch') in ('refs/heads/'+default['planning_branch'],'refs/heads/'+default['development_branch']) and
               Path(t['worktree'])!=repo for t in trees) or (directory/'plan-dev-sessions/config.json').exists():
            raise ValueError('Existing role worktrees or binding: use --connect-existing after review')
        refs=git(repo,'for-each-ref','--format=%(refname:strip=2)','refs/heads','refs/tags').splitlines()
        for tracked in git(repo,'for-each-ref','--format=%(refname:strip=3)','refs/remotes').splitlines():
            refs.append(tracked)
        for remote in git(repo,'remote').splitlines():
            refs.extend(line.split('\trefs/heads/',1)[1] for line in git(repo,'ls-remote','--heads',remote).splitlines())
        if any(overlaps(b,n) for b in branches.values() for n in refs+[default['release_branch'],default['planning_branch'],default['development_branch']]):
            raise ValueError('Requested ref is occupied or reserved')
        for t in trees:
            if git(t['worktree'],'status','--porcelain'):
                raise ValueError('Commit or checkpoint existing work first')
        hooks=Path(git(repo,'rev-parse','--path-format=absolute','--git-path','hooks'))
        if git(repo,'config','--get','core.hooksPath',optional=True) or (hooks.is_dir() and any(x.is_file() and not x.name.endswith('.sample') for x in hooks.iterdir())):
            raise ValueError('Existing hooks need integration; personal setup will not replace them')
        if git(repo,'config','--local','--get','core.worktree',optional=True) or git(repo,'config','--local','--get','core.bare',optional=True)=='true':
            raise ValueError('Explicit core.worktree/bare configuration needs integration')
    print('BASE',a.base_ref,base)
    for role in roles:
        upstream=git(repo,'for-each-ref','--format=%(upstream)','refs/heads/'+branches[role]) or 'none'
        print(role,paths[role],branches[role],'upstream:',upstream,'hooks:', 'preserve' if a.connect_existing else 'worktree .githooks')
    data=dict(schema_version=1,name=name,workspace=str(workspace),base=base,branches=branches,paths=paths,legacy=a.connect_existing)
    if not a.apply:
        print('적용 후 실제 역할 경로의 터미널 시작 안내가 표시됩니다.')
        print('Preview only. Repeat with --personal-name ' + name + ' and --apply.')
        return
    with record_path.with_suffix('.lock').open('x') as lock:
        try:
            if record_path.exists():raise ValueError('Mapping already created')
            if not a.connect_existing:
                create(repo,directory,folder,data,record_path)
            else:
                write_record(record_path,data)
        finally:
            Path(lock.name).unlink()
    import role_connection
    role_connection.setup(repo, a)
    terminal_start.guidance(paths, branches, a.host, a.host_observation)


def write_record(path,data):
    with path.open('x') as f:
        os.fchmod(f.fileno(),0o600)
        json.dump(data,f,indent=2)
        f.write('\n')


def create(repo,directory,folder,data,record_path):
    made=[]; created_parent=not folder.parent.exists()
    old_ext=git(repo,'config','--local','--get','extensions.worktreeConfig',optional=True)
    changed_ext=False
    folder.mkdir(parents=True)
    try:
        for role in ('plan','dev'):
            path=Path(data['paths'][role]);branch=data['branches'][role]
            git(repo,'worktree','add','--no-track','-b',branch,str(path),data['base'])
            made.append((path,branch))
            if role=='plan':
                isolate_history(path,data['base'])
                git(path,'commit','--allow-empty','-m','Initialize private plan history from reviewed base')
        plan,dev=(Path(data['paths'][role]) for role in ('plan','dev'))
        sha=git(plan,'rev-parse','HEAD')
        git(dev,'merge','--ff-only',sha)
        write_record(record_path,data)
        subprocess.run([*shared_runtime.child(dev,'contract_guard'),'adopt',sha,'--review-reference','Personal bootstrap, infrastructure only'],cwd=dev,check=True)
        git(dev,'add','.harness/adopted-plan.json')
        git(dev,'commit','-m','Adopt initial private plan baseline')
        if old_ext.lower()!='true':
            git(repo,'config','--local','extensions.worktreeConfig','true');changed_ext=True
        for path,_ in made:git(path,'config','--worktree','core.hooksPath','.githooks')
    except BaseException:
        if record_path.is_file() and profile(repo)==data:record_path.unlink()
        for path,branch in reversed(made):
            tip=git(path,'rev-parse','HEAD',optional=True)
            # These are freshly created, exclusively owned setup worktrees.
            git(repo,'worktree','remove','--force',str(path))
            git(repo,'update-ref','-d','refs/heads/'+branch,tip)
        if changed_ext:
            if old_ext:git(repo,'config','--local','extensions.worktreeConfig',old_ext)
            else:git(repo,'config','--local','--unset','extensions.worktreeConfig')
        folder.rmdir()
        if created_parent and not any(folder.parent.iterdir()):folder.parent.rmdir()
        raise


def isolate_history(plan,base):
    # Preserve inherited records in the private branch as well as its ancestor.
    locations=['docs/planning/plans/P*.md','docs/planning/work-queue.json','docs/planning/queue-progress',
               'docs/progress/queue','docs/progress/sessions','docs/progress/handoffs',
               'docs/feedback/dev','docs/planning/decision-scopes','docs/planning/request-decisions']
    raw=subprocess.check_output(['git','ls-files','-z','--',*locations],cwd=plan)
    for name in os.fsdecode(raw).split('\0'):
        if not name:continue
        target=checked_path(plan/'.harness/history'/base/name)
        target.parent.mkdir(parents=True,exist_ok=True)
        git(plan,'mv','--',name,str(target.relative_to(plan)))


if __name__=='__main__':
    try:main()
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        print('Personal setup:',exc,file=sys.stderr);sys.exit(1)
