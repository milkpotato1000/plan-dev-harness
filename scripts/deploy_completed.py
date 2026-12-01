#!/usr/bin/env python3
"""Build a release from reviewed single-P patches and exact adopted planning documents."""
if __name__ == '__main__':
    from shared_runtime import skill_command
    skill_command(__file__)

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

import plan_cards
import project_root
import session_handoff
import session_registry as registry

REVIEWS = 'docs/planning/deployments'
RECEIPTS = '.harness/deployed'


def git(repo,*args,raw=False):
    result=subprocess.run(['git','--literal-pathspecs','-C',str(repo),*args],capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors='replace').strip() or 'Git operation failed')
    return result.stdout if raw else result.stdout.decode().strip()


def setting(repo,key):
    result=subprocess.run(['git','-C',str(repo),'config','--get',key],text=True,capture_output=True)
    if result.returncode not in (0,1):
        raise ValueError('Cannot read '+key)
    return result.stdout.strip()


def paths(repo,rev,prefix):
    return git(repo,'ls-tree','-rz','--name-only',rev,'--',prefix,raw=True).decode().split('\0')[:-1]


def content(repo,rev,path):
    return git(repo,'show',rev+':'+path,raw=True)


def entry(repo,rev,path):
    return git(repo,'ls-tree','-z',rev,'--',path,raw=True).split(b'\t',1)[0]


def exact(repo,sha,tip):
    if not re.fullmatch('[a-f0-9]{40}',sha):
        raise ValueError('Full commit required')
    git(repo,'merge-base','--is-ancestor',sha,tip)
    if git(repo,'cat-file','-t',sha)!='commit':
        raise ValueError('Expected a commit')


def describe(repo,sha):
    parents=git(repo,'rev-list','--parents','-n','1',sha).split()
    if len(parents)!=2 or parents[0]!=sha:
        raise ValueError('Implementation must be one exact non-merge commit')
    diff=git(repo,'diff','--no-ext-diff','--no-textconv','--no-renames','--binary','--full-index',parents[1],sha,raw=True)
    names=git(repo,'diff','--no-renames','--name-only','-z',parents[1],sha,raw=True).decode().split('\0')[:-1]
    return dict(commit=sha,paths=names,sha256=hashlib.sha256(diff).hexdigest()),diff


def workflow(binding):
    session_handoff.check_controls({'roles':{r:{'worktree':p} for r,p in binding['paths'].items()}})


def validated(repo,number,manifest,plan,dev):
    adopted=manifest['adopted']
    done=manifest['completion']
    exact(repo,adopted,plan)
    exact(repo,done,dev)
    exact(repo,adopted,done)
    def adoption(ref):
        return json.loads(content(repo,ref,'.harness/adopted-plan.json'))['commit']
    if adoption(done)!=adopted:
        raise ValueError(number+' adoption mismatch')
    card=f'{plan_cards.DIRECTORY}/{number}.md'
    read=lambda ref,path:content(repo,ref,path).decode()
    finished=plan_cards.validate_change(read(adopted,card),read(done,card),lambda path:read(done,path))
    current=plan_cards.parse(read(dev,card))
    if finished['id']!=number or finished['execution']!='완료' or current['execution']!='완료' or current['contract']!=finished['contract']:
        raise ValueError(number+' lacks a matching completed contract')
    docs=[card]+manifest['planning_files']
    for path in docs[1:]:
        if (not path.startswith('docs/planning/') or '..' in PurePosixPath(path).parts or
                path.startswith((plan_cards.DIRECTORY+'/',REVIEWS+'/')) or not entry(repo,adopted,path).startswith(b'100644 blob ')):
            raise ValueError('Invalid adopted planning file '+path)
    if not manifest['implementation'] and manifest.get('planning_only') is not True:
        raise ValueError(number+' requires reviewed implementation or an explicit planning-only review')
    previous=adopted
    patches=[]
    policy=json.loads(content(repo,adopted,'.harness/policy.json'))
    reserved=['.git','.harness','.githooks','docs/planning','docs/progress','docs/verification','personal']+policy['protected_paths']
    for expected in manifest['implementation']:
        sha=expected['commit']
        exact(repo,sha,done)
        exact(repo,previous,sha+'^')
        actual,diff=describe(repo,sha)
        owners=git(repo,'show','-s','--format=%(trailers:key=Harness-P,valueonly)',sha).splitlines()
        if actual!=expected or not actual['paths'] or owners!=[number] or adoption(sha+'^')!=adopted:
            raise ValueError(number+' implementation attribution or reviewed patch differs: '+sha)
        for path in actual['paths']:
            if any(path==r or path.startswith(r+'/') for r in reserved):
                raise ValueError(number+' mixed implementation/governance change: '+path)
        patches.append((actual,diff))
        previous=sha
    tagged=git(repo,'log','--first-parent','--format=%H','--fixed-strings','--grep=Harness-P: '+number,adopted+'..'+done)
    for sha in tagged.splitlines():
        owners=git(repo,'show','-s','--format=%(trailers:key=Harness-P,valueonly)',sha).splitlines()
        if number in owners and sha not in {spec['commit'] for spec,_ in patches}:
            raise ValueError(number+' has an unreviewed or mixed implementation commit: '+sha)
    return finished['depends_on'],docs,patches


