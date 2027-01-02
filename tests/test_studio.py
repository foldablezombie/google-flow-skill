"""Offline Playground lifecycle. All browser observations are simulated."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'google-flow' / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import media
import studio

KEY = 'No API key selected'


class StudioTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name).resolve()
        self.env = dict(os.environ, CODEX_HOME=str(self.parent/'home'))
        self.env.pop('GOOGLE_FLOW_DATA_DIR',None)
        self.book = self.parent/'home/google-flow/studio-usage.json'
        self.work = self.parent/'new project'
        self.source = self.parent/'draft.json'
        self.source.write_text(json.dumps({'jobs': [
            dict(id='a',kind='video',prompt='private-brief',duration=2),
            dict(id='b',kind='video',prompt='test',duration=1)
        ]}), encoding='utf-8')
        self.clip = self.parent/'clip.mp4'

    def make_clip(self):
        media.run('ffmpeg','-f','lavfi','-i','color=blue:s=640x360:d=3:r=24','-c:v','libx264',self.clip)

    def invoke(self,*args,fail=False):
        result = subprocess.run([sys.executable,'-B',str(SCRIPTS/'flow.py'),'-w',str(self.work),
                                 *map(str,args)],env=self.env,text=True,encoding='utf-8',capture_output=True)
        self.assertEqual(result.returncode,2 if fail else 0,result.stderr or result.stdout)
        if not fail:
            return json.loads(result.stdout)

    def start(self,mode='studio',budget=0,alias='default'):
        self.invoke('draft',self.source)
        return self.invoke('init','--mode',mode,'--studio-browser','safari','--profile',alias,'--limit',budget)

    def reserve(self,job='a',key=KEY,fail=False):
        result=self.invoke('studio-reserve',job,'--seconds',3,'--resolution','360p','--key-state',key,fail=fail)
        if not fail:
            return result['ticket']

    def flow(self,job='a',cost=1,fail=False):
        return self.invoke('reserve',job,'--project','mock','--balance',10,'--quote',cost,fail=fail)

    def test_key_and_route_guards(self):
        self.assertEqual(self.start()['next_route']['provider'],'studio')
        spec=self.invoke('show','a')
        self.assertEqual(spec['browser']['id'],'safari')
        self.assertIn('aistudio.google.com',spec['browser']['url'])
        self.assertEqual(spec['required_ui'],KEY)
        for key in ['Paid','unknown','']:
            self.reserve(key=key,fail=True)
        self.flow(fail=True)
        self.assertFalse(self.book.exists())
        t=self.reserve()
        self.reserve(fail=True)
        self.invoke('failed','a',t,'--outcome','key-required','--evidence','blocked')
        self.assertEqual(self.invoke('usage')['daily'][0]['attempts'],0)

    def test_generated_before_download_and_retry(self):
        self.start()
        self.make_clip()
        t=self.reserve()
        self.invoke('submitted','a',t,'--receipt','private-receipt')
        self.invoke('generated','a',t,'--evidence','playable')
        self.invoke('generated','a',t,'--evidence','duplicate',fail=True)
        self.invoke('failed','a',t,'--outcome','quota','--evidence','late',fail=True)
        self.reserve('b',fail=True)
        self.invoke('collect','a',t,self.source,'--evidence','bad file',fail=True)
        self.invoke('collect','a',t,self.clip,'--charged',0,'--evidence','no',fail=True)
        count=self.invoke('usage')['daily'][0]
        self.assertEqual((count['successes'],count['collected']),(1,0))
        self.assertIsNone(self.invoke('status')['next'])
        result=self.invoke('collect','a',t,self.clip,'--evidence','private-note')
        self.assertEqual(result['credits']['confirmed'],0)
        self.assertEqual(result['today']['seconds'],3)
        self.invoke('collect','a',t,self.clip,'--evidence','duplicate',fail=True)
        self.invoke('accept','a','--note','fixture')
        self.invoke('redo','a','--reason','adjust')
        self.assertTrue((self.book.parent/'usage-default.html').exists())
        self.invoke('usage-import',self.clip,'--at',datetime.now().astimezone().isoformat(),
                    '--key-state',KEY,'--browser','safari','--seconds',3,'--resolution','360p',fail=True)
        report=self.invoke('usage','--html')
        self.assertTrue(Path(report['report']).is_file())
        self.assertEqual(report['daily'][0]['successes'],1)
        self.assertEqual(report['daily'][0]['settings'][0]['resolution'],'360p')
        self.assertIsNone(report['daily'][0]['reported_remaining'])
        for sensitive in ('private-brief','private-receipt','private-note',t,str(self.parent)):
            self.assertNotIn(sensitive,self.book.read_text(encoding='utf-8'))

    def test_auto_quota_fallback_and_budget(self):
        self.start('auto',3)
        self.flow(fail=True)
        t=self.reserve()
        self.invoke('failed','a',t,'--outcome','quota','--evidence','daily limit','--remaining',2,fail=True)
        result=self.invoke('failed','a',t,'--outcome','quota','--evidence','daily limit')
        self.assertEqual(result['next_route']['provider'],'flow')
        self.reserve(fail=True)
        self.flow(cost=4,fail=True)
        ticket=self.flow(cost=3)['ticket']
        self.invoke('failed','a',ticket,'--evidence','fixture',fail=True)
        self.invoke('failed','a',ticket,'--evidence','fixture','--charged',3)
        self.assertEqual(self.invoke('status')['next_route']['provider'],'wait')
        daily=self.invoke('usage')['daily'][0]
        self.assertEqual((daily['successes'],daily['quota_hits']),(0,1))
        self.assertIsNone(self.invoke('usage')['official_daily_limit'])

    def test_failure_is_not_quota(self):
        self.start('auto',10)
        t=self.reserve()
        self.invoke('failed','a',t,'--outcome','failed','--evidence','rejection')
        status=self.invoke('status')
        self.assertEqual(status['project_usage']['failures'],1)
        self.assertEqual(status['next_route']['provider'],'studio')
        self.flow('b',fail=True)

    def test_across_projects_profiles_and_recovery(self):
        self.start()
        t=self.reserve()
        self.book.unlink()
        self.invoke('status')
        home=self.work
        self.work=self.parent/'other'
        self.assertEqual(self.start()['next_route']['reason'],'unresolved_studio_request')
        self.reserve(fail=True)
        self.work=home
        self.invoke('failed','a',t,'--outcome','quota','--evidence','daily limit')
        self.work=self.parent/'other'
        self.assertEqual(self.invoke('show','a')['provider'],'wait')
        self.flow(fail=True)
        self.work=self.parent/'third'
        self.assertEqual(self.start(alias='second')['next_route']['provider'],'studio')
        self.assertEqual(self.invoke('usage','--profile','second')['daily'][0]['quota_hits'],0)
        self.assertEqual(self.invoke('usage')['daily'][0]['quota_hits'],1)

    def test_recorded_zero_and_daily_totals(self):
        self.start('auto',4)
        self.make_clip()
        t=self.reserve()
        res=self.invoke('collect','a',t,self.clip,'--evidence','fixture','--remaining',0)
        self.assertEqual(res['next_route']['provider'],'flow')
        self.assertEqual(res['today']['reported_remaining'],0)
        self.assertEqual(res['today']['successes_before_limit'],1)
        self.assertIsNone(self.invoke('usage')['official_daily_limit'])

    def test_prior_result_deduplication(self):
        self.make_clip()
        past=datetime.now().astimezone()-timedelta(days=1)
        args=['usage-import',self.clip,'--at',past.isoformat(),'--key-state',KEY,
              '--browser','safari','--seconds',3,'--resolution','360p']
        self.invoke(*args)
        self.invoke(*args,fail=True)
        result=self.invoke('usage','--days',2)
        self.assertEqual([d['successes'] for d in result['daily']],[0,1])
        self.assertFalse(self.work.exists())

    def test_shared_lock_between_projects(self):
        paths=[self.work,self.parent/'second']
        for work in paths:
            self.work=work
            self.start()
        commands=[[sys.executable,'-B',str(SCRIPTS/'flow.py'),'-w',str(work),'studio-reserve',
                   'a','--seconds','3','--resolution','360p','--key-state',KEY] for work in paths]
        workers=[subprocess.Popen(cmd,env=self.env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                 for cmd in commands]
        for proc in workers:
            proc.communicate()
        self.assertEqual(sorted(p.returncode for p in workers),[0,2])
        self.assertEqual(self.invoke('usage')['daily'][0]['pending'],1)

    def test_quota_then_next_day(self):
        self.start('auto',0)
        t=self.reserve()
        self.invoke('failed','a',t,'--outcome','quota','--evidence','limit')
        self.assertEqual(self.invoke('status')['next_route']['provider'],'wait')
        data=json.loads((self.work/'queue.json').read_text(encoding='utf-8'))
        book=json.loads(self.book.read_text(encoding='utf-8'))
        with patch.object(studio,'clock',return_value=datetime.now().astimezone()+timedelta(days=1)):
            self.assertEqual(studio.route(data,data['jobs'][0],book,0)['provider'],'studio')

    def test_flow_compatibility_and_import(self):
        self.start('flow',2)
        self.reserve(fail=True)
        self.assertEqual(self.invoke('show','a')['provider'],'flow')
        self.make_clip()
        self.invoke('import','a',self.clip)
        self.assertFalse(self.book.exists())

    def test_reset_boundary(self):
        t=datetime(2027,1,1,23,58,tzinfo=timezone(timedelta(hours=9)))
        r=dict(at=t.isoformat(),observed_at=t.isoformat(),state='quota')
        tomorrow=t+timedelta(minutes=3)
        self.assertIsNotNone(studio.block([r],t))
        self.assertIsNone(studio.block([r],tomorrow))
        reset=t+timedelta(hours=5)
        studio.observe(r,0,reset.isoformat(),t)
        self.assertIsNotNone(studio.block([r],tomorrow))
        self.assertIsNone(studio.block([r],reset))
        with self.assertRaises(ValueError):
            studio.observe(r,0,'2027-01-03T00:00',t)

    def test_cross_midnight_quota(self):
        t=datetime(2027,1,2,0,1,tzinfo=timezone.utc)
        r=dict(at=(t-timedelta(minutes=3)).isoformat(),observed_at=t.isoformat(),state='quota',
               profile='default',model=studio.MODEL,resolution='360p',requested_seconds=3)
        with patch.object(studio,'clock',return_value=t):
            days=studio.usage({'one':r},'default',2)['daily']
        self.assertEqual(days[0]['first_limit_at'],t.isoformat())
        self.assertEqual(days[1]['attempts'],1)


if __name__=='__main__':
    unittest.main()
