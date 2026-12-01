#!/usr/bin/env python3
"""Manage the clone-local choice for reviewed plan-to-dev work handoffs."""
if __name__ == '__main__':
    from shared_runtime import skill_command
    skill_command(__file__)

import argparse
import json
import sys
import uuid

import personal_workspace as personal
import session_registry as registry

KEY = 'harness.personalPlanToDevReference'
PREFIX = 'plan-dev-work/'
QUESTION = '이 프로젝트에서 plan이 채택한 P를 dev로 자동 전달하고, dev가 별도 채택 입력 없이 진행하도록 허용할까요?'
MANUAL = '수동 인계: 검토 커밋과 문서를 기존 dev에 직접 전달하세요.'


def local_reference(repo):
    return personal.git(repo, 'config', '--local', '--no-includes', '--get', KEY, optional=True)


def location(repo):
    return personal.common(repo) / 'plan-dev-sessions'


def read(repo):
    path = location(repo) / 'work-grant.json'
    if path.is_symlink():
        raise ValueError('Invalid grant record path')
    return registry.read_json(path) if path.exists() else None


def pair(repo):
    root, common, _ = registry.repository(repo)
    profile = personal.profile(root)
    policy = json.loads(personal.git(root, 'show', 'HEAD:.harness/policy.json'))
    branches = profile['branches'] if profile else dict(plan=policy['planning_branch'], dev=policy['development_branch'])
    trees = personal.worktrees(root)
    paths = {}
    for role, branch in branches.items():
        hits = [r['worktree'] for r in trees if r.get('branch') == 'refs/heads/' + branch]
        if len(hits) != 1 or (profile and hits[0] != profile['paths'][role]):
            raise ValueError('Verify the existing plan/dev pair before configuring delivery')
        actual, shared, current = registry.repository(hits[0])
        if shared != common or current != branch:
            raise ValueError('Role worktree binding changed')
        paths[role] = str(actual)
    return dict(project=registry.project_id(common), personal=profile['name'] if profile else None,
                paths=paths, branches=branches)


def configure(repo, choice):
    import role_connection as connection
    combined = connection.saved(repo,verify=choice!='revoke')
    if combined:
        if choice != 'status':
            combined = connection.select(repo,choice,connection.WORK)
        return combined['directions'][connection.WORK]
    binding = pair(repo)
    if choice == 'status':
        record = read(repo)
        if record and record['pair'] != binding:
            raise ValueError('Saved choice belongs to another project or pair')
        reference = local_reference(repo)
        if record and record['choice'] == 'allow' and reference != record['reference']:
            raise ValueError('Clone-local work grant changed')
        return dict(pair=binding, choice=record['choice'] if record else 'unset',
                    source='plan', target='dev', kind='WORK_READY', selected_at=record['selected_at'] if record else None,
                    reference=reference if not record or record['choice']=='allow' else '')
    with registry.locked(location(repo)):
        if connection.filename(repo).exists():
            raise ValueError('Connection changed; recheck directional state')
        record = read(repo)
        if record and record['pair'] != binding:
            raise ValueError('Existing choice belongs to another project or pair')
        if record and (choice == 'later' or (choice == record['choice'] and
                (choice != 'allow' or local_reference(repo) == record['reference']))):
            return record
        reference = local_reference(repo)
        create_reference = choice == 'allow' and not reference
        if create_reference:
            reference = PREFIX + uuid.uuid4().hex
        if choice == 'revoke' and reference.startswith(PREFIX):
            personal.git(repo,'config','--local','--unset',KEY)
        result = dict(pair=binding, choice=choice, source='plan', target='dev', kind='WORK_READY',
                      reference=reference if choice=='allow' else '', selected_at=registry.moment().isoformat())
        registry.atomic_json(location(repo)/'work-grant.json',result)
        if create_reference:
            personal.git(repo,'config','--local',KEY,reference)
        return result


def setup(repo, choice):
    if choice is None:
        saved = read(repo)
        if saved or local_reference(repo) or not sys.stdin.isatty():
            if not saved or saved['choice'] != 'allow':
                print(MANUAL)
            return
        answer = input(QUESTION + ' [1 허용 / 2 나중에 설정] ').strip()
        choice = 'allow' if answer in ('1','허용','allow') else 'later'
    record = configure(repo, choice)
    print('plan → dev WORK_READY 자동 인계 허용' if record['choice']=='allow' else MANUAL)