def build(repo,candidate,base,plan,dev):
    existing=set(paths(repo,base,RECEIPTS))
    done={}
    for card in paths(repo,dev,plan_cards.DIRECTORY):
        if not plan_cards.CARD.fullmatch(card):
            continue
        number=Path(card).stem
        receipt=f'{RECEIPTS}/{number}.json'
        if receipt in existing:
            review=f'{REVIEWS}/{number}.json'
            if entry(repo,plan,review) and json.loads(content(repo,base,receipt))!=json.loads(content(repo,plan,review)):
                raise ValueError(number+' already deployed with a different review')
            continue
        if plan_cards.parse(content(repo,dev,card).decode())['execution']=='완료':
            # Older full-history releases have no selective receipt. Require both
            # identical committed completion and its actual history in main.
            if entry(repo,base,card)==entry(repo,dev,card):
                last=git(repo,'log','-1','--format=%H',dev,'--',card)
                if git(repo,'merge-base',last,base)==last:
                    existing.add(receipt)
                    continue
            review=f'{REVIEWS}/{number}.json'
            if not entry(repo,plan,review):
                raise ValueError(number+' has no reviewed implementation attribution at '+review)
            manifest=json.loads(content(repo,plan,review))
            done[number]=(manifest,*validated(repo,number,manifest,plan,dev))
    applied=[]
    while done:
        ready=next((n for n,(_,deps,_,_) in done.items() if all(d in applied or f'{RECEIPTS}/{d}.json' in existing for d in deps)),None)
        if ready is None:
            raise ValueError('Missing or cyclic deployment dependency: '+', '.join(done))
        manifest,_,docs,patches=done.pop(ready)
        adopted=manifest['adopted']
        for path in docs:
            before=entry(candidate,'HEAD',path)
            desired=entry(repo,adopted,path)
            if before!=desired and before!=entry(repo,git(repo,'merge-base',base,adopted),path):
                raise ValueError('Planning file conflicts with candidate: '+path)
            git(candidate,'restore','--source',adopted,'--staged','--worktree','--',path)
        for spec,diff in patches:
            for path in spec['paths']:
                staged=git(candidate,'ls-files','--stage','-z','--',path,raw=True)
                old=entry(repo,spec['commit']+'^',path).split()
                if (staged.split(b'\t',1)[0].split()[:2] if staged else []) != (old[::2] if old else []):
                    raise ValueError('Mixed or missing prior change in '+path)
            result=subprocess.run(['git','apply','--index','--binary','-'],cwd=candidate,input=diff,capture_output=True)
            if result.returncode:
                raise ValueError('Patch conflicts for '+ready+': '+result.stderr.decode(errors='replace'))
        receipt=f'{RECEIPTS}/{ready}.json'
        target=candidate/receipt
        if any(p.is_symlink() for p in (target,*target.parents)):
            raise ValueError('Linked receipt path')
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('x') as stream:
            json.dump(manifest,stream,sort_keys=True,indent=2)
            stream.write('\n')
        git(candidate,'add','--',receipt)
        git(candidate,'commit','-qm','Deploy verified '+ready)
        applied.append(ready)
    return applied


