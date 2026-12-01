#!/usr/bin/env python3
"""Manage a paired connection and scoped, plan-owned manual communication."""
if __name__ == '__main__':
    from shared_runtime import skill_command
    skill_command(__file__)

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import subprocess
import uuid

import handoff_grant as grants
import session_registry as registry

WORK = 'plan-to-dev'
RESULT = 'dev-to-plan'
DIRECTIONS = (WORK, RESULT)
QUESTION = '이 프로젝트의 plan과 dev를 연결할까요? plan이 채택한 작업을 dev에 보내고 dev는 완료 결과와 필요한 결정을 plan에 보고합니다.'


def filename(repo):
    return grants.location(repo) / 'connection.json'


def saved(repo, verify=True):
    path = filename(repo)
    if not path.exists():
        return None
    record = registry.read_json(path)
    if record['pair'] != grants.pair(repo):
        raise ValueError('Connection belongs to another role pair')
    for direction, row in record['directions'].items():
        inherited = row.get('config_reference')
        if verify and row['choice']=='allow' and inherited:
            key = grants.KEY if direction==WORK else grants.RESULT_KEY
            if grants.personal.git(repo,'config','--local','--no-includes','--get',key,optional=True)!=inherited:
                raise ValueError('Clone-local directional reference changed')
    return record


def legacy(repo):
    rows = {WORK: grants.configure(repo, 'status'), RESULT: grants.result_choice(repo)}
    for direction,row in rows.items():
        if row['choice']=='allow':
            row['config_reference']=row['reference']
    return rows


def status(repo):
    record = saved(repo)
    rows = record['directions'] if record else legacy(repo)
    choices = {d: row['choice'] for d, row in rows.items()}
    return dict(connected=all(c == 'allow' for c in choices.values()), directions=choices,
                selected=record['selected'] if record else None)


def change(repo, record, direction, choice):
    previous = record['directions'][direction]
    if choice == 'later' and previous['choice'] != 'unset':
        return
    if choice == previous['choice']:
        return
    ref_key = grants.KEY if direction == WORK else grants.RESULT_KEY
    prefix = grants.PREFIX if direction == WORK else grants.RESULT_PREFIX
    reference = grants.personal.git(repo,'config','--local','--no-includes','--get',ref_key,optional=True)
    token = uuid.uuid4().hex
    row = dict(pair=record['pair'], choice=choice, selected_at=registry.moment().isoformat(),
               reference=(reference or prefix+token) if choice=='allow' else '',
               source='plan' if direction==WORK else 'dev', target='dev' if direction==WORK else 'plan')
    if choice=='allow' and reference:
        row['config_reference']=reference
    if direction == WORK:
        row['kind'] = 'WORK_READY'
    else:
        row.update(epoch=token, baseline=registry.git(record['pair']['paths']['dev'],'rev-parse','HEAD'))
    record['directions'][direction] = row
    record['epochs'][direction] = token


def select(repo, action, direction=None):
    directory = grants.location(repo)
    with registry.locked(directory):
        record = saved(repo,verify=action not in ('disconnect','revoke'))
        if record is None:
            record = dict(pair=grants.pair(repo), directions=legacy(repo), selected=None,
                          epochs={d:uuid.uuid4().hex for d in DIRECTIONS})
        if direction:
            change(repo,record,direction,action)
        else:
            choice = {'connect':'allow','disconnect':'revoke','later':'later'}[action]
            for d in DIRECTIONS:
                change(repo,record,d,choice)
            record['selected'] = action
        registry.atomic_json(filename(repo),record)
        return record


def setup(repo, args):
    flags = (args.plan_to_dev,args.dev_to_plan)
    if args.connection and any(flags):
        raise ValueError('Choose the combined option or individual directions')
    if any(flags):
        for direction,choice in zip(DIRECTIONS,flags):
            if choice:
                (grants.configure if direction==WORK else grants.result_choice)(repo,choice)
        return
    choice = args.connection
    if not choice:
        state = status(repo)
        if state['selected'] or state['connected'] or not sys.stdin.isatty():
            return
        answer = input(QUESTION+' [1 연결하기 / 2 나중에] ').strip()
        choice = 'connect' if answer in ('1','연결하기','connect') else 'later'
    select(repo,choice)


