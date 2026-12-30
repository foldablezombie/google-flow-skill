"""Turn project data into a local review draft. Only explicit media paths are used."""
import json
import math
import re
from pathlib import Path


def check(ok, message):
    if not ok:
        raise ValueError(message)


def number(x):
    check(type(x) in (int, float) and math.isfinite(x) and x >= 0, '시간은 0 이상의 유한한 숫자여야 합니다.')
    return x


def file(path):
    path = Path(path).expanduser().resolve(strict=True)
    check(path.is_file() and path.stat().st_size, f'빈 파일 또는 잘못된 경로: {path}')
    return str(path)


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def draft(a):
    src = a.input.resolve()
    data = load(src)
    check(isinstance(data, dict), 'JSON 객체가 필요합니다.')
    base = file(a.base) if a.base else None
    jobs = []
    title = data.get('title') or src.stem
    if 'jobs' in data:
        jobs = data['jobs']
        if not base and data.get('base'):
            base = file(src.parent / data['base'])
    elif 'scenes' in data or 'storyboard' in data:
        for i, scene in enumerate(data.get('scenes', data.get('storyboard')), 1):
            n = int(scene.get('number', scene.get('index', i)))
            name = f's{n:02}'
            image = scene.get('image') or scene.get('image_prompt')
            video = scene.get('video') or scene.get('video_prompt')
            refs = [file(a.panels / f'{n:02}.png')] if a.panels else []
            if image:
                jobs.append(dict(id=name+'-img', kind='image', prompt=image, refs=refs))
            if video:
                row = dict(id=name, kind='video', prompt=video, duration=scene.get('duration'),
                           generate=scene.get('generate'))
                if image:
                    row['start_frame'] = '@'+name+'-img'
                elif refs:
                    row['refs'] = refs
                jobs.append(row)
            check(image or video, f'{name} 프롬프트 누락')
    elif 'cuts' in data or 'shots' in data:
        check(base, '편집 기준 영상 --base 필요')
        rea = 'cuts' not in data
        check(not rea or a.direction.strip(), 'REA 분석에는 --direction 으로 변경 지시를 지정하세요.')
        refs = load(a.ref_map) if a.ref_map else {}
        for i, c in enumerate(data['shots'] if rea else data['cuts'], 1):
            if not rea and c.get('status') == '제작 완료':
                continue
            lines = [label+' '+c[k].strip() for k, label in
                     [('cast','배역'),('prop','소품'),('action','동작'),('picture','화면'),
                      ('voice','대사'),('sound','소리'),('prompt','연출')] if not rea and c.get(k,'').strip()]
            if not rea and not lines and not (c.get('ref') or c.get('castRef')):
                continue  # local media edits are handled by the editor
            row = dict(id=f'cut{i:03}', kind='edit', start=c['start'], end=c['end'], refs=[])
            for key in ('ref','castRef'):
                if not rea and c.get(key):
                    token = c[key]
                    check(token in refs, f'{token} 참조 자료를 --ref-map JSON에 연결하세요.')
                    row['refs'].append(file(a.ref_map.resolve().parent / refs[token]))
            if not rea and c.get('ref') and not c.get('approved'):
                row['review_reference'] = True
            row['prompt'] = '\n'.join(filter(None, [a.direction, data.get('memo',''), *lines,
                                                    '지정한 변경 외에는 원본의 구도와 장면 전환 시점을 유지하세요.']))
            jobs.append(row)
    else:
        raise ValueError('jobs / scenes / storyboard / shots / cuts 배열이 필요합니다.')
    check(isinstance(jobs, list) and jobs, '생성 대상이 없습니다. 로컬 편집은 기존 편집기를 사용하세요.')
    ratio = data.get('ratio') or data.get('aspect_ratio')
    for j in jobs:
        for k in ('source','start_frame','end_frame'):
            if j.get(k) and not j[k].startswith('@'):
                j[k] = file(src.parent / j[k])
        check(isinstance(j.get('refs',[]), list), 'refs 배열 필요')
        j['refs'] = [p if p.startswith('@') else file(src.parent / p) for p in j.get('refs',[])]
        if ratio:
            j.setdefault('ratio',ratio)
        if j.get('duration') is None:
            j.pop('duration',None)
    return dict(title=title, base=base, jobs=jobs)


def files(j):
    return j.get('refs', []) + [j[k] for k in ('source','start_frame','end_frame') if j.get(k)]


def validate(plan):
    known = {}
    for j in plan['jobs']:
        key = j['id']
        check(re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}',key) and key not in known, f'ID 중복 또는 형식 오류: {key}')
        check(not re.fullmatch(r'con|prn|aux|nul|com[1-9]|lpt[1-9]',key), f'운영체제 예약 파일명: {key}')
        check(j['kind'] in ('image','video','edit') and j['prompt'].strip(), f'{key} 유형 또는 프롬프트 누락')
        check(not j.get('review_reference'), f'{key} 참조 이미지 검토 필요')
        if 'duration' in j:
            check(number(j['duration'])>0, 'duration은 양수여야 합니다.')
        if j['kind']=='edit' and not j.get('source'):
            check(plan.get('base') and number(j['start']) < number(j['end']), '편집 기준 영상과 시작·종료 시각 필요')
        for p in files(j):
            if p.startswith('@'):
                check(known.get(p[1:])=='image', '앞선 이미지 작업만 연결할 수 있습니다: '+p)
            else:
                file(p)
        known[key] = j['kind']
