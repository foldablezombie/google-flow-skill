"""Exercise the two host installations and the Claude upload without a live account."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'google-flow'
INSTALL = SOURCE/'scripts/integration.py'
ARCHIVE = ROOT/'dist/google-flow-claude.zip'


class ClaudeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name).resolve()
        self.claude = self.tmp/'Claude 설정'
        self.codex = self.tmp/'Codex settings'
        self.env = dict(os.environ, CLAUDE_CONFIG_DIR=str(self.claude), CODEX_HOME=str(self.codex))
        self.env.pop('GOOGLE_FLOW_DATA_DIR', None)
        self.skill = self.claude/'skills/google-flow'
        self.flow = self.skill/'scripts/flow.py'
        self.example = self.tmp/'shots.json'
        self.example.write_text(json.dumps(dict(jobs=[
            dict(id='test',kind='video',duration=3,prompt='a leaf')])),encoding='utf-8')

    def run_cli(self, *args, fail=False):
        r = subprocess.run([sys.executable, '-B', *map(str, args)], cwd=self.tmp,
                           env=self.env, capture_output=True, text=True, encoding='utf-8')
        if fail:
            self.assertNotEqual(r.returncode, 0)
            return
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def install(self, target='claude'):
        return self.run_cli(INSTALL, 'install', '--target', target)

    def test_independent_installs_and_capsule(self):
        for home in (self.codex, self.claude):
            sibling = home/'skills/capsule-cinema'
            (sibling/'scripts').mkdir(parents=True)
            (sibling/'scripts/capsule.py').touch()
            (sibling/'SKILL.md').write_bytes(b'# Capsule\r\n## Route the request\r\n\r\nCustom\r\n')
        host = self.claude/'skills/capsule-cinema/SKILL.md'
        before = host.read_bytes()
        self.assertTrue(self.install('codex')['active'])
        codex_host = self.codex/'skills/capsule-cinema/SKILL.md'
        original = codex_host.read_bytes()
        self.assertEqual(host.read_bytes(), before)
        self.assertTrue(self.install()['active'])
        self.assertIsNone(self.install()['backup'])
        self.assertIn(b'/google-flow', host.read_bytes())
        self.assertNotIn(b'$google-flow', host.read_bytes())
        self.assertFalse((self.skill/'agents/openai.yaml').exists())
        self.assertTrue((self.codex/'skills/google-flow/agents/openai.yaml').exists())
        self.assertTrue(self.run_cli(self.skill/'scripts/integration.py','status')['active'])
        self.assertFalse(self.run_cli(INSTALL,'uninstall','--target','claude')['installed'])
        self.assertEqual(host.read_bytes(), before)
        self.assertEqual(codex_host.read_bytes(), original)
        self.assertTrue(self.run_cli(INSTALL,'status')['active'])

    def test_claude_browser_and_budget(self):
        self.install()
        for mode in ('flow','studio','auto'):
            args = [self.flow,'-w',mode]
            self.run_cli(*args,'draft',self.example)
            self.run_cli(*args,'init','--mode',mode,'--limit','3')
            spec = self.run_cli(*args,'show','test')
            self.assertEqual(spec['browser']['id'],'chrome')
            if mode != 'flow':
                self.assertEqual(spec['required_ui'],'No API key selected')
                self.run_cli(*args,'studio-reserve','test','--key-state','paid',
                             '--seconds',3,'--resolution','360p',fail=True)
        args = [self.flow,'-w','auto']
        ticket = self.run_cli(*args,'studio-reserve','test','--key-state','No API key selected',
                              '--seconds',3,'--resolution','360p')['ticket']
        r = self.run_cli(*args,'failed','test',ticket,'--outcome','quota','--evidence','mock limit')
        self.assertEqual(r['next_route']['provider'],'flow')
        self.assertEqual(r['next_route']['browser']['id'],'chrome')
        self.assertEqual(r['credits']['confirmed'],0)
        self.run_cli(*args,'reserve','test','--project','local','--balance',5,'--quote',4,fail=True)
        self.assertTrue((self.claude/'google-flow/studio-usage.json').exists())
        self.assertFalse(self.codex.exists())
        self.assertEqual(self.run_cli(SOURCE/'scripts/flow.py','usage')['daily'][0]['quota_hits'],0)
        self.env['GOOGLE_FLOW_DATA_DIR'] = str(self.claude/'google-flow')
        self.assertEqual(self.run_cli(SOURCE/'scripts/flow.py','usage')['daily'][0]['quota_hits'],1)
        self.assertEqual(self.run_cli(self.flow,'usage')['daily'][0]['quota_hits'],1)

    def test_zip_is_reproducible_and_runs_outside_home(self):
        built = self.tmp/'claude.zip'
        subprocess.run([sys.executable,'-B',str(ROOT/'tools/package_claude.py'),'--output',str(built)],
                       check=True,capture_output=True,env=self.env)
        self.assertEqual(ARCHIVE.read_bytes(),built.read_bytes())
        with zipfile.ZipFile(ARCHIVE) as z:
            names = z.namelist()
            self.assertIn('google-flow/SKILL.md',names)
            self.assertIn('google-flow/LICENSE',names)
            self.assertNotIn('google-flow/agents/openai.yaml',names)
            self.assertTrue(all(n.startswith('google-flow/') and '..' not in n for n in names))
            self.assertEqual(z.testzip(),None)
            z.extractall(self.tmp)
        flow = self.tmp/'google-flow/scripts/flow.py'
        info = self.run_cli(flow,'runtime')
        self.assertEqual(info['host'],'claude')
        self.assertFalse(info['browser_verified'])
        self.assertEqual(Path(info['studio_ledger']),self.claude/'google-flow/studio-usage.json')
        self.run_cli(flow,'draft',ROOT/'examples/greenhouse.json')
        self.assertEqual(self.run_cli(flow,'init')['next'],'leaf')
        self.assertFalse(self.codex.exists())

    def test_project_copy_and_default_codex(self):
        folder = self.tmp/'.claude/skills/google-flow'
        shutil.copytree(SOURCE,folder)
        info = self.run_cli(folder/'scripts/flow.py','runtime')
        self.assertEqual((info['host'],info['flow_browser']),('claude','chrome'))
        info = self.run_cli(SOURCE/'scripts/flow.py','runtime')
        self.assertEqual((info['host'],info['flow_browser']),('codex','iab'))
        self.assertFalse(self.claude.exists())
        self.assertFalse(self.codex.exists())

    def test_shared_config_cannot_replace_other_host(self):
        self.env['CLAUDE_CONFIG_DIR'] = str(self.codex)
        self.run_cli(INSTALL,'install','--target','claude',fail=True)
        self.assertFalse(self.codex.exists())


if __name__ == '__main__':
    unittest.main()
