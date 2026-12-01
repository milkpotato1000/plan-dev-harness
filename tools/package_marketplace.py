"""Build or verify the self-contained Claude plugin shipped in the Git marketplace."""
import hashlib
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from install_skill import files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='refresh generated files from the manual skill payload')
    args = parser.parse_args()
    plugin = ROOT / 'plugins/plan-dev-harness'
    inventory = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in sorted((ROOT/'assets/scripts').glob('*.py'))}
    manifest_path = ROOT/'assets/runtime-manifest.json'
    expected_inventory = json.dumps(inventory,sort_keys=True,indent=2)+'\n'
    if args.write:
        manifest_path.write_text(expected_inventory)
    if not manifest_path.exists() or manifest_path.read_text()!=expected_inventory:
        raise SystemExit('Runtime manifest differs from source')
    payload = files()
    expected = {Path('skills/plan-dev-harness') / name: raw for name, raw in payload.items()}
    manifest = dict(name='plan-dev-harness', version=payload['VERSION'].decode().strip(),
                    description='Set up and maintain a Git-based plan/dev workspace.',
                    author={'name': 'milkpotato1000'}, license='MIT')
    expected[Path('.claude-plugin/plugin.json')] = (json.dumps(manifest, indent=2) + '\n').encode()
    codex = dict(manifest, skills='./skills/',
                 interface=dict(displayName='Plan/dev harness', shortDescription='Set up linked plan/dev worktrees'))
    expected[Path('.codex-plugin/plugin.json')] = (json.dumps(codex, indent=2) + '\n').encode()
    for relative, raw in expected.items():
        target = plugin / relative
        if args.write:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            if relative.parts[0] == 'skills':
                source = ROOT.joinpath(*relative.parts[2:])
                target.chmod(source.stat().st_mode & 0o777)
        if not target.is_file() or target.read_bytes() != raw:
            raise SystemExit(f'Stale plugin file: {relative}. Run with --write.')
    allowed = set(expected) | {Path('README.md')}
    extras = [p for p in plugin.rglob('*') if p.is_file() and p.relative_to(plugin) not in allowed
              and '__pycache__' not in p.parts]
    if extras:
        raise SystemExit(f'Unexpected plugin file: {extras[0].relative_to(plugin)}')
    print(f"Verified {len(payload)} skill files and plugin manifest for {manifest['version']}")


if __name__ == '__main__':
    main()
