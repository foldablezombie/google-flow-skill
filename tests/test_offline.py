"""Local regression checks, no account, network connection or real project required."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode=True
SCRIPTS = Path(__file__).resolve().parents[1] / "google-flow" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import media


class QueueTest(unittest.TestCase):
    def setUp(self):
        sandbox=tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.p=Path(sandbox.name)
        self.root=self.p/'새 프로젝트'
        self.art=self.p/'art.png'
        self.src=self.p/'original.mp4'
        media.run('ffmpeg','-f','lavfi','-i','color=green:s=160x90','-frames:v',1,self.art)
        media.run('ffmpeg','-f','lavfi','-i','color=blue:s=160x90:r=24:d=3','-f','lavfi',
                  '-i','sine=duration=3','-c:v','libx264','-c:a','aac',self.src)
        self.batch=self.p/'batch.json'
        self.batch.write_text(json.dumps(dict(jobs=[
            dict(id='a',kind='image',prompt='new leaf',refs=['art.png']),
            dict(id='b',kind='video',start_frame='@a',prompt='rain',duration=1.5)])))
        self.call('draft',self.batch)
        self.call('init','--limit',10)

    def cmd(self,*args):
        return [sys.executable,str(SCRIPTS/'flow.py'),'-w',str(self.root),*map(str,args)]

    def call(self,*args,fail=False):
        p=subprocess.run(self.cmd(*args),text=True,encoding='utf-8',capture_output=True)
        self.assertEqual(p.returncode,2 if fail else 0,p.stderr or p.stdout)
        if not fail:
            return json.loads(p.stdout)

    def reserve(self,k,quote,fail=False):
        return self.call('reserve',k,'--project','mock','--quote',quote,'--balance',20,fail=fail)

    def test_estimates(self):
        prices=self.p/'quote.json'
        prices.write_text('{"a": 3}')
        result=self.call('estimate',prices)
        self.assertEqual(result['unknown'],['b'])
        self.assertIsNone(result['over_limit'])
        prices.write_text('{"a": 3, "b": 8}')
        self.assertTrue(self.call('estimate',prices)['over_limit'])
        self.call('import','a',self.art)
        self.assertEqual(self.call('estimate',prices)['projected_remaining'],2)

    def test_recovery(self):
        self.reserve('b',3,fail=True)
        self.reserve('a',11,fail=True)
        self.call('reserve','a','--project','mock','--balance',0,'--quote',1,fail=True)
        t=self.reserve('a',6)['ticket']
        self.reserve('a',6,fail=True)
        self.call('redo','a','--reason','unknown',fail=True)
        self.call('submitted','a',t,'--receipt','fixture-1')
        self.call('collect','a','wrong',self.art,'--evidence','fixture',fail=True)
        self.call('collect','a',t,self.src,'--evidence','fixture',fail=True)
        self.call('collect','a',t,self.art,'--evidence','fixture')
        self.call('accept','a','--note','fixture')
        self.assertEqual(self.call('status')['credits']['available'],4)
        self.reserve('b',5,fail=True)
        self.call('settle','a',t,'--charged',5,'--evidence','fixture')
        self.call('settle','a',t,'--charged',0,'--evidence','fixture',fail=True)
        self.call('reserve','b','--project','other','--balance',20,'--quote',1,fail=True)
        u=self.reserve('b',5)['ticket']
        self.call('failed','b',u,'--charged',0,'--evidence','mock failed with no charge')
        self.call('redo','b','--reason','retry')
        v=self.reserve('b',5)['ticket']
        self.assertNotEqual(u,v)
        self.call('collect','b',v,self.src,'--charged',5,'--evidence','mock')
        self.call('accept','b','--note','fixture')
        self.assertEqual(self.call('render')['qa']['expected_frames'],36)
        self.call('redo','a','--reason','change',fail=True)
        self.call('redo','a','--reason','change','--cascade')
        self.assertEqual(self.call('status')['credits']['available'],0)
        self.assertEqual(self.call('status')['jobs']['b']['state'],'blocked')
        self.assertTrue(list((self.root/'assets/b').glob('*.mp4')))

    def test_immediate_credit_response(self):
        ticket=self.reserve('a',3)['ticket']
        result=self.call('collect','a',ticket,self.art,'--charged',3,'--evidence','mock')
        self.assertEqual(result['credits'],self.call('status')['credits'])
        self.assertEqual(result['credits']['confirmed'],3)
        self.assertEqual(result['credits']['available'],7)
        self.call('accept','a','--note','mock')
        ticket=self.reserve('b',5)['ticket']
        result=self.call('failed','b',ticket,'--charged',1,'--evidence','mock')
        self.assertEqual(result['credits'],self.call('status')['credits'])
        self.call('redo','b','--reason','mock')
        ticket=self.reserve('b',4)['ticket']
        self.call('collect','b',ticket,self.src,'--evidence','mock')
        result=self.call('settle','b',ticket,'--charged',4,'--evidence','mock')
        self.assertEqual(result['credits'],self.call('status')['credits'])
        self.assertEqual(result['credits']['confirmed'],8)

    def test_in_app_download(self):
        self.assertEqual(self.call('show','a')['browser']['id'],'iab')
        raw=self.p/'내장 다운로드'
        raw.write_bytes(self.art.read_bytes())
        t=self.reserve('a',0)
        self.assertEqual(t['spec']['browser']['project'],'mock')
        result=self.call('collect','a',t['ticket'],raw,'--evidence','local test','--charged',0)
        self.assertTrue(result['output'].endswith('.png'))
        self.call('accept','a','--note','local test')
        raw.write_bytes(b'not a video')
        self.call('import','b',raw,fail=True)
        raw.write_bytes(self.src.read_bytes())
        result=self.call('import','b',raw)
        self.assertTrue(result['output'].endswith('.mp4'))
        self.assertEqual((self.root/result['output']).read_bytes(),raw.read_bytes())

    def test_race(self):
        cmd=self.cmd('reserve','a','--project','mock','--quote',5,'--balance',20)
        processes=[subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE) for _ in range(2)]
        for proc in processes:
            proc.communicate()
        self.assertEqual(sorted(p.returncode for p in processes),[0,2])
        self.assertEqual(self.call('status')['credits']['reserved'],5)

    def test_changed_assets(self):
        self.art.write_bytes(b'unexpected')
        self.reserve('a',1,fail=True)
        self.call('init',fail=True)
        self.assertEqual(self.call('status')['credits']['reserved'],0)

    def test_rotated(self):
        self.root=self.p/'portrait'
        portrait=self.p/'rotate.mp4'
        help_text = subprocess.check_output([media.executable('ffmpeg'), '-hide_banner', '-h', 'full'])
        if b'-display_rotation' in help_text:
            media.run('ffmpeg','-display_rotation:v:0','90','-i',self.src,'-c','copy',portrait)
        else:
            media.run('ffmpeg','-i',self.src,'-metadata:s:v:0','rotate=90','-c','copy',portrait)
        self.batch.write_text(json.dumps(dict(jobs=[
            dict(id='one',kind='edit',start=1,end=2,prompt='portrait') ])))
        self.call('draft',self.batch,'--base',portrait)
        self.call('init')
        self.call('import','one',portrait)
        self.call('accept','one','--note','fixture')
        qa=self.call('render')['qa']
        self.assertEqual((qa['width'],qa['height']),(90,160))
        self.assertTrue(Path(self.call('status')['last_render']).exists())
        self.assertIn('review.mp4',(self.root/'index.html').read_text(encoding='utf-8'))

    def test_editor(self):
        self.root=self.p/'다른 편집'
        self.batch.write_text(json.dumps(dict(cuts=[
            dict(start=0,end=.5,gain=50),
            dict(start=.5,end=1.5,action='wave',ref='picture',approved=True)])))
        m=self.p/'refs.json'
        m.write_text('{"picture":"art.png"}')
        self.call('draft',self.batch,'--base',self.src,'--ref-map',m)
        self.assertEqual(self.call('init')['next'],'cut002')
        clip=Path(self.call('show','cut002')['source'])
        self.assertEqual(media.inspect(clip)['seconds'],1)
        self.call('import','cut002',clip)
        self.call('accept','cut002','--note','fixture')
        qa=self.call('render')['qa']
        self.assertEqual(qa['expected_frames'],72)
        self.assertTrue(qa['audio'])


if __name__=='__main__':
    unittest.main(verbosity=2)
