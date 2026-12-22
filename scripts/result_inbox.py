#!/usr/bin/env python3
"""Read committed dev reports across linked worktrees and record plan review decisions."""
if __name__ == '__main__':
    from shared_runtime import skill_command
    skill_command(__file__)

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import handoff_grant as grants
import session_registry as registry
import plan_cards

REPORTS = 'docs/feedback/dev'
LEDGER = 'docs/planning/reviews/user-reviews'
CARDS = 'docs/planning/plans'
CARD = re.compile(r'docs/planning/plans/(P[0-9]{3,})\.md\Z')
RESULT = re.compile(r'docs/feedback/dev/(?:reviews/(P[0-9]{3,})[A-Za-z0-9_.-]*|(P[0-9]{3,})-decision-[A-Za-z0-9_-]+)\.md\Z')
KEY = re.compile(r'P[0-9]{3,}(?:[-_.][A-Za-z0-9_-]+)*\Z')


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def active(repo, role):
    grant = grants.result_choice(repo)
    if grant['choice'] != 'allow' or Path(grant['pair']['paths'][role]) != Path(repo).resolve():
        raise ValueError('Result reporting requires this role and an active clone-local grant')
    return grant


def completed_card(repo, commit, path):
    raw = git(repo,'show',commit+':'+path)
    card = plan_cards.parse(raw.decode())
    if card['execution'] != '완료':
        return None
    def evidence(name):
        if not git(repo,'ls-tree',commit,'--',name).startswith(b'100644 blob '):
            raise ValueError('Expected committed verification file '+name)
        return git(repo,'show',commit+':'+name)
    plan_cards.validate_execution(card,evidence)
    latest = {e['criterion']:e for e in card['events'] if e['criterion']!='STATE'}
    artifacts = {e['evidence']:hashlib.sha256(evidence(e['evidence'])).hexdigest() for e in latest.values()}
    digest = hashlib.sha256(raw).hexdigest()
    version = hashlib.sha256(json.dumps([path,digest,artifacts],sort_keys=True).encode()).hexdigest()
    return dict(key=card['id']+'-completion',task=card['id'],commit=commit,document=path,sha256=digest,
                version=version,artifacts=artifacts,scope=list(latest),kind='result')


def history(repo, grant, single=None):
    branch = grant['pair']['branches']['dev']
    base = grant['baseline']
    tip = git(repo, 'rev-parse', 'refs/heads/'+branch).decode().strip()
    if subprocess.run(['git','-C',str(repo),'merge-base','--is-ancestor',base,tip]).returncode:
        raise ValueError('Dev history no longer matches the result grant')
    if single:
        if single != tip or base == tip:
            return []
        commits = [tip]
    else:
        commits = git(repo,'rev-list','--reverse','--first-parent',base+'..'+tip,'--',REPORTS,CARDS).decode().split()
    rows = []
    for commit in commits:
        paths = git(repo,'diff','--name-only','--no-renames','--diff-filter=AM',commit+'^1',commit,'--',REPORTS,CARDS).decode().splitlines()
        reported = {m.group(1) for p in paths if (m := RESULT.fullmatch(p)) and m.group(1)}
        for path in paths:
            card_match = CARD.fullmatch(path)
            if card_match and card_match[1] not in reported:
                packet = completed_card(repo,commit,path)
                if packet:
                    rows.append(packet)
                continue
            match = RESULT.fullmatch(path)
            if not match:
                continue
            number = match.group(1) or match.group(2)
            if not git(repo,'ls-tree',commit,'--',path).startswith(b'100644 blob '):
                continue
            raw = git(repo,'show',commit+':'+path)
            body = raw.decode()
            if match.group(2) and '> 상태: OPEN' not in body.splitlines():
                continue
            material = hashlib.sha256(raw).hexdigest()
            keys = re.findall(r'^Request-Key: (.+)$',body,re.M)
            key = keys[0] if keys else Path(path).stem
            if len(keys)>1 or not KEY.fullmatch(key) or re.match(r'P[0-9]+',key)[0]!=number:
                raise ValueError('Invalid result request key in '+path)
            scope = re.search(r'^Verification-Scope: (.+)$',body,re.M)
            packet = dict(key=key,task=number,commit=commit,document=path,sha256=material,
                          scope=scope[1] if scope else 'See the committed report for verification scope and limits.',
                          kind='decision' if match.group(2) else 'result')
            packet['version'] = hashlib.sha256((key+'\n'+path+'\n'+material).encode()).hexdigest()
            rows.append(packet)
    return rows


