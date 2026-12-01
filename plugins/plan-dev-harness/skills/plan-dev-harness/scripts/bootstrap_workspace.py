#!/usr/bin/env python3
"""Create a new local-only nested workspace; preview by default, never publish."""
import argparse
from pathlib import Path
import re
import shlex
import subprocess
import sys

BASE = Path(__file__).resolve().parents[1]


def run(*cmd, cwd=None):
    result = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or result.stdout.strip())
    return result.stdout.strip()


def main():
    if "--repo" in sys.argv[1:]:
        import personal_workspace
        return personal_workspace.main()
    import terminal_start
    import handoff_grant
    p = argparse.ArgumentParser(description=__doc__)
    terminal_start.add_options(p)
    p.add_argument('--connection',choices=('connect','later'))
    p.add_argument('--dev-to-plan', choices=('allow', 'later'))
    p.add_argument('--plan-to-dev', choices=('allow', 'later'))
    p.add_argument('--target', choices=('inspect','new','current','cancel'))
    p.add_argument('--directory', default='.', help='Selected directory or parent for a new project')
    p.add_argument('--confirm-path', help='Exact absolute target shown in preview')
    p.add_argument('--personal-name')
    p.add_argument('--parent')
    p.add_argument('--name')
    p.add_argument('--plan-branch', default='plan')
    p.add_argument('--dev-branch', default='dev')
    p.add_argument('--release-branch', default='main')
    p.add_argument('--author-name')
    p.add_argument('--author-email')
    p.add_argument('--apply', action='store_true')
    a = p.parse_args()
    if a.connection and (a.plan_to_dev or a.dev_to_plan):
        p.error('Choose either paired or directional setup flags')
    import setup_target
    if a.target:
        selection = setup_target.select(a)
        if selection is None:
            return
        parent, root, existing = selection
    else:
        if not a.parent or not a.name:
            p.error('Select --target inspect/new/current or supply --parent and --name')
        parent = Path(a.parent).expanduser().resolve()
        root = parent / a.name
        existing = False
    name_pattern = setup_target.PROJECT_NAME if a.target else r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}'
    if not re.fullmatch(name_pattern, a.name):
        raise ValueError('Use a short project name containing letters, digits, hyphens or underscores')
    if not parent.is_dir():
        raise ValueError('Parent directory must exist')
    # Do not silently create nested repositories in another checkout.
    probe = subprocess.run(['git','-C',str(parent),'rev-parse','--show-toplevel'], capture_output=True)
    if probe.returncode == 0:
        raise ValueError('Choose a parent outside an existing Git worktree')
    branches = (a.plan_branch,a.dev_branch,a.release_branch)
    if len(set(branches)) != 3:
        raise ValueError('Branches must be distinct')
    for branch in branches:
        run('git','check-ref-format','--branch',branch)
    if bool(a.author_name) != bool(a.author_email):
        raise ValueError('Supply both author fields or neither; global identity is never changed')
    if not existing and (root.exists() or root.is_symlink()):
        raise ValueError('Destination must be absent; existing work is never replaced')
    hook = subprocess.run(['git','config','--get','core.hooksPath'],cwd=parent,capture_output=True,text=True)
    if hook.returncode == 0:
        raise ValueError('A parent/global hooksPath exists; integrate it manually before bootstrap')
    if not a.author_name:
        run('git','var','GIT_AUTHOR_IDENT',cwd=parent)
        run('git','var','GIT_COMMITTER_IDENT',cwd=parent)
    root_main = bool(a.target) and (not existing or not any(root.iterdir()))
    primary = root if root_main else root / (a.name + '_main')
    role_parent = root / 'personal' / a.personal_name if a.target else root
    plan = role_parent / ('plan' if a.target else a.name + '_plan')
    dev = role_parent / ('dev' if a.target else a.name + '_dev')
    destinations = [root/'AGENTS.md', root/'CLAUDE.md', primary, plan, dev]
    if not root_main:
        destinations.append(root/'harness')
    if root_main:
        destinations.remove(primary)
    if a.target:
        destinations.append(role_parent)
    for path in destinations:
        setup_target.available(path)
        print('CREATE', path)
    print('REFS', a.release_branch, a.plan_branch, a.dev_branch)
    print('Create initial infrastructure commit, exact dev adoption, then activate local Git hooks. No remotes/push.')
    if not a.apply:
        print('적용 후 실제 역할 경로의 터미널 시작 안내가 표시됩니다.')
        print('Preview only; repeat with --apply.')
        return
    if existing:
        if root_main and any(root.iterdir()):
            raise ValueError('Selected empty directory changed before apply')
        if setup_target.inspect(root)[0] or setup_target.personal.checked_path(root) != root:
            raise ValueError('Selected target changed before apply')
        for path in destinations:
            setup_target.available(path)
    else:
        root.mkdir()
    if a.target:
        role_parent.mkdir(parents=True)
    if not root_main:
        if (root/'harness').exists():
            raise ValueError('Preserve existing workspace harness entry')
        primary.mkdir()

    run('git','init','-b',a.release_branch,str(primary))
    if a.author_name:
        run('git','config','user.name',a.author_name,cwd=primary)
        run('git','config','user.email',a.author_email,cwd=primary)
    run(sys.executable,str(BASE/'scripts/install_harness.py'),'--repo',str(primary),
        '--plan-branch',a.plan_branch,'--dev-branch',a.dev_branch,'--release-branch',a.release_branch,
        '--protect','docs/planning','--protect','docs/architecture','--agent','both','--apply')
    workspace=(BASE/'assets/workspace/AGENTS.md.template').read_text()
    if a.target:
        for role,path in [('plan',plan),('dev',dev)]:
            workspace = workspace.replace('{{PROJECT}}_'+role, str(path.relative_to(root)))
    for key,value in {'PROJECT':a.name,'PLAN_BRANCH':a.plan_branch,'DEV_BRANCH':a.dev_branch,
        'RELEASE_BRANCH':a.release_branch,'PLAN_DIR_QUOTED':shlex.quote(str(plan.relative_to(root))),
        'DEV_DIR_QUOTED':shlex.quote(str(dev.relative_to(root)))}.items():
        workspace=workspace.replace('{{'+key+'}}',value)
    if root_main:
        workspace = workspace.replace(a.name+'_main/', './').replace('It is a workspace container;', 'The root is the release checkout;')
    else:
        with (root/'AGENTS.md').open('x') as stream:
            stream.write(workspace)
        with (root/'CLAUDE.md').open('x') as stream:
            stream.write('@AGENTS.md\n')
    (primary/'docs/process/workspace-AGENTS.md').write_text(workspace)
    (primary/'README.md').write_text('# '+a.name+'\n\nProject workspace initialized; no product work is approved.\n')
    (primary/'.gitignore').write_text('__pycache__/\n*.pyc\n.venv/\n.DS_Store\n')
    if root_main:
        with (primary/'.gitignore').open('a') as stream:
            stream.write('/personal/\n')
    run('git','add','harness','AGENTS.md','CLAUDE.md','README.md','.gitignore','.harness','.githooks','scripts','docs',cwd=primary)
    run('git','commit','-m','Initialize plan/dev infrastructure',cwd=primary)
    sha=run('git','rev-parse','HEAD',cwd=primary)
    run('git','worktree','add','-b',a.plan_branch,str(plan),sha,cwd=primary)
    run('git','worktree','add','-b',a.dev_branch,str(dev),sha,cwd=primary)
    run(sys.executable,'scripts/contract_guard.py','adopt',sha,'--review-reference','Local workspace bootstrap infrastructure only; no product approval',cwd=dev)
    run('git','add','.harness/adopted-plan.json',cwd=dev)
    run('git','commit','-m','Record initial plan adoption',cwd=dev)
    if a.target:
        run('git','config','--local','extensions.worktreeConfig','true',cwd=primary)
        for path in (plan, dev):
            run('git','config','--worktree','core.hooksPath','.githooks',cwd=path)
    else:
        run(sys.executable,'scripts/contract_guard.py','install',cwd=dev)
    run(sys.executable,'scripts/contract_guard.py','check',cwd=dev)
    if a.target:
        personal = setup_target.personal
        mapping = dict(schema_version=1, name=a.personal_name, workspace=str(root), base=sha,
                       branches=dict(plan=a.plan_branch, dev=a.dev_branch),
                       paths=dict(plan=str(plan), dev=str(dev)), legacy=False)
        personal.write_record(personal.common(primary)/'plan-dev-personal.json', mapping)
    import role_connection
    role_connection.setup(plan, a)
    if not root_main:
        wrapper=root/'harness'
        with wrapper.open('x') as stream:
            stream.write('#!/usr/bin/env python3\nimport os,sys\nfrom pathlib import Path\n'
                         'root=Path(__file__).resolve().parent/'+repr(primary.name)+'\n'
                         "os.execvp('git',['git','-C',str(root),'harness',*sys.argv[1:]])\n")
        wrapper.chmod(0o755)
    print('Created',root,'adopted plan',sha)
    if a.target:
        print('첫 plan 대화를 유지하거나 기획 맥락을 인계하세요. 데스크톱 연결 안내: references/first-session.md')
    print('루트 역할 확인: python3', (primary/'scripts/project_root.py'), 'plan 또는 dev')
    terminal_start.guidance({'plan': plan, 'dev': dev}, {'plan': a.plan_branch, 'dev': a.dev_branch},
                            a.host, a.host_observation)


if __name__ == '__main__':
    try:
        main()
    except (ValueError,OSError) as exc:
        print('FAIL:',exc,'\nIf creation began, partial files are preserved for inspection.',file=sys.stderr)
        sys.exit(1)
