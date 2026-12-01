#!/usr/bin/env python3
"""Select and verify a clone-local immutable harness runtime."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import shlex
import subprocess
import sys
import tempfile

STORE = 'plan-dev-runtime'
MANIFEST = 'runtime-manifest.json'
PLUGIN = 'plan-dev-harness@plan-dev-tools'
ALIAS = '!f() { python3 -B "$(git rev-parse --path-format=absolute --git-common-dir)/plan-dev-runtime/entry.py" "$@"; }; f'


def git(repo, *args, optional=False):
    p = subprocess.run(['git','-C',str(repo),*args],capture_output=True,text=True)
    if p.returncode and not optional:
        raise ValueError(p.stderr.strip() or 'Git project unavailable')
    return p.stdout.strip()


def locate(repo):
    root = Path(repo).resolve()
    raw = git(root,'rev-parse','--path-format=absolute','--git-common-dir',optional=True)
    if not raw:
        children = [p for p in root.iterdir() if not p.is_symlink() and (p/'.git').exists() and (p/'.harness/policy.json').is_file()]
        groups = {git(p,'rev-parse','--path-format=absolute','--git-common-dir') for p in children}
        if len(groups)!=1:
            raise ValueError('Select the exact checkout or a workspace containing one harness clone')
        root = children[0]
        raw = groups.pop()
    return Path(git(root,'rev-parse','--show-toplevel')).resolve(), Path(raw).resolve()/STORE


def digest(data):
    return hashlib.sha256(data).hexdigest()


def version(value):
    if not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)',value):
        raise ValueError('Invalid release version '+value)
    return tuple(map(int,value.split('.')))


def read(path):
    if path.resolve()!=path or path.is_symlink():
        raise ValueError('Linked runtime path: '+str(path))
    return json.loads(path.read_text())


def write(path, data):
    fd,temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'w') as stream:
            json.dump(data,stream,sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def identifier(v, files):
    return digest(json.dumps([v,files],sort_keys=True).encode())


def verify(base, files):
    if not isinstance(files,dict) or 'shared_runtime.py' not in files:
        raise ValueError('Invalid runtime inventory')
    actual={p.name for p in base.iterdir() if p.name!='__pycache__'}
    if actual!=set(files):
        raise ValueError('Runtime file inventory differs at '+str(base))
    for name,expected in files.items():
        path=base/name
        if not re.fullmatch(r'[a-z_]+\.py',name) or path.resolve()!=path or digest(path.read_bytes())!=expected:
            raise ValueError('Runtime verification failed: '+str(path))


def describe_source(source):
    source=Path(source).resolve()
    v=(source/'VERSION').read_text().strip()
    version(v)
    files=read(source/'assets'/MANIFEST)
    verify(source/'assets/scripts',files)
    return dict(version=v,id=identifier(v,files),files=files)


def source_channel(source):
    source=source.resolve()
    if source.parent.name=='skills' and source.parent.parent.parent.name=='plan-dev-harness':
        versions=source.parent.parent.parent
        if versions.parent.name=='plan-dev-tools' and versions.parent.parent.name=='cache':
            home=versions.parents[3]
            host='claude' if (source.parent.parent/'.claude-plugin/plugin.json').exists() else 'codex'
            # Both manifests may be present. The configuring CLI supplies its own config root.
            if home==Path(os.environ.get('CODEX_HOME',Path.home()/'.codex')).resolve():
                host='codex'
            elif home==Path(os.environ.get('CLAUDE_CONFIG_DIR',Path.home()/'.claude')).resolve():
                host='claude'
            elif not (home/'plugins/installed_plugins.json').exists():
                host='codex'
            return dict(type=host,versions=str(versions),home=str(home))
    return dict(type='manual',source=str(source))


def newer_source(channel, current):
    if channel['type']=='manual':
        source=Path(channel['source'])
        if not source.is_dir():
            return None
        return source if version((source/'VERSION').read_text().strip())>version(current) else None
    versions=Path(channel['versions'])
    if not versions.is_dir() or not any(re.fullmatch(r'\d+\.\d+\.\d+',p.name) and version(p.name)>version(current) for p in versions.iterdir()):
        return None
    env=dict(os.environ)
    if channel['type']=='claude':
        env['CLAUDE_CONFIG_DIR']=channel['home']
        cmd=['claude','plugin','list','--json']
    else:
        env['CODEX_HOME']=channel['home']
        cmd=['codex','plugin','list','--marketplace','plan-dev-tools','--json']
    p=subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=20)
    if p.returncode:
        raise ValueError('Cannot verify updated marketplace installation: '+channel['type'])
    value=json.loads(p.stdout)
    rows=value if channel['type']=='claude' else value['installed']
    matches=[r for r in rows if r.get('id',r.get('pluginId'))==PLUGIN and r.get('enabled')]
    if len(matches)!=1:
        raise ValueError('Updated marketplace plugin is disabled or ambiguous')
    row=matches[0]
    if version(row['version'])<=version(current):
        return None
    directory=versions/row['version']
    if directory.resolve()!=directory or ('installPath' in row and Path(row['installPath']).resolve()!=directory):
        raise ValueError('Marketplace cache identity mismatch')
    source=directory/'skills/plan-dev-harness'
    if (source/'VERSION').read_text().strip()!=row['version']:
        raise ValueError('Cache and runtime versions disagree')
    return source


def locked_update(repo, store, source, register):
    if store.resolve()!=store:
        raise ValueError('Linked runtime store')
    store.mkdir(mode=0o700,exist_ok=True)
    if any((store/name).is_symlink() for name in ('lock','entry.py','active.json','hooks')):
        raise ValueError('Linked runtime control file')
    with (store/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        pointer=store/'active.json'
        state=read(pointer) if pointer.exists() else dict(channels=[])
        entry=describe_source(source)
        current=state.get('active')
        if current and version(entry['version'])==version(current['version']) and entry['id']!=current['id']:
            raise ValueError('Same-version runtime payload conflict')
        alias=git(repo,'config','--get','alias.harness',optional=True)
        if alias and alias!=ALIAS:
            raise ValueError('Preserve the existing git harness alias; resolve the name conflict')
        channel=source_channel(source)
        if register and channel not in state['channels']:
            state['channels'].append(channel)
        if not current or version(entry['version'])>=version(current['version']):
            target=store/entry['id']
            if not target.exists():
                stage=Path(tempfile.mkdtemp(dir=store,prefix='.stage-'))
                try:
                    shutil.copytree(source/'assets/scripts',stage/'scripts',ignore=shutil.ignore_patterns('__pycache__'))
                    verify(stage/'scripts',entry['files'])
                    write(stage/MANIFEST,entry)
                    stage.rename(target)
                finally:
                    if stage.exists():
                        shutil.rmtree(stage)
            if target.resolve()!=target or read(target/MANIFEST)!=entry:
                raise ValueError('Existing immutable runtime metadata differs')
            verify(target/'scripts',entry['files'])
            state['active']=dict(version=entry['version'],id=entry['id'],source=str(source))
        # This stable entry also works from branches that never carried scripts.
        loader=store/'entry.py'
        if not loader.exists():
            with loader.open('xb') as output:
                output.write((source/'assets/scripts/shared_runtime.py').read_bytes())
        if not alias:
            git(repo,'config','--local','alias.harness',ALIAS)
        if register:
            migrate_hooks(repo,store)
        write(pointer,state)
        return state


def preflight(repo, source):
    root,store=locate(repo)
    entry=describe_source(Path(source))
    alias=git(root,'config','--get','alias.harness',optional=True)
    if alias and alias!=ALIAS:
        raise ValueError('Existing git harness alias requires integration')
    pointer=store/'active.json'
    if pointer.exists():
        current=read(pointer)['active']
        if version(entry['version'])==version(current['version']) and entry['id']!=current['id']:
            raise ValueError('Same-version runtime payload conflict')
    return entry


def split_entry(workspace,root):
    path=workspace/'harness'
    if workspace==root or root in workspace.parents or (workspace/'.git').exists():
        return None
    if root.parent!=workspace:
        raise ValueError('Select the exact split workspace')
    raw=('#!/usr/bin/env python3\nimport os,sys\nfrom pathlib import Path\n'
         'root=Path(__file__).resolve().parent/'+repr(root.name)+'\n'
         "os.execvp('git',['git','-C',str(root),'harness',*sys.argv[1:]])\n").encode()
    if path.exists() or path.is_symlink():
        if path.is_symlink():
            raise ValueError('Preserve linked workspace launcher '+str(path))
        before=path.read_bytes()
        if before==raw:
            return None
        # The split bootstrap may already target a different checkout of this same clone.
        for child in workspace.iterdir():
            if (child/'.git').exists() and git(child,'rev-parse','--path-format=absolute','--git-common-dir',optional=True)==git(root,'rev-parse','--path-format=absolute','--git-common-dir'):
                if before==raw.replace(repr(root.name).encode(),repr(child.name).encode()):
                    return None
        if digest(before)!='2915e39cc22c36ae58676af299c203f844d3ce82dd54a10f6d7f9cd3664dfb63':
            raise ValueError('Preserve custom workspace launcher: '+str(path))
    return path,raw


def migrate_hooks(root, store):
    """Route recognized legacy hooks while leaving each checkout's custom hooks authoritative."""
    listing=git(root,'worktree','list','--porcelain','-z')
    trees=[Path(field[9:]) for field in listing.split('\0') if field.startswith('worktree ')]
    scopes=[]
    for tree in trees:
        if not tree.is_dir() or git(tree,'config','--get','core.hooksPath',optional=True)!='.githooks':
            continue
        guard=tree/'scripts/contract_guard.py'
        if not guard.is_file() or b'from shared_runtime import direct' in guard.read_bytes():
            continue
        if not (tree/'.harness/installation.json').is_file():
            continue
        worktree_config=git(tree,'config','--get','extensions.worktreeConfig',optional=True)=='true'
        specific=worktree_config and git(tree,'config','--worktree','--get','core.hooksPath',optional=True)=='.githooks'
        if specific:
            scopes.append((tree,'--worktree'))
        elif git(tree,'config','--local','--get','core.hooksPath',optional=True)=='.githooks':
            scopes.append((root,'--local'))
    if not scopes:
        return
    hooks=store/'hooks'
    hooks.mkdir(mode=0o700,exist_ok=True)
    # Git invokes only its defined hook names. Relay custom executable hooks from the
    # original directory with their arguments and stdin intact.
    names=('applypatch-msg pre-applypatch post-applypatch pre-commit pre-merge-commit '
           'prepare-commit-msg commit-msg post-commit pre-rebase post-checkout post-merge '
           'pre-push pre-receive update proc-receive post-receive post-update reference-transaction '
           'push-to-checkout pre-auto-gc post-rewrite sendemail-validate fsmonitor-watchman '
           'p4-changelist p4-prepare-changelist p4-post-changelist p4-pre-submit post-index-change').split()
    raw=('#!/bin/sh\n[ -x ".githooks/${0##*/}" ] || exit 0\nexec python3 -B '+shlex.quote(str(store/'entry.py'))+
         ' internal-hook "${0##*/}" "$@"\n').encode()
    for name in names:
        path=hooks/name
        if path.exists():
            if path.is_symlink() or path.read_bytes()!=raw:
                raise ValueError('Preserve customized runtime hook: '+str(path))
        else:
            with path.open('xb') as stream:
                stream.write(raw)
            path.chmod(0o755)
    for tree,scope in dict.fromkeys(scopes):
        if git(tree,'config',scope,'--get','core.hooksPath',optional=True)=='.githooks':
            git(tree,'config',scope,'core.hooksPath',str(hooks))


