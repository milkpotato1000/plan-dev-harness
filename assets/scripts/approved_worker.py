#!/usr/bin/env python3
"""Opt-in headless dev worker for exact handoffs submitted by the registered plan."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

import handoff_grant as grants
import session_registry as registry
import shared_runtime
import workflow_control


def queue(tree):
    command = shared_runtime.child(tree, 'work_queue') + ['--owner', 'all', '--json']
    return json.loads(subprocess.check_output(command, cwd=tree, timeout=60))


def paths(repo):
    root, directory, config = registry.config_for(repo)
    roles = config['roles']
    plan, dev = (Path(roles[r]['worktree']) for r in ('plan', 'dev'))
    return root, directory, config, plan, dev


def authority(plan, roles):
    reference=grants.resolve(plan, roles, 'plan', 'dev', 'WORK_READY', None)
    result=grants.result_choice(plan)
    if result['choice'] != 'allow':
        raise ValueError('An active return grant to the original plan is required')
    return hashlib.sha256((reference+'\n'+result['epoch']).encode()).hexdigest()


def submit(repo, event_id):
    root, directory, config, plan, dev = paths(repo)
    if root != plan or not re.fullmatch('[0-9a-f]{64}', event_id):
        raise ValueError('Submit an exact event from its plan worktree')
    grant=authority(plan, config['roles'])
    reg = registry.load_registry(directory, config)
    origin = reg['records'].get('plan', {})
    if not origin or origin['state'] == 'ended' or reg['conflicts']:
        raise ValueError('Resolve plan identity before submission')
    rel = 'docs/progress/handoffs/plan/' + event_id + '.json'
    event = json.loads(registry.git(plan, 'show', 'HEAD:' + rel))
    expected=workflow_control.event_key(event['kind'],event['target_role'],event['commit'],event['document'])
    if event_id!=expected:
        raise ValueError('Event ID differs from the committed handoff')
    match = re.fullmatch(r'docs/planning/plans/(P[0-9]{3,})\.md', event['document'])
    if not match or (event['kind'],event['source_role'],event['target_role']) != ('WORK_READY','plan','dev'):
        raise ValueError('Expected an approved plan card handoff')
    registry.git(plan,'merge-base','--is-ancestor',event['commit'],'HEAD')
    import plan_cards
    card=plan_cards.parse(registry.git(plan,'show',event['commit']+':'+event['document']))
    if card['preparation']!='준비 완료' or card['id']!=match[1]:
        raise ValueError('The submitted exact commit must contain the reviewed READY card')
    jobs = directory/'approved-work'
    with registry.locked(jobs):
        path = jobs/(event_id+'.json')
        if path.exists():
            return registry.read_json(path)['state']
        registry.atomic_json(path, dict(event=event_id, grant=grant, task=match[1], commit=event['commit'],
            document=event['document'], origin=origin['identity'], state='pending'))
    return 'pending'


def answer_for(plan, job, events):
    import result_inbox
    ledger = result_inbox.LEDGER + '/' + job['question_key'] + '.inbox.json'
    for event in events.values():
        if (event['kind'],event['source_role'],event['target_role'],event['document']) != (
                'DECISION_READY','plan','dev',ledger):
            continue
        committed=json.loads(registry.git(plan,'show','HEAD:'+event['path']))
        if any(committed[k]!=event[k] for k in ('kind','document','commit','target_role','source_role')):
            continue
        sha=event['commit']
        registry.git(plan,'merge-base','--is-ancestor',sha,'HEAD')
        if registry.git(plan,'rev-parse',sha+':'+ledger)!=registry.git(plan,'rev-parse','HEAD:'+ledger):
            continue
        decisions=json.loads(registry.git(plan,'show',sha+':'+ledger))
        if any(e['version']==job['question_version'] and e['mode'] in ('answer','reuse')
               and e['epoch']==job['result_epoch'] for e in decisions):
            return sha
    return None


def step(repo, host, model=None):
    root, directory, config, plan, dev = paths(repo)
    if root != dev:
        raise ValueError('Run the exclusive worker in its dev worktree')
    grant=authority(plan, config['roles'])
    jobs = directory/'approved-work'
    reg = registry.load_registry(directory,config)
    writer = reg['records'].get('dev',{})
    if reg['conflicts'] or (writer and writer['state'] != 'ended'):
        return 'existing writer'
    if any(Path(row.get('cwd','')).resolve()==dev for row in registry.inventory_for_claude()):
        return 'existing Claude writer'
    if registry.git(dev,'status','--porcelain'):
        return 'preserve uncommitted work'
    origin = reg['records'].get('plan',{})
    if origin.get('state','ended')=='ended':
        return 'original plan unavailable'
    plan_queue, dev_queue = queue(plan), queue(dev)
    task = plan_queue['next'].get('dev')
    if any(p['scope']=='all' or p['role']=='dev' for q in (plan_queue,dev_queue) for p in q['paused_sessions']):
        return 'paused'
    events = {event['id']:event for event in plan_queue['handoffs']}
    with registry.locked(jobs):
        records = [(p,registry.read_json(p)) for p in jobs.glob('*.json')]
        if any(r['state'] in ('running','unknown') for _,r in records):
            return 'inspect interrupted work before retry'
        records=[(p,r) for p,r in records if r['origin']==origin['identity'] and r['grant']==grant]
        answer=None
        for path,job in records:
            if job['state']=='waiting':
                answer=answer_for(plan,job,events)
                if answer:
                    break
        if not answer:
            if not task or any(d['scope']!='tasks' or task in d['tasks'] for d in plan_queue['pending_decisions']):
                return 'idle or decision pending'
            candidates=[(p,r) for p,r in records if r['task']==task and r['state']=='pending']
            if len(candidates)!=1:
                return 'await unambiguous approved delivery'
            path, job = candidates[0]
        task=job['task']
        event=events.get(job['event'])
        if not event or event['commit']!=job['commit'] or event['document']!=job['document']:
            return 'handoff changed'
        old = registry.git(plan,'rev-parse',job['commit']+':'+job['document'])
        if old!=registry.git(plan,'rev-parse','HEAD:'+job['document']):
            return 'reviewed card changed'
        job['state']='running'
        registry.atomic_json(path,job)
    prompt=(f"Implement only the approved {task} from exact reviewed commit {job.get('adopted',job['commit'])} in this dev worktree. "
            "Follow local AGENTS.md. Recheck controls, adopt at a safe boundary, test and commit evidence. "
            "Commit unresolved decisions for plan. Do not ask the user directly. Report through the existing plan inbox.")
    if answer:
        prompt=(f"Decision application only. Adopt reviewed decision commit {answer} at a safe boundary. "
                f"Resolve only {job['question_path']} through workflow_control resolve, commit and stop. "
                "Do not perform product work or resume a pause.")
    command=(['codex','exec','--ephemeral','--sandbox','workspace-write',prompt] if host=='codex'
             else ['claude','-p',prompt])
    if model:
        command[-1:-1] = ['--model',model]
    try:
        try:
            result=subprocess.run(command,cwd=dev,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL,timeout=1800)
        except FileNotFoundError:
            job['startup_failures']=job.get('startup_failures',0)+1
            job['state']=('waiting' if answer else 'pending') if job['startup_failures']<2 else 'unknown'
            job['reason']='Host executable unavailable; check installation'
            return job['state']
        import result_inbox
        head=registry.git(dev,'rev-parse','HEAD')
        complete=(result_inbox.completed_card(dev,head,job['document'])
                  if result.returncode==0 and registry.git(dev,'ls-tree',head,'--',job['document']) else None)
        adopted=json.loads(registry.git(dev,'show','HEAD:.harness/adopted-plan.json'))
        job['state']='unknown'
        job['exit_code']=result.returncode
        if result.returncode==0:
            if answer:
                body=registry.git(dev,'show','HEAD:'+job['question_path'])
                if adopted['commit']==answer and '> 상태: RESOLVED' in body.splitlines():
                    job.update(state='pending',adopted=answer)
            elif complete and adopted['commit']==job.get('adopted',job['commit']):
                job.update(state='completed',result=complete['version'],result_commit=complete['commit'])
            else:
                for row in reversed(result_inbox.inspect(dev,'dev')):
                    if row['task']==task and row['kind']=='decision':
                        body=registry.git(dev,'show','HEAD:'+row['document'])
                        if '> 상태: OPEN' in body.splitlines():
                            job.update(state='waiting',question_key=row['key'],question_version=row['version'],
                                       question_path=row['document'],result_epoch=grants.result_choice(plan)['epoch'])
                            break
    finally:
        if job['state']=='running':
            job['state']='unknown'
        registry.atomic_json(path,job)
    return job['state']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_subparsers(dest='action',required=True)
    actions.add_parser('submit').add_argument('event')
    actions.add_parser('status')
    run=actions.add_parser('serve')
    run.add_argument('--exclusive-dev',action='store_true',required=True)
    run.add_argument('--model',help='Accessible model for the selected host')
    run.add_argument('--host',choices=('claude','codex'),required=True)
    repo=Path.cwd()
    args=parser.parse_args()
    if args.action=='submit':
        print(submit(repo,args.event))
    elif args.action=='status':
        _,directory,_,_,_=paths(repo)
        current=directory/'exclusive-worker'/'status.json'
        if current.exists():
            print(registry.read_json(current)['status'])
        for path in sorted((directory/'approved-work').glob('*.json')):
            row=registry.read_json(path)
            print(row['task'],row['event'],row['state'],row.get('reason',''),row.get('result_commit',''))
    else:
        _,directory,_,_,_=paths(repo)
        with registry.locked(directory/'exclusive-worker'):
            previous=None
            while True:
                try:
                    status=step(repo,args.host,args.model)
                except (OSError,ValueError,KeyError,subprocess.SubprocessError) as error:
                    status='blocked: '+str(error)
                if status!=previous:
                    registry.atomic_json(directory/'exclusive-worker'/'status.json',dict(status=status))
                if status!=previous:
                    print(status,flush=True)
                previous=status
                if status!='completed':
                    time.sleep(5)


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
