#!/usr/bin/env python3
"""Google Flow and keyless AI Studio queue. All commands work offline. The host controls the browser."""
import sys
sys.dont_write_bytecode = True
import argparse
import datetime
import html
import json
import os
import secrets
import shutil
import tempfile
from pathlib import Path
import media
import studio
from portable import file_lock, utf8_cli, BROWSER, HOST
from plans import check, draft, files, load, validate, file


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='microseconds')


def encode(x):
    return json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n'


def atomic(p, text):
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=p.parent,delete=False) as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,p)


def jobpaths(plan):
    return {p for j in plan['jobs'] for p in files(j) if not p.startswith('@')} | (
        {plan['base']} if plan.get('base') else set())


def context(data):
    return {j['id']:j for j in data['jobs']}


def deps(j):
    return {p[1:] for p in files(j) if p.startswith('@')}


def ready(j, jobs):
    return j['state']=='ready' and all(jobs[k]['state']=='accepted' for k in deps(j))


def balance(data):
    spent = sum(e['charged'] for e in data['history'] if 'charged' in e)
    held = sum(j.get('hold',0) for j in data['jobs'])
    return dict(limit=data['limit'],confirmed=spent,reserved=held,available=data['limit']-spent-held)


def summary(data, book=None):
    jobs=context(data)
    latest=next((str(Path(e['folder'])/'review.mp4') for e in reversed(data['history']) if e['op']=='render'),None)
    result = dict(title=data['title'],project=data.get('project'),credits=balance(data),last_render=latest,
                next=None if any(j['state'] in studio.PENDING for j in jobs.values()) else next(
                    (k for k,j in jobs.items() if ready(j,jobs)),None),
                jobs={k:{'state':('blocked' if j['state']=='ready' and not ready(j,jobs) else j['state']),
                         **{f:j[f] for f in ('ticket','receipt','output','hold','provider') if f in j}}
                      for k,j in jobs.items()})


    if 'studio' in data:
        if book is None:
            book = studio.read_book(studio.ledger_path())
        result.update(mode=data['mode'], studio=data['studio'],
                      project_usage=studio.stats(data.get('studio_usage',{}).values()))
        if result['next']:
            result['next_route'] = studio.route(data, jobs[result['next']], book, result['credits']['available'])
    return result


def estimate(data, prices):
    """Count only outstanding jobs, including dependencies that have not run."""
    check(isinstance(prices,dict),'작업별 견적 JSON 객체가 필요합니다.')
    check(not set(prices)-set(context(data)), '견적에 알 수 없는 작업이 있습니다.')
    check(all(type(x)==int and x>=0 for x in prices.values()),'견적은 0 이상의 정수 크레딧으로 입력하세요.')
    todo=[j['id'] for j in data['jobs'] if j['state']=='ready']
    missing=[k for k in todo if k not in prices]
    known=sum(prices[k] for k in todo if k in prices)
    remaining=balance(data)['available']
    return dict(pending=len(todo),quoted_subtotal=known,unknown=missing,available=remaining,
                projected_remaining=None if missing else remaining-known,
                over_limit=True if known>remaining else (None if missing else False))