def scope(repo, operation, target):
    binding = grants.pair(repo)
    if Path(repo).resolve()!=Path(binding['paths']['plan']):
        raise ValueError('Manual communication is owned by the plan worktree')
    direction = WORK if operation=='send' else RESULT
    row = (grants.configure(repo,'status') if direction==WORK else grants.result_choice(repo))
    if row['choice']=='revoke':
        raise ValueError('Directional grant revoked')
    if row['choice']=='allow':
        raise ValueError('Use the already authorized automatic direction')
    if operation=='read':
        if not re.fullmatch(r'P[0-9]{3,}',target):
            raise ValueError('Specify one P number for manual inspection')
        sha = registry.git(binding['paths']['dev'],'rev-parse','HEAD')
        # Use Git names and object IDs only. Other tasks changing dev HEAD do not
        # invalidate a declined question, and report bodies remain unopened.
        tree = registry.git(repo,'ls-tree','-r',sha,'--','docs/feedback/dev',f'docs/planning/plans/{target}.md')
        import result_inbox
        entries=[]
        for line in tree.splitlines():
            _,name=line.split('\t',1)
            match=result_inbox.RESULT.fullmatch(name)
            if (match and target in match.groups()) or name==f'docs/planning/plans/{target}.md':
                entries.append(line)
        identity = [operation,target,entries]
    else:
        if not re.fullmatch(r'docs/progress/handoffs/plan/[a-f0-9]{64}\.json',target):
            raise ValueError('Select one committed pending plan event')
        event = json.loads(registry.git(repo,'show','HEAD:'+target))
        if (event['source_role'],event['target_role'],event['kind'],event['status']) != ('plan','dev','WORK_READY','PENDING'):
            raise ValueError('Expected a pending reviewed work handoff')
        if not re.fullmatch(r'[a-f0-9]{40}',event['commit']):
            raise ValueError('Expected exact reviewed commit')
        number = re.findall(r'P[0-9]{3,}',Path(event['document']).name)
        if len(set(number))!=1:
            raise ValueError('Select one reviewed P')
        sha = event['commit']
        identity = [operation,number[0],sha]
    record = saved(repo)
    epoch = record['epochs'][direction] if record else row.get('selected_at')
    key = hashlib.sha256(json.dumps([binding,epoch,identity],sort_keys=True).encode()).hexdigest()
    return key,sha,binding


def read_task(repo, sha, task):
    import result_inbox
    root = Path(repo)
    names = registry.git(root,'ls-tree','-r','--name-only',sha,'--','docs/feedback/dev').splitlines()
    reports = []
    for name in names:
        match = result_inbox.RESULT.fullmatch(name)
        if match and task in match.groups() and result_inbox.git(root,'ls-tree',sha,'--',name).startswith(b'100644 blob '):
            body = result_inbox.git(root,'show',sha+':'+name)
            reports.append(dict(document=name,body=body.decode(),sha256=hashlib.sha256(body).hexdigest()))
    card = f'docs/planning/plans/{task}.md'
    if not reports and result_inbox.git(root,'ls-tree',sha,'--',card).startswith(b'100644 blob '):
        completed = result_inbox.completed_card(root,sha,card)
        if completed:
            reports.append(completed)
    return reports


