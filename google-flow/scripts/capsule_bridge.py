#!/usr/bin/env python3
"""File handoff between Capsule Cinema and the Flow queue. No network or provider calls."""
import sys
sys.dont_write_bytecode=True
import argparse
from fractions import Fraction
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace

from flow import atomic, encode, verify, summary
from plans import check, load, file, draft, validate, number
import media
from portable import file_lock, utf8_cli


def remake(src, data):
    jobs, mapping, groups, warnings = [], {}, {}, []
    for r in data['jobs']:
        if r.get('executor') in ('keep_original','local_ffmpeg'):
            continue
        check(r.get('executor')=='capsule_cinema','알 수 없는 리메이크 작업 유형')
        p=r['params']
        key=str(r['id'] if r.get('unit') else r['shot'])
        row=dict(id=r.get('id',key), trim_to=number(r['trim_to']))
        check(row['trim_to']>0, 'trim_to가 필요합니다.')
        if r.get('unit'):
            row.update({k:r[k] for k in ('unit','part','parts','shots')})
            unit=groups.setdefault(row['unit'],[])
            unit.append(row)
        videos=p.get('video_paths') or []
        check(len(videos)<=1, '영상 참조가 여러 개인 작업은 먼저 개별 검토하세요.')
        jid='r-'+key.lower()
        check(jid not in mapping, '중복 리메이크 번호')
        j=dict(id=jid,kind='edit' if videos else 'video',prompt=p['prompt'],
               refs=[file(src.parent/x) for x in p.get('image_paths',[])])
        if videos:
            j['source']=file(src.parent/videos[0])
        for field,value in [('start_frame',p.get('start_image_path') or p.get('image_path')),
                            ('end_frame',p.get('end_image_path'))]:
            if value:
                j[field]=file(src.parent/value)
        for field,opt in [('generate','duration'),('ratio','aspect_ratio')]:
            if p.get(opt):
                j[field]=p[opt]
        if r.get('warning') or r.get('prompt_source')=='draft':
            warnings.append([jid,r.get('warning') or '프롬프트 초안 확인'])
        mapping[jid]=dict(key=key,metadata=row)
        jobs.append(j)
    for name,parts in groups.items():
        check(all(x['parts']==len(parts) and x['shots']==parts[0]['shots'] for x in parts)
              and sorted(x['part'] for x in parts)==list(range(1,len(parts)+1)),
              '분할 영상 누락 또는 불일치: '+str(name))
    check(jobs,'Flow에 전달할 리메이크 작업이 없습니다.')
    return dict(title=src.parent.parent.name,jobs=jobs,base=None),mapping,warnings


def prepare(w,a):
    src=(a.remake or a.workspace/'storyboard.json').resolve(strict=True)
    binding=w/'capsule.json'
    meta=dict(source=str(src),source_hash=media.digest(src),mode='remake' if a.remake else 'storyboard')
    if binding.exists():
        saved=load(binding)
        check(all(saved.get(k)==v for k,v in meta.items()), '원본 작업이 변경되었습니다. 기존 큐를 확인하세요.')
        check((w/'plan.json').is_file(),'기존 계획 파일이 없습니다.')
        result=dict(reused=True,warnings=saved['warnings'])
        if (w/'queue.json').exists():
            result.update(summary(load(w/'queue.json')))
        return result
    check(not any((w/p).exists() for p in ('queue.json','plan.json')), '다른 작업이 있는 폴더입니다.')
    data=load(src)
    if a.remake:
        plan,mapping,warnings=remake(src,data)
    else:
        check(isinstance(data.get('storyboard'),list) and not data.get('scenes'), 'Capsule storyboard.json 필요')
        plan=draft(SimpleNamespace(input=src,base=None,panels=a.panels))
        numbers=[int(s.get('index',i)) for i,s in enumerate(data['storyboard'],1)]
        check(len(numbers)==len(set(numbers)) and min(numbers)>0,'잘못된 장면 번호')
        mapping={f's{n:02}':n for n in sorted(numbers)}
        warnings=[]
        jobs={j['id'] for j in plan['jobs']}
        check(set(mapping)<=jobs,'영상 프롬프트가 없는 장면이 있습니다. 기존 영상이나 로컬 편집 경로를 확인하세요.')
        plan['jobs'].sort(key=lambda j:(mapping[j['id'].split('-')[0]],j['kind']!='image'))
    validate(plan)
    meta.update(mapping=mapping,warnings=warnings)
    atomic(binding,encode(meta))
    try:
        atomic(w/'plan.json',encode(plan))
    except BaseException:
        binding.unlink()
        raise
    return dict(reused=False,jobs=len(plan['jobs']),plan=str(w/'plan.json'),warnings=warnings)