RESULT_KEY = 'harness.personalDevToPlanReference'
RESULT_PREFIX = 'plan-dev-results/'


def result_choice(repo, choice='status'):
    import role_connection as connection
    combined = connection.saved(repo,verify=choice!='revoke')
    if combined:
        if choice != 'status':
            combined = connection.select(repo,choice,connection.RESULT)
        return combined['directions'][connection.RESULT]
    binding = pair(repo)
    directory = location(repo)
    path = directory / 'result-grant.json'
    def current():
        saved = registry.read_json(path) if path.exists() else None
        if saved and saved['pair'] != binding:
            raise ValueError('Result grant belongs to another role pair')
        return saved
    def reference():
        return personal.git(repo, 'config', '--local', '--no-includes', '--get', RESULT_KEY, optional=True)
    if choice == 'status':
        saved = current()
        if saved and saved['choice'] == 'allow' and reference() != saved['reference']:
            raise ValueError('Dev-to-plan reference changed')
        return saved or dict(pair=binding, choice='unset')
    with registry.locked(directory):
        if connection.filename(repo).exists():
            raise ValueError('Connection changed; recheck directional state')
        saved = current()
        if saved and (choice == 'later' or (choice == saved['choice'] and
                (choice != 'allow' or reference() == saved['reference']))):
            return saved
        ref = reference()
        if choice == 'allow' and not ref:
            ref = RESULT_PREFIX + uuid.uuid4().hex
            personal.git(repo, 'config', '--local', RESULT_KEY, ref)
        if choice == 'revoke' and ref.startswith(RESULT_PREFIX):
            personal.git(repo, 'config', '--local', '--unset', RESULT_KEY)
        record = dict(pair=binding, choice=choice, reference=ref if choice=='allow' else '',
                      epoch=uuid.uuid4().hex, baseline=personal.git(binding['paths']['dev'], 'rev-parse', 'HEAD'),
                      selected_at=registry.moment().isoformat(), source='dev', target='plan')
        registry.atomic_json(path, record)
        return record


def setup_results(repo, choice):
    if choice is None:
        if not sys.stdin.isatty() or (location(repo)/'result-grant.json').exists():
            return
        answer = input('이 프로젝트에서 dev 결과·결정을 기존 plan에 자동 보고할까요? [1 허용 / 2 나중에 설정] ').strip()
        choice = 'allow' if answer in ('1','허용','allow') else 'later'
    print('dev → plan result reporting:', result_choice(repo, choice)['choice'])


def resolve(repo, roles, source, target, kind, provided):
    import role_connection as connection
    combined = connection.saved(repo)
    if source=='dev' and target=='plan' and (combined or (location(repo)/'result-grant.json').exists()):
        if result_choice(repo)['choice']=='revoke':
            raise ValueError('Dev-to-plan result grant revoked')
    scoped = (source,target,kind) == ('plan','dev','WORK_READY')
    record = (combined['directions'][connection.WORK] if combined else read(repo)) if scoped else None
    if record and (record['choice'] != 'later' or not provided):
        binding = pair(repo)
        if (record['choice'] != 'allow' or record['pair'] != binding or
                any(roles[r]['worktree'] != binding['paths'][r] or roles[r]['branch'] != binding['branches'][r]
                    for r in ('plan','dev'))):
            raise ValueError('No active human grant for this work and role pair')
        reference = record['reference'] if combined else local_reference(repo)
        if not reference or reference != record['reference'] or (provided and provided != reference):
            raise ValueError('Clone-local work grant changed')
        return reference
    if not provided or len(provided)>1024 or provided.startswith((PREFIX,RESULT_PREFIX,'one-time/')):
        raise ValueError('Existing human grant reference required for this scope')
    if personal.profile(repo):
        key = 'harness.personal' + source.title() + 'To' + target.title() + 'Reference'
        if personal.git(repo,'config','--local','--get',key,optional=True) != provided:
            raise ValueError('No matching clone-local directional grant')
    return provided


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',default='.')
    p.add_argument('choice',choices=('status','allow','later','revoke'))
    p.add_argument('--direction',choices=('plan-to-dev','dev-to-plan'),default='plan-to-dev')
    a=p.parse_args()
    print(json.dumps((result_choice if a.direction=='dev-to-plan' else configure)(a.repo,a.choice),ensure_ascii=False,indent=2))


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,KeyError) as error:
        sys.exit(str(error))