def manual(repo, operation, target, decision, expected=None, host=None, observation=None, direct=False, enqueue=False):
    import session_handoff
    directory = grants.location(repo)
    with registry.locked(directory):
        key,sha,_ = scope(repo,operation,target)
        path = directory/('manual-'+key+'.json')
        old = registry.read_json(path) if path.exists() else {}
        if decision=='offer':
            if old:
                return dict(key=key,commit=sha,state=old['state'],ask=False)
            registry.atomic_json(path,dict(state='offered'))
            prompt = '이 작업을 dev에 전달할까요?' if operation=='send' else 'dev 내용을 확인해 볼까요?'
            return dict(key=key,commit=sha,state='offered',ask=True,prompt=prompt)
        if direct and decision!='approve':
            raise ValueError('A direct human request must approve this case')
        if not (direct and expected is None) and expected!=key:
            raise ValueError('Case version changed; review the new scope')
        if old.get('state')=='consumed' and not (direct and operation=='read'):
            return dict(key=key,state='consumed',new=False)
        if decision=='decline':
            registry.atomic_json(path,dict(state='declined'))
            return dict(key=key,state='declined')
        if operation=='read':
            reports=read_task(repo,sha,target)
            registry.atomic_json(path,dict(state='consumed'))
            return dict(key=key,commit=sha,state='read',reports=reports)
        if host not in ('claude','codex'):
            raise ValueError('Select the official host for the existing peer')
        inventory = session_handoff.host_rows(observation,host) if observation else (
            registry.inventory_for_claude() if host=='claude' else None)
        if enqueue:
            if host!='codex' or observation is None:
                raise ValueError('Queue delivery needs the Codex host and a fresh official observation')
            help_result=subprocess.run(['codex','queue','--help'],capture_output=True,text=True,timeout=5)
            if help_result.returncode or not all(flag in help_result.stdout for flag in ('--thread','--message')):
                raise ValueError('Installed Codex CLI queue unavailable')
        registry.atomic_json(path,dict(state='approved',event=target))
        packet = session_handoff.prepare(repo,host,target,inventory=inventory,manual_key=key)
        if observation and session_handoff.host_rows(observation,host)!=inventory:
            raise ValueError('Host observation changed before dispatch')
        if scope(repo,operation,target)[0]!=key:
            raise ValueError('Work or permission changed before dispatch')
        attempt=directory/('manual-attempt-'+packet['key']+'.json')
        registry.atomic_json(attempt,dict(event=target,commit=sha,state='reserved_unknown'))
        registry.atomic_json(path,dict(state='consumed',delivery='reserved_unknown',event=target))
        if enqueue:
            try:
                sent=subprocess.run(packet['action']['cli_argv'],cwd=repo,capture_output=True,timeout=10)
                outcome='queued' if sent.returncode==0 else 'failed_or_unknown'
            except (OSError, subprocess.SubprocessError):
                outcome='unknown'
            registry.atomic_json(attempt,dict(event=target,commit=sha,state=outcome))
            return dict(key=key,commit=sha,state=outcome)
        return dict(key=key,commit=sha,state='reserved_unknown',action=packet['action'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',default='.')
    sub=p.add_subparsers(dest='cmd',required=True)
    for name in ('status','connect','later','disconnect'):
        sub.add_parser(name)
    for operation in ('read','send'):
        cmd=sub.add_parser(operation)
        cmd.add_argument('target')
        cmd.add_argument('decision',choices=('offer','approve','decline'))
        cmd.add_argument('--key')
        cmd.add_argument('--direct',action='store_true',help='Use only for an explicit human request for this exact case')
        cmd.add_argument('--host',choices=('claude','codex'))
        cmd.add_argument('--host-observation')
        if operation=='send':
            cmd.add_argument('--enqueue',action='store_true',help='Execute the supported Codex queue command once')
    a=p.parse_args()
    if a.cmd in ('read','send'):
        value=manual(a.repo,a.cmd,a.target,a.decision,a.key,a.host,a.host_observation,a.direct,getattr(a,'enqueue',False))
    else:
        if a.cmd!='status':
            select(a.repo,a.cmd)
        value=status(a.repo)
    print(json.dumps(value,ensure_ascii=False,indent=2))


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,KeyError) as exc:
        sys.exit(str(exc))