def dashboard(work,data,book=None):
    esc=lambda s:html.escape(str(s),quote=True)
    s=summary(data,book)
    b=s['credits']
    cards=[]
    if 'studio' in data:
        counts=s['project_usage']
        cards.append(f"<p>AI Studio · 프로젝트 누적 {counts['successes']}건 성공 · {counts['seconds']}초 저장 · 한도 도달 {counts['quota_hits']}회</p>")
    if s['last_render']:
        last=Path(s['last_render'])
        cards.append('<p>최근 조립본　'+'　'.join(
            f'<a href="{esc((last.parent/name).as_uri())}">{label}</a>'
            for name,label in [('review.mp4','영상 보기'),('timeline.json','구간표'),('qa.json','검수 결과')])+'</p>')
    for j in data['jobs']:
        k=j['id']
        links=[]
        for p in files(j)+[j[f] for f in ('segment','output') if f in j]:
            if p.startswith('@'):
                links.append('<a href="#'+p[1:]+'">'+esc(p)+'</a>')
            else:
                path=(work/p).resolve()
                links.append(f'<a href="{esc(path.as_uri())}">{esc(path.name)}</a>')
        spec=' · '.join(f'{f} {j[f]}' for f in ('model','ratio','generate','duration','start','end') if j.get(f)!=None)
        cards.append(f"""<article id="{k}"><span>{esc(s['jobs'][k]['state'])}</span>
<h2>{k} · {esc(j['kind'])}</h2><small>{esc(spec)}</small>
<p>{'　'.join(links)}</p><pre>{esc(j['prompt'])}</pre>
<button onclick="copyText(this)">프롬프트 복사</button></article>""")
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{esc(data['title'])} · Flow</title><style>
body{{max-width:870px;padding:22px;margin:auto;background:#f3f5f3;color:#193931;font:16px/1.55 system-ui}}
article{{background:white;border:1px solid #d9e2dd;border-radius:16px;padding:22px;margin:16px 0}}
h2{{font-size:18px;margin:0}}pre{{font:inherit;white-space:pre-wrap;overflow-wrap:anywhere}}
small,a{{color:#236962}}button,span{{border:none;border-radius:9px;background:#d6f1e9;padding:8px 12px}}
span{{float:right}}button{{cursor:pointer;background:#185647;color:white}}</style>
<h1>{esc(s['title'])}</h1><b>Flow 크레딧 한도 {b['limit']}　확인된 사용량 {b['confirmed']}　보류 {b['reserved']}　남은 예산 {b['available']}</b>
<p>로컬 검토용 · 복사만으로 생성되지 않습니다. 변경 후 새로고침하세요.</p>
{''.join(cards)}<script>async function copyText(btn){{
const p=btn.previousElementSibling;try{{await navigator.clipboard.writeText(p.textContent);btn.textContent='복사 완료'}}
catch{{window.getSelection().selectAllChildren(p);btn.textContent='선택됨 · Ctrl+C / ⌘C로 복사'}}}}</script></html>"""


def verify(path, sha):
    check(media.digest(path)==sha, '파일이 변경됐습니다. 원본을 확인하세요: '+str(path))


def prepare(work,data,j,route):
    jobs=context(data)
    def resolve(p):
        if p.startswith('@'):
            parent=jobs[p[1:]]
            check(parent['state']=='accepted',p+' 결과를 먼저 검토하세요.')
            path=work/parent['output']
            verify(path,parent['sha256'])
            return str(path)
        verify(p,data['inputs'][p])
        return p
    spec={k:j[k] for k in ('id','kind','prompt','ratio','duration','generate','model','start','end') if k in j}
    spec.update(route)
    spec['refs']=[resolve(p) for p in j['refs']]
    for k in ('start_frame','end_frame','source'):
        if j.get(k):
            spec[k]=resolve(j[k])
    if j['kind']=='edit' and not j.get('source'):
        base=resolve(data['base'])
        name='segments/'+j['id']+'.mp4'
        path=work/name
        if not j.get('segment'):
            path.parent.mkdir(exist_ok=True)
            media.segment(base,j,path)
            j.update(segment=name,segment_hash=media.digest(path))
        verify(path,j['segment_hash'])
        spec['source']=str(path)
    return spec


def receive(work,data,j,a):
    src=Path(file(a.path))
    check(src.suffix.lower() in ('', '.bin') or src.suffix.lower() in (('.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff')
          if j['kind']=='image' else ('.mp4','.mov','.webm','.mkv','.avi')), '미디어 종류/확장자 확인 필요')
    target=work/'assets'/j['id']
    target.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=target) as temp:
        tmp=Path(temp)/('download'+src.suffix.lower())
        shutil.copyfile(src,tmp)
        info=media.inspect(tmp,j['kind'])
        sha=media.digest(tmp)
        check(sha==media.digest(src),'다운로드가 완료되지 않았습니다.')
        suffix=tmp.suffix
        if suffix in ('','.bin'):
            suffix=media.suffix_for(info)
        dst=target/(sha+suffix)
        if dst.exists():
            verify(dst,sha)
        else:
            os.replace(tmp,dst)
    j.update(state='review',output=dst.relative_to(work).as_posix(),sha256=sha,media=info)
    return dict(output=j['output'],sha256=sha,media=info)


def command(a,work,book):
    state=work/'queue.json'
    plan=work/'plan.json'
    op=a.op
    if op=='draft':
        check(not plan.exists() and not state.exists(), '기존 계획이 있습니다. status로 재개하세요.')
        d=draft(a)
        atomic(plan,encode(d))
        return dict(plan=str(plan),jobs=len(d['jobs']))
    if op=='init':
        check(not state.exists(), '기존 큐는 status로 재개하세요.')
        check(plan.is_file(), 'draft에서 계획을 먼저 작성하세요.')
        check(a.limit>=0,'음수 예산 불가')
        raw=load(plan)
        d=dict(title=raw['title'],base=raw.get('base'),jobs=[],limit=a.limit,history=[])
        if a.mode != 'flow':
            d.update(mode=a.mode,studio=dict(profile=studio.profile(a.profile),browser=a.studio_browser))
        for job in raw['jobs']:
            allowed={'id','kind','prompt','model','generate','ratio','duration','refs','source','start_frame',
                     'end_frame','start','end','offset','review_reference'}
            check(not set(job)-allowed, '알 수 없는 작업 필드: '+str(set(job)-allowed))
            j={'refs':[],**job,'state':'ready'}
            check(isinstance(j['refs'],list),'refs는 배열이어야 합니다.')
            d['jobs'].append(j)
        check(d['jobs'],'작업이 없습니다.')
        validate(d)
        check(all(Path(p).is_absolute() for p in jobpaths(d)), 'plan.json에는 절대 경로를 사용하세요.')
        d['inputs']={p:media.digest(p) for p in jobpaths(d)}
        d['plan_hash']=media.digest(plan)
        d['history'].append(dict(op=op,at=now(),limit=a.limit))
        atomic(state,encode(d))
        atomic(work/'index.html',dashboard(work,d,book))
        return summary(d,book)
    check(state.is_file(), '먼저 draft, init으로 계획을 등록하세요.')
    d=load(state)
    jobs=context(d)
    if 'studio' in d:
        check(book is not None, 'Studio 기록 잠금이 필요합니다.')
        studio.merge(book,d)
    if op=='estimate':
        return estimate(d,load(a.prices))
    if op=='status':
        return {**summary(d,book),'plan_changed':not plan.exists() or media.digest(plan)!=d['plan_hash']}
    if op=='report':
        atomic(work/'index.html',dashboard(work,d,book))
        return str(work/'index.html')
    event=dict(op=op,at=now())
    response=None
    if op=='budget':
        check(a.limit>=0 and a.limit>=d['limit']-balance(d)['available'],'기존 사용·보류액보다 작습니다.')
        d['limit']=a.limit
        event.update(limit=a.limit,reason=a.reason)
    elif op=='render':
        rows=[]
        for j in d['jobs']:
            if j['kind']=='image':
                continue
            check(j['state']=='accepted',j['id']+' 검토 필요')
            path=work/j['output']
            verify(path,j['sha256'])
            rows.append((j,path))
        if d.get('base'):
            verify(d['base'],d['inputs'][d['base']])
        target=work/'renders'/now().replace(':','-')
        target.parent.mkdir(exist_ok=True)
        qa=media.render(work,d,rows,target)
        event.update(folder=str(target),qa=qa)
        response=event
    else:
        check(a.id in jobs,'작업 ID를 확인하세요.')
        j=jobs[a.id]
        event.update(id=a.id)
        if op in ('show','reserve','studio-reserve'):
            check(ready(j,jobs),'이미 처리했거나 선행 작업 대기 중입니다.')
            route=studio.route(d,j,book,balance(d)['available'])
            if route['provider']=='wait':
                check(op=='show', '진행 보류: '+route['reason'])
                return route
            spec=prepare(work,d,j,route)
            response=spec
            if op!='show':
                provider='studio' if op=='studio-reserve' else 'flow'
                check(route['provider']==provider,'허용된 생성 경로: '+route['provider'])
                check(media.digest(plan)==d['plan_hash'],'init 후 계획이 바뀌었습니다. 큐를 확인하세요.')
                check(not any(r['state'] in studio.PENDING for r in jobs.values()),'미확인 요청을 먼저 복구하세요.')
                ticket=secrets.token_hex(10)
                event.update(provider=provider)
            if op=='studio-reserve':
                response=studio.reserve(d,j,spec,a,ticket)
                event.update(response)
            elif op=='reserve':
                check(a.project.strip() and a.project==d.get('project',a.project),'Flow 프로젝트 불일치')
                check(a.quote>=0 and a.quote<=min(a.balance,balance(d)['available']), '표시 잔액 또는 예산 초과')
                d['project']=a.project
                spec['browser']['project']=a.project
                j.update(ticket=ticket,hold=a.quote,state='reserved',provider='flow')
                event.update(ticket=ticket,quote=a.quote,balance=a.balance,project=a.project,spec=spec)
                response=dict(ticket=ticket,spec=spec)
        elif op in ('submitted','generated','collect','failed','settle'):
            check(a.ticket and a.ticket==j.get('ticket'),'요청 번호 불일치')
            event.update(ticket=a.ticket)
            if j.get('provider')=='studio':
                response=studio.result(d,j,a,event,lambda:receive(work,d,j,a))
            else:
                check(op!='generated' and not getattr(a,'outcome',None) and getattr(a,'remaining',None) is None
                      and not getattr(a,'reset_at',None),'Studio 전용 옵션입니다.')
                if op=='failed':
                    check(a.charged is not None,'Flow 실패 시 확인된 --charged가 필요합니다.')
                if op=='settle':
                    check(j['state'] in ('review','accepted') and 'hold' in j, '정산할 보류액이 없습니다.')
                else:
                    check(j['state'] in studio.PENDING,'이미 처리한 요청입니다.')
                if op=='submitted':
                    check(j['state']=='reserved' and a.receipt.strip(),'제출 확인 정보가 필요합니다.')
                    j.update(state='submitted',receipt=a.receipt)
                    event.update(receipt=a.receipt)
                else:
                    check(a.evidence.strip(),'확인 근거가 필요합니다.')
                    event.update(evidence=a.evidence)
                    if op=='collect':
                        event.update(receive(work,d,j,a))
                    if op=='failed':
                        j['state']='failed'
                    if a.charged is not None:
                        check(a.charged>=0,'차감량 오류')
                        event.update(charged=a.charged,quoted=j.pop('hold'))
                    response=event
        elif op=='import':
            check(j['state']=='ready','기존 결과 또는 제출 이력이 있습니다.')
            event.update(receive(work,d,j,a))
            response=event
        elif op=='accept':
            check(j['state']=='review' and a.note.strip(),'검토할 결과와 검토 내용이 필요합니다.')
            verify(work/j['output'],j['sha256'])
            j['state']='accepted'
            event.update(note=a.note)
        elif op=='redo':
            check(j['state'] in ('failed','review','accepted'), '불명확한 제출은 재시도할 수 없습니다.')
            affected={a.id}
            for k,r in jobs.items():
                if deps(r)&affected and r['state']!='ready':
                    affected.add(k)
            check(not any(jobs[k]['state'] in studio.PENDING for k in affected),'연결된 요청을 먼저 복구하세요.')
            check(not any('hold' in jobs[k] for k in affected),'차감 여부를 먼저 확인하세요.')
            check(len(affected)==1 or a.cascade,'연결 작업도 다시 검토해야 합니다: '+','.join(sorted(affected)))
            event.update(reason=a.reason,previous=[jobs[k].copy() for k in sorted(affected)])
            for k in affected:
                for field in ('ticket','receipt','output','sha256','media','provider','usage_id'):
                    jobs[k].pop(field,None)
                jobs[k]['state']='ready'
            if a.prompt is not None:
                check(a.prompt.strip(),'프롬프트가 비어 있습니다.')
                j['prompt']=a.prompt
    if op!='show':
        d['history'].append(event)
    if 'studio' in d:
        studio.merge(book,d)
    if op in ('collect','generated','failed','settle'):
        response={**event,'credits':balance(d)}
        if event.get('provider')=='studio':
            response['today']=studio.usage(book,d['studio']['profile'],1)['daily'][0]
            response['next_route']=summary(d,book).get('next_route')
    atomic(state,encode(d))
    atomic(work/'index.html',dashboard(work,d,book))
    return response or summary(d,book)


def parse():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('-w','--work',type=Path,default=Path('Flow'),help='프로젝트별 작업 폴더')
    sub=p.add_subparsers(dest='op',required=True)
    sub.add_parser('runtime',help='Show the skill host, browser preferences and local ledger location')
    a=sub.add_parser('draft',help='프로젝트 JSON → 검토용 plan.json')
    a.add_argument('input',type=Path)
    a.add_argument('--panels',type=Path)
    a.add_argument('--direction',default='')
    a.add_argument('--base',type=Path)
    a.add_argument('--ref-map',type=Path)
    init=sub.add_parser('init',help='검토한 계획 등록')
    init.add_argument('--limit',type=int,default=0)
    studio.cli(sub,init)
    for op in ('status','report','render'):
        sub.add_parser(op)
    sub.add_parser('estimate',help='작업별 견적 합산').add_argument('prices',type=Path)
    a=sub.add_parser('budget')
    a.add_argument('--limit',type=int,required=True)
    a.add_argument('--reason',required=True)
    for op in ('show','reserve','submitted','generated','collect','failed','settle','import','accept','redo'):
        a=sub.add_parser(op)
        a.add_argument('id')
        if op=='reserve':
            for k in ('quote','balance'):
                a.add_argument('--'+k,type=int,required=True)
            a.add_argument('--project',required=True)
        if op in ('submitted','generated','collect','failed','settle'):
            a.add_argument('ticket')
        if op=='submitted':
            a.add_argument('--receipt',required=True)
        if op in ('collect','settle','failed'):
            a.add_argument('--charged',type=int,required=op=='settle')
        if op in ('collect','settle','failed','generated'):
            a.add_argument('--evidence',required=True)
        if op in ('generated','collect','failed'):
            a.add_argument('--remaining',type=int)
            a.add_argument('--reset-at')
        if op=='failed':
            a.add_argument('--outcome',choices=['failed','quota','cancelled','key-required'])
        if op in ('import','collect'):
            a.add_argument('path',type=Path)
        if op=='accept':
            a.add_argument('--note',required=True)
        if op=='redo':
            a.add_argument('--reason',required=True)
            a.add_argument('--prompt')
            a.add_argument('--cascade',action='store_true')
    return p.parse_args()


def main():
    a=parse()
    os.umask(0o077)
    work=a.work.expanduser().resolve()
    path=studio.ledger_path()
    if a.op=='runtime':
        print(encode(dict(host=HOST,flow_browser=BROWSER,studio_browser=studio.DEFAULT_BROWSER,
                          studio_ledger=str(path),browser_verified=False)),end='')
        return
    if a.op in ('usage','usage-import'):
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with file_lock(path.with_suffix('.lock')):
            book=studio.read_book(path)
            if a.op=='usage-import':
                studio.verify_settings(a)
                studio.historical(book,a,media.inspect(a.path),media.digest(a.path))
                atomic(path,encode(book))
            result=studio.usage(book,a.profile,getattr(a,'days',30))
            if a.op=='usage-import' or getattr(a,'html',False):
                target=path.parent/('usage-'+a.profile+'.html')
                atomic(target,studio.report(result))
                result['report']=str(target)
        print(encode(result),end='')
        return
    if a.op=='draft':
        work.mkdir(parents=True,exist_ok=True)
    check(work.is_dir(),'작업 폴더가 없습니다.')
    with file_lock(work/'.lock'):
        state=work/'queue.json'
        use_book=(a.op=='init' and a.mode!='flow') or (
            state.is_file() and 'studio' in load(state))
        if use_book:
            path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            with file_lock(path.with_suffix('.lock')):
                book=studio.read_book(path)
                before=encode(book)
                result=command(a,work,book)
                after=encode(book)
                if before!=after:
                    atomic(path,after)
                    alias=load(state)['studio']['profile']
                    target=path.parent/('usage-'+studio.profile(alias)+'.html')
                    atomic(target,studio.report(studio.usage(book,alias,30)))
        else:
            result=command(a,work,None)
        print(encode(result),end='')


if __name__=='__main__':
    utf8_cli()
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, AttributeError, ArithmeticError) as e:
        print('Flow:',e,file=sys.stderr)
        sys.exit(2)
