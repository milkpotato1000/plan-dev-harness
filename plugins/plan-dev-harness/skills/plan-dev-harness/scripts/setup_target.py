"""Resolve the user's setup choice before creating a repository or contacting a host."""
from pathlib import Path
import os
import re
import subprocess
import sys

import personal_workspace as personal


def available(path):
    personal.checked_path(path)
    if path.exists() or path.is_symlink():
        raise ValueError('Destination already exists: ' + str(path))


def inspect(directory):
    top = personal.git(directory, 'rev-parse', '--show-toplevel', optional=True)
    submodules = set()
    if top:
        entries = subprocess.check_output(['git', '-C', str(directory), 'ls-files', '--stage', '-z'])
        for entry in os.fsdecode(entries).split('\0'):
            if entry.startswith('160000 '):
                submodules.add(entry.split('\t', 1)[1])
    children = sorted(child.name for child in directory.iterdir()
                      if child.name not in submodules and child.is_dir() and not child.is_symlink()
                      and ((child/'.git').exists() or (child/'.harness/policy.json').is_file()))
    print('Directory', directory, 'Git root', top or '(none)')
    if children:
        print('Workspace candidates:', ', '.join(children))
    return Path(top) if top else None, children


def identifier(value, prompt):
    if not value and sys.stdin.isatty():
        value = input(prompt).strip()
    if not value or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', value):
        raise ValueError(prompt + ' Supply a short name using letters, digits, _ or -.')
    return value


def select(args):
    if args.target == 'cancel':
        return None
    directory = personal.checked_path(args.directory)
    top, children = inspect(directory)
    if args.target == 'inspect':
        print('Select new, current, an existing child directory, or cancel.')
        return None
    if args.parent:
        raise ValueError('Use --directory with --target')
    if args.target == 'new':
        args.name = identifier(args.name, '새 프로젝트 이름: ')
        root = directory / args.name
        available(root)
    else:
        if args.name and args.name != directory.name:
            raise ValueError('Current folder uses its existing name')
        root = directory
        args.name = root.name
    if children and args.target == 'current' and args.confirm_path != str(root):
        print('Select a new project, an existing child, cancel, or explicitly select this workspace root.')
        if args.apply:
            raise ValueError('Workspace root requires exact --confirm-path ' + str(root))
    if top and (args.target == 'new' or top != root):
        raise ValueError('Selected location lies inside ' + str(top) + '. Choose its root or a location outside.')
    if args.apply and args.confirm_path != str(root):
        raise ValueError('Preview first and confirm the absolute destination with --confirm-path ' + str(root))
    if top:
        if not personal.git(root, 'rev-parse', '--verify', 'HEAD', optional=True):
            raise ValueError('Selected Git root has no commit. Choose a location outside this Git root or prepare its first reviewed commit.')
        if not personal.git(root, 'show', 'HEAD:.harness/policy.json', optional=True):
            raise ValueError('Existing Git project: preview install_harness.py on its planning branch, review and commit the installation, then repeat current setup.')
        options = ['--repo', str(root)]
        if args.personal_name:
            options += ['--personal-name', args.personal_name]
        if args.host:
            options += ['--host', args.host]
        if args.host_observation:
            options += ['--host-observation', args.host_observation]
        if args.apply:
            options.append('--apply')
        personal.main(options)
        return None
    if args.target == 'current':
        primary = root / (root.name + '_main')
        if primary.is_dir() and (primary/'.git').is_dir():
            saved = personal.profile(primary)
            if saved and saved.get('workspace') == str(root):
                options = ['--repo', str(primary)]
                if args.personal_name:
                    options += ['--personal-name', args.personal_name]
                if args.host:
                    options += ['--host', args.host]
                if args.host_observation:
                    options += ['--host-observation', args.host_observation]
                personal.main(options)
                return None
    args.personal_name = identifier(args.personal_name, '개인 브랜치에 사용할 이름: ')
    args.plan_branch = 'personal/' + args.personal_name + '/plan'
    args.dev_branch = 'personal/' + args.personal_name + '/dev'
    return root.parent, root, args.target == 'current'