def ledger_path(repo, key):
    if not KEY.fullmatch(key):
        raise ValueError('Invalid request key')
    path = Path(repo).resolve()/LEDGER/(key+'.inbox.json')
    if path.resolve()!=path or path.is_symlink():
        raise ValueError('Linked review ledger')
    return path


def entries(path):
    return registry.read_json(path) if path.exists() else []


def inspect(repo, role, key=None):
    grant = active(repo,role)
    plan = Path(grant['pair']['paths']['plan'])
    rows = history(repo,grant)
    if key:
        rows = [r for r in rows if r['key']==key]
    for row in rows:
        path = ledger_path(plan,row['key'])
        if role=='dev':
            rel=path.relative_to(plan).as_posix()
            data=json.loads(git(plan,'show','HEAD:'+rel)) if git(plan,'ls-tree','HEAD','--',rel) else []
        else:
            data=entries(path)
        actions=[e for e in data if e['version']==row['version'] and e['epoch']==grant['epoch']]
        row['review']=actions
    return rows


def open_question(repo, epoch):
    """The plan worktree contains one interview ledger per common question key."""
    pending = []
    for file in sorted((Path(repo)/LEDGER).glob('*.inbox.json')):
        by_version = {}
        for event in entries(ledger_path(repo, file.name[:-len('.inbox.json')])):
            if event['epoch'] != epoch:
                continue
            identity = (event['epoch'], event['version'])
            if event['mode'] == 'ask':
                by_version[identity] = event
            elif event['mode'] in ('answer', 'reuse'):
                by_version.pop(identity, None)
        pending.extend(by_version.values())
    return min(pending, key=lambda event: event['at']) if pending else None


def process(repo, key, version, mode, note):
    with registry.locked(grants.location(repo)):
        grant=active(repo,'plan')
        rows=history(repo,grant)
        row=next((r for r in reversed(rows) if r['key']==key and r['version']==version),None)
        if not row:
            raise ValueError('Unknown committed result version')
        path=ledger_path(repo,key)
        path.parent.mkdir(parents=True,exist_ok=True)
        log=entries(path)
        previous=[e for e in log if e['epoch']==grant['epoch'] and e['version']==version]
        if mode=='ask' and row['kind']!='decision':
            raise ValueError('A human question needs a committed decision request')
        if mode in ('ask','answer','reply','reuse','review-existing') and not note.strip():
            raise ValueError('Record the question, answer/source or scoped evidence reply')
        legacy = path.with_name(key+'.md')
        if legacy.resolve()!=legacy:
            raise ValueError('Linked existing review record')
        legacy_hash = hashlib.sha256(legacy.read_bytes()).hexdigest() if legacy.is_file() else None
        if mode=='review-existing' and not legacy_hash:
            raise ValueError('No existing review document for this key')
        if mode=='ask':
            reused=next((e for e in previous if e['mode'] in ('answer','reuse')),None)
            if reused:
                return dict(new=False,existing=reused)
            if legacy_hash and not any(e.get('legacy_sha256')==legacy_hash and e['mode']=='review-existing' for e in previous):
                raise ValueError('Read the existing review document and reuse its answer or record review-existing first')
            for other in path.parent.glob('*.inbox.json'):
                for e in entries(ledger_path(repo,other.name[:-len('.inbox.json')])):
                    if (e['epoch']==grant['epoch'] and e['mode'] in ('ask','answer') and
                        ((e['key']==key and e['version']==version) or
                         (e['task']==row['task'] and e['question']==note.strip() and e['material']==row['sha256']))):
                        return dict(new=False,existing=e)
            outstanding = open_question(repo, grant['epoch'])
            if outstanding:
                return dict(new=False, pending=outstanding)
        for e in previous:
            if (e['mode']==mode and e['note']==note and e.get('legacy_sha256')==legacy_hash) or (mode in ('notify','include','defer') and
                    any(x['mode'] in ('notify','include','answer','reply','reuse') for x in previous)):
                return dict(new=False,existing=e)
        if mode=='answer' and not any(e['mode']=='ask' for e in previous):
            raise ValueError('Record the actual human question before its answer')
        event=dict(key=key,task=row['task'],version=version,material=row['sha256'],epoch=grant['epoch'],
                   mode=mode,note=note,legacy_sha256=legacy_hash,question=note.strip() if mode=='ask' else next((e['question'] for e in previous if e['mode']=='ask'),''),at=registry.moment().isoformat())
        registry.atomic_json(path,log+[event])
        return dict(new=True,event=event,ledger=str(path.relative_to(Path(repo).resolve())))