def hook(repo, store, args):
    name,*rest=args
    if not re.fullmatch(r'[a-z-]+',name):
        raise ValueError('Invalid Git hook')
    path=repo/'.githooks'/name
    if not path.is_file() or not os.access(path,os.X_OK):
        return
    managed={'pre-commit':('contract_guard',['check','--target','index']),
             'pre-push':('contract_guard',['pre-push']),
             'post-commit':('result_inbox',['after-commit'])}
    manifest=repo/'.harness/installation.json'
    if name in managed and manifest.exists():
        owned=read(manifest).get('files',{}).get('.githooks/'+name)
        body=path.read_bytes()
        known={
            'pre-commit': b'#!/bin/sh\nset -eu\nexec python3 scripts/contract_guard.py check --target index\n',
            'pre-push': b'#!/bin/sh\nset -eu\nexec python3 scripts/contract_guard.py pre-push\n',
            'post-commit': b'#!/bin/sh\n# Publication is derived from committed history. A notification failure cannot lose the report.\nunset GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX\nexec python3 -B scripts/result_inbox.py after-commit\n'}
        if not path.is_symlink() and owned==digest(body) and body==known[name]:
            if name=='post-commit':
                for variable in ('GIT_DIR','GIT_COMMON_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_PREFIX'):
                    os.environ.pop(variable,None)
            tool,flags=managed[name]
            return run(repo,store,tool,flags+rest if name=='pre-push' else flags)
    os.execv(str(path),[str(path),*rest])


