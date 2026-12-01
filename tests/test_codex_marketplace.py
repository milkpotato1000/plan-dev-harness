"""Exercise the official Codex Git marketplace and skill discovery in isolated configuration."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

from test_marketplace import ROOT, PLUGIN, SKILL, IDENTIFIER, snapshot


def discovered(config_env, project):
    with subprocess.Popen(['codex','app-server','--listen','stdio://'], cwd=project, env=config_env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          text=True) as server:
        timeout = threading.Timer(30, server.kill)
        timeout.start()
        try:
            def request(msg):
                server.stdin.write(json.dumps(msg)+'\n')
                server.stdin.flush()
                if 'id' in msg:
                    for line in server.stdout:
                        reply=json.loads(line)
                        if reply.get('id') == msg['id']:
                            if 'error' in reply:
                                raise ValueError(reply['error'])
                            return reply['result']
                    raise RuntimeError('Codex closed its discovery connection')
            request(dict(id=1,method='initialize',params=dict(clientInfo=dict(name='fixture',version='1'),
                                                             capabilities=dict(experimentalApi=True))))
            request(dict(method='initialized'))
            result=request(dict(id=2,method='skills/list',params=dict(cwds=[str(project)],forceReload=True)))
            return [s for row in result['data'] for s in row['skills']]
        finally:
            timeout.cancel()
            server.terminate()


@unittest.skipUnless(shutil.which('codex'), 'Codex CLI required for installation and discovery')
class CodexMarketplaceTests(unittest.TestCase):
    def test_git_install_and_cache_upgrade(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve()
            repo, config, project = (base/name for name in ('repo','codex','project'))
            for path in (repo,config,project):
                path.mkdir()
            env=dict(os.environ,CODEX_HOME=str(config),GIT_CONFIG_GLOBAL=str(base/'gitconfig'),
                     GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1')
            env.pop('CODEX_THREAD_ID',None)
            for name in [PLUGIN,Path('.agents/plugins')]:
                shutil.copytree(ROOT/name,repo/name)
            def run(*args,cwd=repo):
                result=subprocess.run(args,cwd=cwd,env=env,capture_output=True,text=True,timeout=90)
                self.assertEqual(result.returncode,0,result.stderr)
                return result.stdout
            def cli(*args):
                return json.loads(run('codex','plugin',*args,'--json',cwd=project))
            def publish(version):
                manifest=repo/PLUGIN/'.codex-plugin/plugin.json'
                metadata=json.loads(manifest.read_text())
                metadata['version']=version
                manifest.write_text(json.dumps(metadata)+'\n')
                (repo/PLUGIN/SKILL/'VERSION').write_text(version+'\n')
                from test_marketplace import fixture_runtime
                fixture_runtime(repo/PLUGIN/SKILL,version)
                run('git','add','.')
                run('git','commit','-qm','Version '+version)
            run('git','init','-b','dev')
            run('git','config','user.name','Fixture')
            run('git','config','user.email','fixture@example.invalid')
            url='https://codex-marketplace.invalid/project.git'
            run('git','config','--global','url.'+repo.as_uri()+'.insteadOf',url)
            manual=config/'skills/plan-dev-harness'
            manual.mkdir(parents=True)
            (manual/'SKILL.md').write_text('---\nname: custom-fixture\ndescription: Local example\n---\nLocal changes\n')
            run(sys.executable,'-B',str(ROOT/'scripts/bootstrap_workspace.py'),'--parent',str(project),
                '--name','sample','--author-name','Fixture','--author-email','fixture@example.invalid','--apply')
            dev=project/'sample/sample_dev'
            run(sys.executable,'-B','scripts/workflow_control.py','pause','--scope','role','--request','Fixture stop',cwd=dev)
            (dev/'draft.txt').write_text('pending work')
            before=snapshot(manual),snapshot(project),run('git','rev-parse','HEAD',cwd=dev)

            def verify(version,cache):
                self.assertTrue(cache.is_relative_to(config))
                self.assertEqual(snapshot(cache/SKILL),snapshot(repo/PLUGIN/SKILL))
                self.assertTrue(any(row['enabled'] and row['version']==version and row['pluginId']==IDENTIFIER for row in
                                    cli('list','--marketplace','plan-dev-tools')['installed']))
                skills=discovered(env,dev)
                self.assertTrue(any(s['name']=='plan-dev-harness:plan-dev-harness' and
                                    Path(s['path']).resolve()==cache/SKILL/'SKILL.md' for s in skills),
                                [(s.get('name'),Path(s['path']).name) for s in skills])
                run(sys.executable,'-B',str(cache/SKILL/'scripts/bootstrap_workspace.py'),
                    '--target','inspect','--directory',str(project),cwd=dev)
                selected=base/('setup-'+version)
                run(sys.executable,'-B',str(cache/SKILL/'scripts/bootstrap_workspace.py'),
                    '--target','new','--directory',str(base),'--name',selected.name,
                    '--personal-name','tester','--author-name','Fixture','--author-email','test@example.invalid',
                    '--confirm-path',str(selected),'--apply','--connection','connect')
                grant=json.loads(run(sys.executable,'-B',str(cache/SKILL/'scripts/handoff_grant.py'),
                                     '--repo',str(selected/'personal/tester/plan'),'status'))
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
                role=json.loads(run(sys.executable,'-B',str(cache/SKILL/'scripts/project_root.py'),'dev',cwd=selected))
                self.assertEqual(role['worktree'],str(selected/'personal/tester/dev'))
                remote=selected.parent/('deploy-'+version+'.git')
                run('git','init','--bare','-b','main',str(remote),cwd=selected)
                run('git','remote','add','origin',str(remote),cwd=selected)
                run('git','push','origin','main',cwd=selected)
                self.assertIn('Nothing to deploy',run(sys.executable,'-B',str(cache/SKILL/'scripts/deploy_completed.py'),
                                                       '--publish','--verify',sys.executable,'--version',cwd=selected))
                self.assertEqual(before,(snapshot(manual),snapshot(project),run('git','rev-parse','HEAD',cwd=dev)))
                from test_marketplace import exercise_personal_push
                exercise_personal_push(run,selected)
                return cache
            publish('0.0.1')
            catalog=Path(cli('marketplace','add',url,'--ref','dev')['installedRoot'])
            installed=cli('add',IDENTIFIER)
            self.assertEqual(installed['version'],'0.0.1')
            previous=verify('0.0.1',Path(installed['installedPath']))
            latest=(ROOT/'VERSION').read_text().strip()
            publish(latest)
            cli('marketplace','upgrade','plan-dev-tools')
            self.assertEqual((catalog/PLUGIN/SKILL/'VERSION').read_text().strip(),latest)
            from test_marketplace import check_existing_runtime
            check_existing_runtime(self,run,base/'setup-0.0.1',latest)
            self.assertNotEqual(previous,verify(latest,previous.parent/latest))