def transport(repo,version,host,observation,outcome=None,enqueue=False):
    import session_handoff
    with registry.locked(grants.location(repo)):
        grant=active(repo,'dev')
        row=next((r for r in history(repo,grant) if r['version']==version),None)
        if not row:
            raise ValueError('Unknown report version')
        directory=grants.location(repo)
        path=directory/('result-notice-'+grant['epoch']+'-'+version+'.json')
        if path.exists():
            record=registry.read_json(path)
            if outcome and record['state']=='attempt_reserved':
                record['state']=outcome
                registry.atomic_json(path,record)
            return dict(state=record['state'],new=False)
        if outcome:
            raise ValueError('No reserved transport attempt')
        if not (directory/'config.json').exists():
            return dict(state='available_in_inbox',issues=['no_registered_host'])
        _,_,cfg=registry.config_for(repo)
        if any(cfg['roles'][r]['worktree']!=grant['pair']['paths'][r] or
               cfg['roles'][r]['branch']!=grant['pair']['branches'][r] for r in ('plan','dev')):
            raise ValueError('Registered transport belongs to a different role pair')
        inventory=session_handoff.host_rows(observation,host) if observation else (
            registry.inventory_for_claude() if host=='claude' else None)
        doctor=registry.diagnose(repo,host,inventory,private=True)
        # An OPEN decision can require this report. Hold native dispatch under the ordinary
        # controls and let plan recover the committed record at its next authorized turn.
        if doctor['dispatch']!='identity_consistent':
            return dict(state='available_in_inbox',issues=doctor['issues'])
        try:
            session_handoff.check_controls(cfg)
        except (ValueError, subprocess.SubprocessError) as error:
            return dict(state='available_in_inbox',issues=[str(error)])
        peer=doctor['peers']['plan']
        msg=(f"Dev report {row['key']} at {row['commit']}, {row['document']}, SHA-256 {row['sha256']}. "
             "Read the plan result inbox, preserve the current conversation and review at its appropriate boundary.")
        action=({'tool':'SendMessage','arguments':dict(to=peer['session_id'],message=msg)} if host=='claude' else
                {'tool':'send_message_to_thread','arguments':dict(threadId=peer['session_id'],prompt=msg)})
        if enqueue:
            if os.environ.get('CODEX_THREAD_ID')!=doctor['peers']['dev']['session_id']:
                raise ValueError('Queue sender must be the registered dev session')
            if host!='codex' or not observation:
                raise ValueError('Codex CLI queue needs a fresh official Codex host observation')
            help_result=subprocess.run(['codex','queue','--help'],capture_output=True,text=True,timeout=5)
            if help_result.returncode or not all(flag in help_result.stdout for flag in ('--thread','--message')):
                return dict(state='available_in_inbox',issues=['codex_queue_unavailable'])
            # Recheck time and recipient after the CLI probe and before consuming this attempt.
            fresh=session_handoff.host_rows(observation,host)
            report=registry.diagnose(repo,host,fresh,private=True)
            if report['dispatch']!='identity_consistent' or report['peers']['plan']!=peer:
                return dict(state='available_in_inbox',issues=['recipient_changed'])
        record=dict(state='attempt_reserved',version=version,host=host,generation=peer['generation'])
        registry.atomic_json(path,record)
        if enqueue:
            try:
                sent=subprocess.run(['codex','queue','--thread',peer['session_id'],'--message',msg],
                                    cwd=repo,capture_output=True,timeout=10)
                record['state']='queued' if sent.returncode==0 else 'unknown'
            except (OSError,subprocess.SubprocessError):
                record['state']='unknown'
            registry.atomic_json(path,record)
            return dict(state=record['state'],new=True)
        return dict(state='attempt_reserved',new=True,action=action)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',default='.')
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('after-commit')
    sub.add_parser('interview')
    for cmd in ('list','status','evidence','replies'):
        parser=sub.add_parser(cmd)
        parser.add_argument('key',nargs='?' if cmd in ('list','replies') else None)
    parser=sub.add_parser('process')
    parser.add_argument('key'); parser.add_argument('version')
    parser.add_argument('mode',choices=('defer','notify','include','ask','answer','reply','reuse','review-existing'))
    parser.add_argument('--note',default='')
    parser=sub.add_parser('transport')
    parser.add_argument('version');parser.add_argument('--host',choices=('codex','claude'),required=True)
    parser.add_argument('--enqueue',action='store_true');parser.add_argument('--host-observation');parser.add_argument('--outcome',choices=('sent','failed','unknown'))
    a=p.parse_args()
    repo=Path(a.repo).resolve()
    if a.cmd=='after-commit':
        if not any((grants.location(repo)/name).exists() for name in ('result-grant.json','connection.json')):
            return
        grant=grants.result_choice(repo)
        if grant['choice']!='allow' or repo!=Path(grant['pair']['paths']['dev']):
            return
        tip=git(repo,'rev-parse','HEAD').decode().strip()
        rows=history(repo,grant,single=tip)
        if not rows:
            return
        observed=os.environ.get('HARNESS_CODEX_RESULT_OBSERVATION')
        if observed and os.environ.get('CODEX_THREAD_ID'):
            for row in rows:
                row['transport']=transport(repo,row['version'],'codex',observed,enqueue=True)
        result=dict(available_in_plan_inbox=rows,next_action='At dev turn end use result_inbox.py transport for each version with the current authorized native host. Offline plan reads list on next turn.')
    elif a.cmd=='interview':
        grant=active(repo,'plan')
        outstanding=open_question(repo,grant['epoch'])
        rows=inspect(repo,'plan')
        latest={row['key']:row for row in rows if row['kind']=='decision'}
        next_row=next((row for row in latest.values() if not any(
            e['mode'] in ('answer','reuse') for e in row['review'])),None)
        result=dict(pending=outstanding, next=None if outstanding else next_row)
    elif a.cmd=='process':
        result=process(repo,a.key,a.version,a.mode,a.note)
    elif a.cmd=='transport':
        result=transport(repo,a.version,a.host,a.host_observation,a.outcome,a.enqueue)
    else:
        result=inspect(repo,'dev' if a.cmd=='replies' else 'plan',a.key)
        if a.cmd=='list':
            latest = {r['key']:r for r in result}
            result=list(latest.values())
            result=[r for r in result if not any(e['mode'] in ('include','notify','ask','answer','reply','reuse') for e in r['review'])]
        if a.cmd=='evidence':
            for row in result:
                row['body']=git(repo,'show',row['commit']+':'+row['document']).decode()
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,KeyError,subprocess.SubprocessError) as error:
        sys.exit(str(error))