def configure(repo, source):
    root,store=locate(repo)
    launcher=split_entry(Path(repo).resolve(),root)
    preflight(root,source)
    state=locked_update(root,store,Path(source).resolve(),True)
    if launcher:
        with (store/'lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            launcher=split_entry(Path(repo).resolve(),root)
            if launcher:
                path,raw=launcher
                fd,temp=tempfile.mkstemp(dir=path.parent)
                try:
                    with os.fdopen(fd,'wb') as stream:
                        stream.write(raw)
                    os.chmod(temp,0o755)
                    os.replace(temp,path)
                finally:
                    if os.path.exists(temp):
                        os.unlink(temp)
    return state


def active(repo, store):
    state=read(store/'active.json')
    pin=os.environ.get('PLAN_DEV_RUNTIME_PIN','').split(':')
    if len(pin)==2 and pin[0]==digest(os.fsencode(store)):
        ident=pin[1]
    else:
        for channel in state['channels']:
            source=newer_source(channel,state['active']['version'])
            if source:
                state=locked_update(repo,store,source,False)
        ident=state['active']['id']
    if not re.fullmatch('[0-9a-f]{64}',ident):
        raise ValueError('Invalid runtime identity')
    base=store/ident
    meta=read(base/MANIFEST)
    if identifier(meta['version'],meta['files'])!=ident or meta['id']!=ident:
        raise ValueError('Immutable runtime manifest mismatch')
    verify(base/'scripts',meta['files'])
    return meta,base,state


def run(repo, store, tool, args):
    # Git shell aliases export GIT_DIR. With that value, Git invoked via
    # -C scripts can misidentify the scripts directory as the worktree root.
    # The entry has already resolved its checkout. Let child Git commands
    # discover their own worktrees while preserving index and hook input.
    for key in ('GIT_DIR','GIT_COMMON_DIR','GIT_WORK_TREE','GIT_PREFIX'):
        os.environ.pop(key,None)
    meta,base,state=active(repo,store)
    local=repo/'.harness/installation.json'
    installation=read(local) if local.exists() else {}
    if tool=='doctor' or args==['--runtime-info']:
        legacy=[name for name in meta['files'] if name!='shared_runtime.py' and
                (repo/'scripts'/name).is_file() and b'from shared_runtime import direct' not in (repo/'scripts'/name).read_bytes()]
        print(json.dumps(dict(version=meta['version'],runtime=str(base),id=meta['id'],
              checkout=str(repo),legacy_direct_commands=sorted(legacy),installation_version=installation.get('version'),source=state['active']['source'] if meta['id']==state['active']['id'] else 'pinned immutable revision'),indent=2))
        return
    if tool in ('plan','dev'):
        args=[tool,'--root',str(repo),*args]
        tool='project_root'
    elif tool=='deploy':
        args=['--root',str(repo),*args]
        tool='deploy_completed'
    name=tool.removesuffix('.py')+'.py'
    if name not in meta['files'] or name=='shared_runtime.py':
        raise ValueError('Unknown runtime command '+tool)
    # A customized checkout implementation requires local review rather than replacement.
    script=repo/'scripts'/name
    owned=installation.get('files',{}).get('scripts/'+name)
    if script.exists() and (script.is_symlink() or (owned and digest(script.read_bytes())!=owned)):
        raise ValueError('Preserve customized checkout command: '+str(script))
    os.environ['PLAN_DEV_RUNTIME_PIN']=digest(os.fsencode(store))+':'+meta['id']
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(base/'scripts'))
    os.chdir(repo)
    sys.argv=[str(script),*args]
    code=compile((base/'scripts'/name).read_bytes(),str(base/'scripts'/name),'exec')
    exec(code,dict(__name__='__main__',__file__=str(script)))


