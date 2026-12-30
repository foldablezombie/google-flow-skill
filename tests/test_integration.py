"""Offline lifecycle and handoff tests in an isolated Codex home."""
import json
import os
from pathlib import Path
import types
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode=True
SCRIPTS = Path(__file__).resolve().parents[1] / "google-flow" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import portable
import integration as plugin
import media


class Integration(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name).resolve()/'테스트 Codex'
        env=patch.dict(os.environ,CODEX_HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        _,self.flow,self.host=plugin.roots()
        (self.host/'scripts').mkdir(parents=True)
        for name in ('capsule.py','run_concat.py','remake_reference.py'):
            (self.host/'scripts'/name).touch()
        self.md=self.host/'SKILL.md'
        self.before=b'---\nname: capsule-cinema\n---\n\n## Route the request\n\nLocal customization\n'
        self.md.write_bytes(self.before)
        self.run_dir=self.host/'output'/'sample'
        self.run_dir.mkdir(parents=True)
        self.w=self.run_dir/'work/google-flow'

    def test_distribution_manifest(self):
        import shutil
        package = self.home / 'source'
        shutil.copytree(plugin.SOURCE, package)
        (package / 'local-only.txt').write_text('fixture')
        (package / 'scripts' / 'extra.py').touch()
        with patch.object(plugin, 'SOURCE', package):
            plugin.manage('install')
            self.assertIsNone(plugin.manage('install')['backup'])
        self.assertEqual(set(plugin.packaged_files(self.flow)), {Path(f) for f in plugin.FILES})

    def test_install_without_link(self):
        self.md.write_bytes(b'Unrecognized version')
        with self.assertRaises(ValueError):
            plugin.manage('install')
        self.assertFalse(self.flow.exists())
        result = plugin.manage('install', standalone=True)
        self.assertTrue(result['installed'])
        self.assertFalse(result['hook'])
        plugin.manage('uninstall')
        self.assertEqual(self.md.read_bytes(), b'Unrecognized version')

    def test_migrate_provider_preference(self):
        old = plugin.patch(self.before, True).replace(plugin.BLOCK.encode(), plugin.OLD_BLOCK.encode())
        self.md.write_bytes(old)
        self.assertTrue(plugin.manage('install')['active'])
        self.assertNotIn(b'prefer $google-flow', self.md.read_bytes())
        self.assertIn(b'only when the user or project selects', self.md.read_bytes())
        plugin.manage('uninstall')
        self.assertEqual(self.md.read_bytes(), self.before)

    def test_protect_unrelated_installation(self):
        (self.flow/'scripts').mkdir(parents=True)
        (self.flow/'SKILL.md').write_bytes(b'---\nname: google-flow\n---\n')
        (self.flow/'scripts/integration.py').touch()
        for action in ['install', 'uninstall']:
            with self.assertRaises(ValueError):
                plugin.manage(action)
        self.assertTrue(self.flow.exists())
        self.assertEqual(self.md.read_bytes(), self.before)

    def test_installed_example(self):
        plugin.manage('install', standalone=True)
        self.queue('draft', SCRIPTS.parents[1]/'examples/greenhouse.json')
        self.queue('init')
        result = self.queue('status')
        self.assertEqual(result['next'], 'leaf')
        self.assertEqual(result['jobs']['drop']['state'], 'blocked')
        self.assertEqual(result['credits']['limit'], 0)
        self.queue('reserve', 'leaf', '--quote', 1, '--balance', 10, '--project', 'fixture', fail=True)

    def test_install_remove_install(self):
        for _ in range(2):
            self.assertTrue(plugin.manage('install')['active'])
            self.assertTrue(plugin.manage('install')['active'])
            self.assertEqual(self.md.read_text(encoding='utf-8').count(plugin.BEGIN),1)
            self.assertFalse(plugin.manage('uninstall')['active'])
            self.assertEqual(self.md.read_bytes(),self.before)
            self.assertFalse(plugin.manage('uninstall')['hook'])
            self.assertTrue(self.run_dir.is_dir())

    def test_other_edits_and_manual_removal(self):
        plugin.manage('install')
        self.md.write_bytes(self.md.read_bytes()+b'new content\n')
        self.flow.rename(self.home/'moved')
        self.assertFalse(plugin.describe()['active'])
        plugin.manage('uninstall')
        self.assertEqual(self.md.read_bytes(),self.before+b'new content\n')

    def test_fail_closed(self):
        plugin.manage('install')
        self.md.write_text(self.md.read_text(encoding='utf-8').replace(plugin.END,'edited'))
        with self.assertRaises(ValueError):
            plugin.manage('uninstall')
        self.assertTrue(self.flow.is_dir())

    def test_windows_text_and_uninstall(self):
        original=self.before.replace(b'Local customization','개인 설정'.encode()).replace(b'\n', b'\r\n')
        self.md.write_bytes(original)
        self.assertEqual(plugin.manage('install')['default_browser'],'iab')
        self.assertTrue(plugin.describe()['active'])
        self.assertIn(b'\r\n',self.md.read_bytes())
        plugin.manage('uninstall')
        self.assertEqual(self.md.read_bytes(),original)

    def test_byte_lock_contention(self):
        # Exercise Windows API arguments and exception cleanup even on POSIX.
        from unittest.mock import Mock
        api=types.SimpleNamespace(LK_NBLCK=2,LK_UNLCK=0,locking=Mock(side_effect=[
            PermissionError('busy'),None,None]))
        with patch.dict(sys.modules,msvcrt=api),patch.object(portable,'os',types.SimpleNamespace(name='nt')):
            with self.assertRaisesRegex(RuntimeError,'inside'):
                with portable.file_lock(self.home/'test.lock'):
                    raise RuntimeError('inside')
        self.assertEqual([x.args[1:] for x in api.locking.call_args_list],[(2,1),(2,1),(0,1)])

    def test_standalone(self):
        self.host.rename(self.home/'later')
        self.assertFalse(plugin.manage('install')['active'])
        self.assertTrue(plugin.complete(self.flow))
        (self.home/'later').rename(self.host)
        self.assertTrue(plugin.manage('install')['active'])

    def invoke(self,prog,*args,fail=False):
        cmd=[sys.executable,str(self.flow/'scripts'/prog),*map(str,args)]
        proc=subprocess.run(cmd,text=True,encoding='utf-8',capture_output=True)
        if fail:
            self.assertNotEqual(proc.returncode,0)
        else:
            self.assertEqual(proc.returncode,0,proc.stderr)
            return json.loads(proc.stdout)

    def queue(self,*args,fail=False):
        return self.invoke('flow.py','-w',self.w,*args,fail=fail)

    def finish(self,ids):
        src=self.home/'clip.mp4'
        media.run('ffmpeg','-f','lavfi','-i','color=red:s=160x90:d=2:r=24','-c:v','libx264',src)
        self.queue('init')
        self.invoke('capsule_bridge.py','handoff',self.run_dir,fail=True)
        for k in ids:
            self.queue('import',k,src)
            self.queue('accept',k,'--note','fixture')
        result=self.invoke('capsule_bridge.py','handoff',self.run_dir)
        self.assertEqual(self.queue('status')['credits']['confirmed'],0)
        return json.loads(Path(result['path']).read_text(encoding='utf-8'))

    def test_storyboard(self):
        plugin.manage('install')
        sb=self.run_dir/'storyboard.json'
        sb.write_text(json.dumps(dict(storyboard=[dict(index=i,video_prompt='rain',duration=i) for i in [2,1]])))
        first=self.invoke('capsule_bridge.py','prepare',self.run_dir)
        self.assertFalse(first['reused'])
        self.assertTrue(self.invoke('capsule_bridge.py','prepare',self.run_dir)['reused'])
        clips=self.finish(['s01','s02'])
        self.assertEqual([media.inspect(p)['seconds'] for p in clips],[1,2])
        self.invoke('capsule_bridge.py','check',self.run_dir,'--video',clips[0],fail=True)
        review=Path(self.queue('render')['folder'])/'review.mp4'
        result=self.invoke('capsule_bridge.py','check',self.run_dir,'--video',review)
        self.assertEqual(result['status'],'pass')
        self.assertEqual(result['expected_frames'],72)
        sb.write_text('{}')
        self.invoke('capsule_bridge.py','prepare',self.run_dir,fail=True)
        self.invoke('capsule_bridge.py','handoff',self.run_dir,fail=True)
        plugin.manage('uninstall')
        self.assertTrue(all(Path(p).is_file() for p in clips))

    def test_remake(self):
        plugin.manage('install')
        src=self.home/'jobs.json'
        jobs=[dict(executor='keep_original'),dict(executor='local_ffmpeg')]
        for i in (1,2):
            jobs.append(dict(executor='capsule_cinema',id=f'G2-{i}',unit='G2',part=i,parts=2,shots=[3,4],
                             params=dict(prompt='test',duration=2),trim_to=1.5))
        src.write_text(json.dumps(dict(jobs=jobs[:-1])))
        self.invoke('capsule_bridge.py','prepare',self.run_dir,'--remake',src,fail=True)
        src.write_text(json.dumps(dict(jobs=jobs)))
        self.invoke('capsule_bridge.py','prepare',self.run_dir,'--remake',src)
        results=self.finish(['r-g2-1','r-g2-2'])['results']
        self.assertEqual(list(results),['G2-1','G2-2'])
        self.assertEqual(results['G2-2']['shots'],[3,4])
        self.assertEqual(results['G2-1']['trim_to'],1.5)


if __name__=='__main__':
    unittest.main(verbosity=2)