def deploy(args):
    release,branch,binding=project_root.layout(args.root)
    repo=release or Path(binding['paths']['plan'])
    remote=setting(repo,'branch.'+branch+'.remote') or 'origin'
    if remote not in git(repo,'remote').splitlines():
        raise ValueError('Configure the release branch remote')
    destination='refs/heads/main'
    upstream=setting(repo,'branch.'+branch+'.merge')
    if upstream and upstream!=destination:
        raise ValueError('Release tracking branch differs')
    if git(repo,'remote','get-url','--push','--all',remote).splitlines()!=[git(repo,'remote','get-url',remote)] or setting(repo,'remote.'+remote+'.mirror').lower()=='true':
        raise ValueError('Verify the unique release remote destination')
    def remote_tip():
        line=git(repo,'ls-remote','--exit-code','--heads',remote,destination).split()
        if len(line)!=2 or line[1]!=destination:
            raise ValueError('Cannot identify remote release branch')
        return line[0]
    def clean():
        if release is None:
            if any(row.get('branch')=='refs/heads/'+branch for row in project_root.personal.worktrees(repo)):
                raise ValueError('Release checkout appeared; re-resolve the project')
            return
        if git(repo,'branch','--show-current')!=branch or git(repo,'status','--porcelain','--untracked-files=all'):
            raise ValueError('Release worktree changed or is dirty')
    common=registry.repository(repo)[1]
    with registry.locked(common/'plan-dev-deploy'):
        clean()
        workflow(binding)
        remote_sha=remote_tip()
        base=git(repo,'rev-parse','HEAD') if release else remote_sha
        if not release:
            print('No release worktree; using observed remote main',base)
            if subprocess.run(['git','cat-file','-e',base+'^{commit}'],cwd=repo,capture_output=True).returncode:
                git(repo,'fetch','--no-tags','--no-write-fetch-head',remote,base)
        state=common/'plan-dev-deploy/pending.json'
        if state.exists():
            pending=registry.read_json(state)
            if pending['remote']!=remote or pending['ref']!=destination:
                raise ValueError('Pending publication targets a different remote')
            if remote_sha==pending['candidate'] and base in (pending['base'],remote_sha):
                if args.publish:
                    if release:
                        git(repo,'merge','--no-overwrite-ignore','--ff-only',remote_sha)
                    state.unlink()
                print('Already published',remote_sha)
                return
            if base!=remote_sha or base!=pending['base']:
                raise ValueError('Pending publication needs reconciliation against '+remote_sha)
        if base!=remote_sha:
            raise ValueError('Remote release branch differs from local HEAD: '+remote_sha)
        plan,dev=(git(binding['paths'][r],'rev-parse','HEAD') for r in ('plan','dev'))
        with tempfile.TemporaryDirectory(prefix='harness-candidate-') as tmp:
            candidate=Path(tmp).resolve()/'candidate'
            git(repo,'clone','--quiet','--no-hardlinks','--no-checkout',str(repo),str(candidate))
            git(candidate,'checkout','-q','--detach',base)
            for key in ('user.name','user.email'):
                value=setting(repo,key)
                if value:
                    git(candidate,'config',key,value)
            included=build(repo,candidate,base,plan,dev)
            if not included:
                print('Nothing to deploy',base)
                return
            sha=git(candidate,'rev-parse','HEAD')
            print(remote,destination,base,'->',sha,'P:',','.join(included),flush=True)
            print(git(candidate,'diff','--no-ext-diff','--stat',base,sha))
            print(git(candidate,'diff','--no-ext-diff','--binary',base,sha,raw=True).decode(errors='backslashreplace'),flush=True)
            if args.verify:
                subprocess.run(args.verify,cwd=candidate,check=True)
                print('PASS',args.verify,flush=True)
            if not args.publish:
                return
            if not args.verify:
                raise ValueError('Select the project verification command with --verify')
            if git(candidate,'rev-parse','HEAD')!=sha or git(candidate,'diff','HEAD','--name-only'):
                raise ValueError('Verification changed candidate')
            clean()
            for path in git(candidate,'diff','--no-renames','--name-only','-z',base,sha,raw=True).decode().split('\0')[:-1]:
                if release and not entry(repo,base,path) and ((repo/path).exists() or (repo/path).is_symlink()):
                    raise ValueError('Local path would be overwritten: '+path)
            workflow(binding)
            if (release and git(repo,'rev-parse','HEAD')!=base) or remote_tip()!=base or any(
                    git(binding['paths'][r],'rev-parse','HEAD')!=tip for r,tip in [('plan',plan),('dev',dev)]):
                raise ValueError('Release inputs changed during verification')
            git(repo,'fetch','--quiet','--no-tags','--no-write-fetch-head',str(candidate),sha)
            registry.atomic_json(state,dict(remote=remote,ref=destination,base=base,candidate=sha))
            result=subprocess.run(['git','push','--no-follow-tags','--recurse-submodules=no',remote,sha+':'+destination],cwd=repo)
            actual=remote_tip()
            if actual!=sha:
                raise ValueError(f'Push exit {result.returncode}, actual remote {actual}; inspect rejection before retry')
            clean()
            if release and git(repo,'rev-parse','HEAD')!=base:
                raise ValueError('Published; local release worktree requires reconciliation')
            if release:
                git(repo,'merge','--no-overwrite-ignore','--ff-only',sha)
            state.unlink()
            print('Published',actual)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',default='.')
    p.add_argument('--describe',metavar='EXACT_IMPLEMENTATION_COMMIT')
    p.add_argument('--publish',action='store_true',help='Use only for the current human release request')
    p.add_argument('--verify',nargs=argparse.REMAINDER,metavar='COMMAND')
    args=p.parse_args()
    if args.describe:
        main,_,binding=project_root.layout(args.root)
        repo=main or Path(binding['paths']['plan'])
        print(json.dumps(describe(repo,args.describe)[0],indent=2))
    else:
        deploy(args)


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as error:
        sys.exit(str(error))