def child(repo, name):
    """Carry the running revision through nested queue and guard subprocesses."""
    if os.environ.get('PLAN_DEV_RUNTIME_PIN'):
        _,store=locate(repo)
        if (store/'active.json').exists():
            return [sys.executable,'-B',str(store/'entry.py'),'--repo',str(repo),name]
    return [sys.executable,'-B',str(Path(repo)/'scripts'/(name+'.py'))]


def direct(script):
    repo=Path(script).resolve().parents[1]
    root,store=locate(repo)
    if not (store/'active.json').exists():
        if store.exists():
            raise ValueError('Incomplete runtime installation: '+str(store))
        return
    run(root,store,Path(script).name,sys.argv[1:])
    raise SystemExit(0)


def skill_command(script):
    """Keep a source checkout usable as an explicit candidate. Installed skills use the clone selection."""
    package=Path(script).resolve().parents[1]
    if (package/'tests').is_dir() and (package/'tools/package_marketplace.py').is_file():
        return
    args=sys.argv[1:]
    location=Path.cwd()
    for option in ('--repo','--root'):
        if option in args and args.index(option)+1<len(args):
            location=Path(args[args.index(option)+1])
    try:
        repo,store=locate(location)
    except ValueError:
        return
    if (store/'active.json').is_file():
        channel=source_channel(package)
        if channel not in read(store/'active.json')['channels'] and (package/'assets'/MANIFEST).is_file():
            configure(repo,package)
        run(repo,store,Path(script).name,args)
        raise SystemExit(0)
    if store.exists():
        raise ValueError('Incomplete runtime configuration: '+str(store))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',default='.')
    p.add_argument('tool')
    p.add_argument('arguments',nargs=argparse.REMAINDER)
    a=p.parse_args()
    repo,store=locate(a.repo)
    package=Path(__file__).resolve().parents[1]
    if a.tool=='internal-hook':
        return hook(repo,store,a.arguments)
    if a.tool=='configure':
        if not (package/'assets'/MANIFEST).is_file():
            raise ValueError('Configure from the selected installed skill')
        configure(a.repo,package)
        a.tool='doctor'
    run(repo,store,a.tool,a.arguments)


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as error:
        sys.exit(str(error))
