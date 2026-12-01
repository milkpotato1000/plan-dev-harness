"""Verify marketplace packaging and a real two-version Claude CLI update without user configuration."""
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = Path('plugins/plan-dev-harness')
SKILL = Path('skills/plan-dev-harness')
IDENTIFIER = 'plan-dev-harness@plan-dev-tools'


def fixture_runtime(skill, version):
    command=skill/'assets/scripts/role_connection.py'
    original=(ROOT/'assets/scripts/role_connection.py').read_text()
    start=original.index("if __name__=='__main__':")
    command.write_text(original[:start]+f"if __name__=='__main__' and sys.argv[1:]==['--fixture-version']:\n    print({version!r})\n    sys.exit(0)\n"+original[start:])
    manifest=skill/'assets/runtime-manifest.json'
    table=json.loads(manifest.read_text())
    table[command.name]=hashlib.sha256(command.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(table,sort_keys=True,indent=2)+'\n')


def check_existing_runtime(case, run, project, version):
    feature=project.parent/(project.name+'-feature')
    run('git','worktree','add','-b','fixture-feature',str(feature),'main',cwd=project)
    for tree in (feature,project/'personal/tester/dev',project/'personal/tester/plan',project):
        case.assertEqual(run(sys.executable,'-B','scripts/role_connection.py','--fixture-version',cwd=tree).strip(),version)
        info=json.loads(run('git','harness','doctor',cwd=tree))
        case.assertEqual(info['version'],version)
        case.assertEqual(info['installation_version'],'0.0.1')
        case.assertEqual(run('./harness','role_connection','--fixture-version',cwd=tree).strip(),version)


def exercise_personal_push(run, selected):
    tree=selected/'personal/tester/plan'
    card=tree/'docs/planning/plans/P902.md'
    card.write_text((card.parent/'_TEMPLATE.md').read_text().replace('P001','P902')
                    .replace('> 준비: 초안','> 준비: 준비 완료').replace('> 승인 근거: 미확정','> 승인 근거: fixture'))
    run('git','add',str(card),cwd=tree)
    run('git','commit','-qm','P902 marketplace push test',cwd=tree)
    cmd=['git','harness','pair_push']
    key='P902-market'
    run(*cmd,'request',key,'--scope','plan','--reference','fixture request','--remote','origin',cwd=tree)
    inspection=json.loads(run(*cmd,'inspect',key,cwd=tree))
    run(*cmd,'publish',key,'--review',inspection['review'],cwd=tree)
    observed=run('git','ls-remote','--heads','origin','refs/heads/personal/tester/plan',cwd=tree).split()[0]
    if observed!=inspection['target']:
        raise AssertionError('Remote personal branch differs from reviewed target')


def snapshot(directory):
    return {p.relative_to(directory): hashlib.sha256(p.read_bytes()).digest()
            for p in directory.rglob('*') if p.is_file() and '.git' not in p.parts}


