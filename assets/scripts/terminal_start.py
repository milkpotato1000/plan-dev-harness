"""Display read-only plan/dev terminal guidance for the exact bootstrapped worktrees."""
import shared_runtime
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

import session_registry as registry
from session_handoff import validate_host_observation


def add_options(parser):
    parser.add_argument('--host', choices=('claude', 'codex'), help='CLI to use in the role terminals')
    parser.add_argument('--host-observation', help='Fresh official inventory export for the selected host')


def selected_host(option):
    if option:
        return option
    hints = [host for host, active in [('claude', os.environ.get('CLAUDECODE')),
                                        ('codex', os.environ.get('CODEX_THREAD_ID'))] if active]
    return hints[0] if len(hints) == 1 else None


def controls(paths):
    stopped = set()
    for role, path in paths.items():
        result = subprocess.run([*shared_runtime.child(path,'work_queue'), '--owner', 'all', '--json'],
                                cwd=path, capture_output=True, text=True, timeout=20,
                                env=dict(os.environ, GIT_OPTIONAL_LOCKS='0', PYTHONDONTWRITEBYTECODE='1'))
        if result.returncode:
            raise ValueError('Cannot verify current workflow controls')
        queue = json.loads(result.stdout)
        if queue.get('owner') is None or not isinstance(queue.get('paused_sessions'), list):
            raise ValueError('Role queue unavailable')
        for item in queue['paused_sessions']:
            stopped.update(paths if item['scope'] == 'all' else [item['role']])
    return stopped


def observations(host, export, roots):
    if host and export:
        meta = registry.read_json(Path(export))
        rows = validate_host_observation(meta, host)
        # Fresh positive IDs can establish presence. Only an explicitly complete
        # observation of these exact worktrees can establish that a role is absent.
        if meta.get('worktrees') != roots:
            raise ValueError('Inventory scope does not match this pair')
        return rows, meta.get('complete') is True
    if host == 'claude':
        return registry.inventory_for_claude(), False
    return [], False


def states(paths, branches, host, export):
    result = dict.fromkeys(paths, 'unknown')
    roots = {role: str(Path(p).resolve()) for role, p in paths.items()}
    observed = {r: registry.repository(p) for r, p in roots.items()}
    if observed['plan'][1] != observed['dev'][1] or any(row[2] != branches[r] for r,row in observed.items()):
        return dict.fromkeys(paths, 'conflict')
    try:
        paused = controls(roots)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return dict.fromkeys(paths, 'controls_unknown')
    for role in paused:
        result[role] = 'paused'
    try:
        common = observed['plan'][1]
        records, conflicts = {}, {}
        if (common/'plan-dev-sessions/config.json').exists():
            _, directory, cfg = registry.config_for(roots['plan'])
            if any(cfg['roles'][role]['worktree'] != roots[role] for role in roots):
                return dict.fromkeys(paths, 'conflict')
            store = registry.load_registry(directory, cfg)
            records, conflicts = store['records'], store['conflicts']
        elif (common/'plan-dev-sessions/registry.json').exists():
            return dict.fromkeys(paths, 'conflict')
        for role in paths:
            if role not in paused and any(row['role'] == role for row in conflicts.values()):
                result[role] = 'conflict'
        rows, complete = observations(host, export, roots)
        for role, path in roots.items():
            if result[role] != 'unknown':
                continue
            matches = [row for row in rows if row.get('cwd') and Path(row['cwd']).resolve() == Path(path)]
            record = records.get(role)
            if len(matches) > 1:
                result[role] = 'conflict'
            elif record and record['state'] != 'ended' and not (
                    0 <= (registry.moment() - registry.moment(record['observed_at'])).total_seconds() <= registry.TTL):
                continue
            elif len(matches) == 1:
                peer = matches[0]
                if (peer.get('sessionId') and peer.get('status') in ('idle', 'busy')
                        and peer.get('kind', 'interactive') == 'interactive'
                        and sum(row.get('sessionId') == peer['sessionId'] for row in rows) == 1
                        and (not record or (record['host'] == host and record['session_id'] == peer['sessionId']
                                            and record['state'] != 'ended'))):
                    result[role] = 'open'
                else:
                    result[role] = 'conflict'
            elif complete and (not record or record['state'] == 'ended'):
                result[role] = 'absent'
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        pass
    return result


def guidance(paths, branches, option=None, export=None):
    host = selected_host(option)
    try:
        status = states(paths, branches, host, export)
    except (ValueError, OSError, subprocess.SubprocessError):
        status = dict.fromkeys(paths, 'controls_unknown')
    if all(value == 'open' for value in status.values()):
        print('plan과 dev 세션이 모두 열려 있습니다. 기존 터미널을 사용하세요.')
        return
    for role, value in status.items():
        path = str(Path(paths[role]).resolve())
        if value == 'open':
            print(f'{role} 세션이 열려 있습니다. 기존 터미널을 사용하세요.')
        elif value in ('paused', 'conflict', 'controls_unknown'):
            reason = {'paused':'사용자 중지', 'conflict':'역할 또는 writer 충돌',
                      'controls_unknown':'역할 또는 중지 상태 확인 필요'}[value]
            print(f'{role} · {reason}. 기존 상태를 확인하세요. {path}')
        else:
            if value == 'unknown':
                print(f'{role} 세션 확인 불가. 먼저 {path}의 기존 터미널을 확인하고 없을 때만 여세요.')
            else:
                print(f'{role} 세션이 없습니다. 새 터미널에서 시작하세요.')
            for cli in ([host] if host else ['claude','codex']):
                print(f'  {cli}: cd {shlex.quote(path)} && {cli}')