def conform(path,job,out):
    offset=number(job.get('offset',0))
    if not offset and 'duration' not in job:
        return path
    info=media.inspect(path,decode=False)
    length=number(job.get('duration',info['seconds']-offset))
    check(0<length and offset+length<=info['seconds']+0.04,job['id']+' 길이가 부족합니다.')
    if not offset and abs(length-info['seconds'])<.001:
        return path
    media.segment(path,dict(start=offset,end=min(info['seconds'],offset+length)),out)
    return out


def handoff(w):
    link=load(w/'capsule.json')
    verify(link['source'],link['source_hash'])
    q=load(w/'queue.json')
    verify(w/'plan.json',q['plan_hash'])
    jobs={j['id']:j for j in q['jobs'] if j['kind']!='image'}
    check(set(link['mapping'])==set(jobs), '영상 번호가 계획과 다릅니다.')
    for j in jobs.values():
        check(j['state']=='accepted',j['id']+' 검토 필요')
        clip=(w/j['output']).resolve()
        check(clip.is_relative_to((w/'assets').resolve()),'큐 바깥의 결과 경로')
        verify(clip,j['sha256'])
    out=w/'handoffs'
    out.mkdir(exist_ok=True)
    # A new export keeps earlier cuts and user-provided mine.json intact.
    with tempfile.TemporaryDirectory(dir=out) as temp:
        stage=Path(temp)
        dest=out/('export-'+stage.name)
        if link['mode']=='remake':
            results={}
            for jid,row in link['mapping'].items():
                results[row['key']]={**row['metadata'],'video':str(w/jobs[jid]['output'])}
            name='results.json'
            payload={'results':results}
        else:
            name='video_files.json'
            payload=[]
            for jid in sorted(jobs,key=link['mapping'].get):
                j=jobs[jid]
                p=conform(w/j['output'],j,stage/(jid+'.mp4'))
                payload.append(str(dest/p.name if p.parent==stage else p))
        atomic(stage/name,encode(payload))
        os.rename(stage,dest)
    return dict(mode=link['mode'],path=str(dest/name),clips=len(jobs))


def check_concat(w, video):
    """Compare the actual release with a CFR storyboard without modifying either file."""
    link=load(w/'capsule.json')
    check(link['mode']=='storyboard','리메이크는 기존 참조 영상 비교를 실행하세요.')
    verify(link['source'],link['source_hash'])
    q=load(w/'queue.json')
    verify(w/'plan.json',q['plan_hash'])
    items={j['id']:j for j in q['jobs'] if j['kind']!='image'}
    check(set(link['mapping'])==set(items) and all(j['state']=='accepted' for j in items.values()),
          '검토가 완료된 장면을 확인하세요.')
    rows=[items[k] for k in sorted(items,key=link['mapping'].get)]
    fps=Fraction(rows[0]['media']['fps'])
    target=sum(Fraction(str(j['duration'])) if 'duration' in j else
               Fraction(str(j['media']['seconds']))-Fraction(str(j.get('offset',0))) for j in rows)
    expected=round(target*fps)
    actual=media.inspect(video)
    ok=(Fraction(actual['fps'])==fps and int(actual['frames'] or 0)==expected and
        abs(actual['seconds']-float(expected/fps))<.002 and
        (not actual['audio'] or abs(float(actual['audio_seconds'] or 0)-float(expected/fps))<.12))
    return dict(status='pass' if ok else 'review_required',expected_frames=expected,
                expected_fps=str(fps),file=str(video),actual=actual)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','handoff','check'])
    parser.add_argument('workspace',type=Path,help='Capsule Cinema output/<run>')
    parser.add_argument('--remake',type=Path,help='prepared remake/jobs.json')
    parser.add_argument('--panels',type=Path,help='numbered PNG directory')
    parser.add_argument('--video',type=Path,help='assembled CFR storyboard output')
    a=parser.parse_args()
    os.umask(0o077)
    a.workspace=a.workspace.resolve(strict=True)
    w=a.workspace/'work/google-flow'
    check(w.resolve().is_relative_to(a.workspace),'작업 폴더가 실행 경로를 벗어납니다.')
    if a.action=='prepare':
        w.mkdir(parents=True,exist_ok=True)
    with file_lock(w/'.lock'):
        if a.action=='check':
            result=check_concat(w,a.video or a.workspace/'release/final_video.mp4')
        elif a.action=='prepare':
            result=prepare(w,a)
        else:
            result=handoff(w)
    print(encode(dict(work=str(w),**result)),end='')
    if result.get('status')=='review_required':
        sys.exit(3)


if __name__=='__main__':
    utf8_cli()
    try:
        main()
    except (ValueError,OSError,KeyError,TypeError,AttributeError,ArithmeticError) as e:
        sys.exit('Capsule Flow: '+str(e))