class MarketplaceTests(unittest.TestCase):
    def test_package_matches_distribution(self):
        subprocess.run([sys.executable, '-B', str(ROOT / 'tools/package_marketplace.py')], check=True)

    @unittest.skipUnless(shutil.which('claude'), 'Claude CLI required for actual marketplace installation')
    def test_install_and_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            config = base / 'claude'
            repo = base / 'market'
            repo.mkdir()
            env = dict(os.environ, CLAUDE_CONFIG_DIR=str(config), GIT_CONFIG_GLOBAL=str(base / 'gitconfig'),
                       GIT_CONFIG_NOSYSTEM='1', PYTHONDONTWRITEBYTECODE='1',
                       CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1')
            def run(*args, cwd=repo):
                result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout

            for name in (PLUGIN, Path('.claude-plugin')):
                shutil.copytree(ROOT / name, repo / name)
            run('git','init','-b','main')
            run('git','config','user.name','Marketplace fixture')
            run('git','config','user.email','fixture@example.invalid')
            remote = base / 'origin.git'
            run('git','init','--bare','-b','main',str(remote))
            run('git','remote','add','origin',str(remote))
            # The real CLI clones and fetches from an isolated Git remote on disk.
            url = 'https://marketplace-test.invalid/harness.git'
            run('git','config','--global',f'url.{remote.as_uri()}.insteadOf',url)
            skill = repo / PLUGIN / SKILL
            manual_parent = config / 'skills'
            run(sys.executable,'-B',str(skill/'scripts/install_skill.py'),'--agent','claude',
                '--skills-dir',str(manual_parent),'--apply')
            (manual_parent/'plan-dev-harness/SKILL.md').write_text('Manual local changes\n')
            run(sys.executable,'-B',str(skill/'scripts/bootstrap_workspace.py'),'--parent',str(base),
                '--name','workspace','--author-name','Fixture','--author-email','test@example.invalid','--apply')
            project = base/'workspace/workspace_dev'
            run(sys.executable,'-B','scripts/workflow_control.py','pause','--scope','role',
                '--request','Fixture user stop',cwd=project)
            (project/'work-in-progress.txt').write_text('Pending local work')
            before = snapshot(project), snapshot(manual_parent), run('git','rev-parse','HEAD',cwd=project)

            def cli(*args):
                return run('claude','plugin',*args,cwd=project)

            manifest = repo/PLUGIN/'.claude-plugin/plugin.json'
            def publish(version):
                metadata = json.loads(manifest.read_text())
                metadata['version'] = version
                manifest.write_text(json.dumps(metadata,indent=2)+'\n')
                (skill/'VERSION').write_text(version+'\n')
                fixture_runtime(skill,version)
                run('git','add','.')
                run('git','commit','-m','Fixture '+version)
                run('git','push','origin','main')

            def verify(version):
                rows = json.loads(cli('list','--json'))
                row = next(r for r in rows if r['id'] == IDENTIFIER)
                self.assertTrue(row['enabled'])
                self.assertEqual(row['version'],version)
                cache = Path(row['installPath'])
                self.assertTrue(cache.is_relative_to(config))
                self.assertEqual(snapshot(cache / SKILL),snapshot(skill))
                self.assertIn('Skills (1)  plan-dev-harness',cli('details',IDENTIFIER))
                run(sys.executable,'-B',str(cache/SKILL/'scripts/bootstrap_workspace.py'),
                    '--parent',str(base),'--name','preview',cwd=project)
                self.assertFalse((base/'preview').exists())
                installed = cache / SKILL
                selected = base / ('selected-' + version)
                selected.mkdir()
                run(sys.executable,'-B',str(installed/'scripts/bootstrap_workspace.py'),
                    '--target','current','--directory',str(selected),'--personal-name','tester',
                    '--author-name','Fixture','--author-email','test@example.invalid',
                    '--confirm-path',str(selected),'--apply','--connection','connect',cwd=project)
                grant=json.loads(run(sys.executable,'-B',str(installed/'scripts/handoff_grant.py'),
                                     '--repo',str(selected/'personal/tester/plan'),'status',cwd=project))
                self.assertEqual(grant['choice'],'allow')
                plan_role=selected/'personal/tester/plan'
                dev_role=selected/'personal/tester/dev'
                report=dev_role/'docs/feedback/dev/reviews/P901-cache.md'
                report.parent.mkdir(exist_ok=True,parents=True)
                report.write_text('Isolated cache verification\n')
                run('git','add','--',str(report),cwd=dev_role)
                run('git','commit','-qm','Fixture report',cwd=dev_role)
                queued=json.loads(run(sys.executable,'-B','scripts/result_inbox.py','list',cwd=plan_role))
                self.assertEqual([row['key'] for row in queued],['P901-cache'])
                role=json.loads(run(sys.executable,'-B',str(installed/'scripts/project_root.py'),'dev',cwd=selected))
                self.assertEqual(role['worktree'],str(selected/'personal/tester/dev'))
                remote=selected.parent/('deploy-'+version+'.git')
                run('git','init','--bare','-b','main',str(remote),cwd=selected)
                run('git','remote','add','origin',str(remote),cwd=selected)
                run('git','push','origin','main',cwd=selected)
                self.assertIn('Nothing to deploy',run(sys.executable,'-B',str(installed/'scripts/deploy_completed.py'),
                                                       '--publish','--verify',sys.executable,'--version',cwd=selected))
                self.assertEqual(run('git','branch','--show-current',cwd=selected/'personal/tester/dev').strip(),
                                 'personal/tester/dev')
                for link in re.findall(r'\]\(([^)]+)\)', (installed/'SKILL.md').read_text()):
                    target = link.split('#')[0]
                    if target and '://' not in target:
                        self.assertTrue((installed/target).is_file(),target)
                sample = base / ('install-' + version)
                run('git','init','-b','plan',str(sample))
                run(sys.executable,'-B',str(installed/'scripts/install_harness.py'),'--repo',str(sample),
                    '--protect','specs','--agent','both','--apply',cwd=project)
                self.assertEqual(json.loads((sample/'.harness/installation.json').read_text())['version'],version)
                self.assertTrue((sample/'docs/planning/plans/_TEMPLATE.md').is_file())
                self.assertEqual(before,(snapshot(project),snapshot(manual_parent),run('git','rev-parse','HEAD',cwd=project)))
                exercise_personal_push(run,selected)
                return cache

            final = (ROOT/'VERSION').read_text().strip()
            publish('0.0.1')
            cli('validate',str(repo/'.claude-plugin/marketplace.json'))
            cli('validate',str(manifest))
            cli('marketplace','add',url)
            cli('install',IDENTIFIER)
            previous = verify('0.0.1')
            publish(final)
            cli('marketplace','update','plan-dev-tools')
            cli('update',IDENTIFIER)
            check_existing_runtime(self,run,base/'selected-0.0.1',final)
            self.assertNotEqual(previous,verify(final))
