"""Keyless AI Studio Playground. The agent observes the UI, this module never calls a service."""
from datetime import datetime, timedelta
from pathlib import Path
import html
import os
import re
import secrets
import sys

from plans import check, load
from portable import BROWSER, FLOW_URL, HOST, config_home

MODEL = 'gemini-omni-1.2-flash'
URL = 'https://aistudio.google.com/prompts/new_chat?model=' + MODEL
BROWSERS = ('safari', 'chrome', 'edge', 'iab')
NO_KEY = 'No API key selected'
PENDING = ('reserved', 'submitted', 'generated')
SUCCESS = ('generated', 'collected')
DEFAULT_BROWSER = 'safari' if HOST == 'codex' and sys.platform == 'darwin' else 'chrome'


def clock():
    return datetime.now().astimezone()


def stamp(s):
    t = datetime.fromisoformat(s.replace('Z', '+00:00'))
    check(t.utcoffset() is not None, '시각은 UTC 오프셋을 포함한 ISO 8601 형식으로 입력하세요.')
    return t


def ledger_path():
    directory = Path(os.getenv('GOOGLE_FLOW_DATA_DIR') or config_home(HOST)/'google-flow').expanduser()
    if not directory.is_absolute():
        raise ValueError('GOOGLE_FLOW_DATA_DIR requires an absolute path.')
    return directory.resolve()/'studio-usage.json'


def profile(s):
    check(re.fullmatch(r'[a-z][a-z0-9_-]{0,23}', s), '계정은 이메일 대신 짧은 로컬 별칭을 쓰세요.')
    return s


def read_book(path):
    book = load(path) if path.exists() else {}
    check(isinstance(book, dict) and all(isinstance(r, dict) and r.get('model') == MODEL
          and r.get('profile') and r.get('state') and r.get('at') for r in book.values()),
          'AI Studio 사용 기록을 확인하세요. 기존 파일은 보존했습니다.')
    return book


def merge(book, data):
    # Replay committed queue entries if the process stopped between the two atomic writes.
    for uid, row in data.get('studio_usage', {}).items():
        prev = book.get(uid)
        if prev is None or row['version'] > prev['version']:
            book[uid] = row
        elif row != prev:
            raise ValueError('Studio 기록이 더 최신이거나 충돌합니다. 복제한 큐를 확인하세요.')


def rows_for(book, alias):
    return sorted((r for r in book.values() if r['profile'] == profile(alias)),
                  key=lambda r: stamp(r['at']))


def block(rows, t):
    for row in reversed(rows):
        if row['state'] in ('reserved', 'submitted'):
            return dict(reason='unresolved_studio_request', since=row['at'])
        if row['state'] == 'quota' or row.get('remaining') == 0:
            reset = row.get('reset_at')
            if (stamp(reset) > t if reset else stamp(row['observed_at']).date() >= t.date()):
                return dict(reason='daily_quota', observed_at=row['observed_at'], reset_at=reset)
    return None


def route(data, job, book, available):
    mode = data.get('mode', 'flow')
    flow = dict(provider='flow', browser=dict(id=BROWSER, url=FLOW_URL, project=data.get('project')))
    if mode == 'flow':
        return flow
    cfg = data['studio']
    if job['kind'] == 'image':
        return flow if mode == 'auto' else dict(provider='wait', reason='import_image_required')
    if job.get('model') not in (None, MODEL, 'Gemini Omni 1.2 Flash'):
        return dict(provider='wait', reason='check_requested_model')
    hold = block(rows_for(book, cfg['profile']), clock())
    if hold:
        if hold['reason'] == 'daily_quota' and mode == 'auto' and available > 0:
            return {**flow, 'fallback': hold}
        return dict(provider='wait', **hold)
    return dict(provider='studio', model=MODEL, key_required=False, required_ui=NO_KEY,
                browser=dict(id=cfg['browser'], url=URL), profile=cfg['profile'])


def verify_settings(a):
    check(a.key_state == NO_KEY, 'No API key selected 표시를 확인해야 합니다. 키를 연결하지 마세요.')
    check(1 <= a.seconds <= 15, 'Omni 생성 길이는 1~15초 범위에서 화면 지원값을 확인하세요.')
    check(re.fullmatch(r'[1-9]\d{2,3}p', a.resolution), '해상도는 화면의 360p 같은 값으로 입력하세요.')


def new_row(a, cfg, t):
    verify_settings(a)
    return dict(profile=profile(cfg['profile']), browser=cfg['browser'], model=MODEL,
                at=t.isoformat(), requested_seconds=a.seconds, resolution=a.resolution,
                state='reserved', version=1, keyless=True)


def reserve(data, job, spec, a, ticket):
    row = new_row(a, data['studio'], clock())
    if job.get('generate') is not None:
        check(float(job['generate']) == a.seconds, '계획과 생성 길이가 다릅니다.')
    uid = secrets.token_hex(16)
    data.setdefault('studio_usage', {})[uid] = row
    job.update(provider='studio', usage_id=uid, state='reserved', ticket=ticket)
    spec.update(generate=a.seconds, resolution=a.resolution)
    return dict(ticket=ticket, spec=spec, provider='studio', usage_id=uid)


def observe(row, remaining, reset, t):
    if remaining is not None:
        check(row.get('remaining') != 0 or remaining == 0, '이미 기록한 한도 도달을 변경할 수 없습니다.')
        check(remaining >= 0, '잔여 횟수는 0 이상의 정수입니다.')
        if row.get('remaining') != remaining:
            row.update(remaining=remaining, observed_at=t.isoformat())
    if reset:
        check(row.get('remaining') == 0 or row['state'] == 'quota', '한도 도달 시에만 초기화 시각을 기록하세요.')
        check(stamp(reset) > t, '초기화 시각은 관측 시각보다 늦어야 합니다.')
        row['reset_at'] = stamp(reset).isoformat()


def result(data, job, a, event, receive):
    row = data['studio_usage'][job['usage_id']]
    check(row['state'] == job['state'] and job['state'] in PENDING, '이미 처리한 요청입니다.')
    check(a.op != 'settle' and getattr(a, 'charged', None) is None, 'Studio는 Flow 크레딧 정산 대상이 아닙니다.')
    t = clock()
    if a.op == 'submitted':
        check(job['state'] == 'reserved' and a.receipt.strip(), '새 제출의 확인 근거가 필요합니다.')
        job.update(state='submitted', receipt=a.receipt)
        event.update(receipt=a.receipt)
        row.update(state='submitted', at=t.isoformat())
    else:
        check(a.evidence.strip(), '화면에서 확인한 근거가 필요합니다.')
        event.update(evidence=a.evidence)
        if a.op == 'failed':
            check(job['state'] != 'generated', '생성 완료된 영상은 다시 생성하지 말고 다운로드하세요.')
            check(a.outcome in ('quota','failed','cancelled','key-required'), '실패 사유가 필요합니다.')
            check(a.outcome not in ('cancelled','key-required') or job['state']=='reserved',
                  '제출된 요청은 취소된 것으로 간주할 수 없습니다.')
            row.update(state=a.outcome, observed_at=t.isoformat())
            job['state'] = 'failed'
            if a.outcome == 'quota':
                check(a.remaining in (None, 0), '한도 도달 기록과 잔여 횟수가 모순됩니다.')
                job['state'] = 'ready'
                for field in ('ticket','receipt','provider','usage_id'):
                    job.pop(field, None)
        elif a.op == 'generated':
            check(job['state'] != 'generated', '이미 생성이 기록됐습니다.')
            job['state'] = row['state'] = 'generated'
        elif a.op == 'collect':
            event.update(receive())
            info = event['media']
            row.update(state='collected', seconds=info['seconds'], width=info['width'], height=info['height'],
                       fingerprint=event['sha256'])
        else:
            raise ValueError('지원하지 않는 Studio 작업입니다.')
        observe(row, a.remaining, a.reset_at, t)
    row['version'] += 1
    event.update(provider='studio', outcome=row['state'])
    return event


def historical(book, a, info, digest):
    # A verified, manually downloaded earlier result. No prompt, paths or account identifiers.
    t = stamp(a.at)
    check(t <= clock(), '미래의 요청은 기록할 수 없습니다.')
    row = new_row(a, vars(a), t)
    row.update(state='collected', seconds=info['seconds'], width=info['width'], height=info['height'],
               historical=True, fingerprint=digest)
    uid = secrets.token_hex(16)
    check(uid not in book and not any(r.get('fingerprint') == digest for r in rows_for(book, a.profile)),
          '이미 기록한 과거 영상입니다.')
    book[uid] = row


def stats(rows):
    good = [r for r in rows if r['state'] in SUCCESS]
    return dict(attempts=sum(r['state'] not in ('reserved','cancelled','key-required') for r in rows),
                successes=len(good), collected=sum(r['state']=='collected' for r in rows),
                seconds=round(sum(r.get('seconds', 0) for r in good), 3),
                requested_seconds=sum(r['requested_seconds'] for r in good),
                pending=sum(r['state'] in ('reserved','submitted') for r in rows),
                failures=sum(r['state']=='failed' for r in rows),
                quota_hits=sum(r['state']=='quota' for r in rows))


def usage(book, alias, days):
    check(1 <= days <= 366, '조회 기간은 1~366일입니다.')
    rows = rows_for(book, alias)
    t = clock()
    daily = []
    for i in range(days):
        day = (t.date() - timedelta(days=i)).isoformat()
        group = [r for r in rows if r['at'][:10] == day]
        limits = [r for r in rows if r.get('observed_at','')[:10] == day
                  and (r['state']=='quota' or r.get('remaining')==0)]
        first = min((r['observed_at'] for r in limits), key=stamp, default=None)
        obs = [r for r in rows if 'remaining' in r and r['observed_at'][:10] == day]
        if not group and i and not first and not obs:
            continue
        last = max(obs + limits, key=lambda r: stamp(r['observed_at']), default={})
        daily.append(dict(day=day, **stats(group), first_limit_at=first,
            successes_before_limit=sum(r['state'] in SUCCESS and stamp(r['at'])<=stamp(first)
                                      for r in group) if first else None,
            reported_remaining=last.get('remaining'), observed_at=last.get('observed_at') if 'remaining' in last else None,
            settings=[dict(model=m, resolution=res, seconds_per_request=sec,
                           **stats([r for r in group if (r['model'],r['resolution'],r['requested_seconds'])==(m,res,sec)]))
                      for m,res,sec in sorted({(r['model'],r['resolution'],r['requested_seconds']) for r in group})]))
    return dict(profile=alias, as_of=t.isoformat(), basis='local date at submission', daily=daily,
                blocked=block(rows, t), official_daily_limit=None)


def report(summary):
    def esc(value):
        return html.escape(str(value)) if value is not None else '미확인'

    def time_label(value):
        return stamp(value).strftime('%H:%M:%S') if value else '—'

    today = summary['daily'][0]
    active = summary['blocked'] or {}
    status = {'daily_quota': '일일 한도 도달', 'unresolved_studio_request': '이전 요청 확인 필요'}.get(
        active.get('reason'), '현재 한도 도달 기록 없음')
    reset = active.get('reset_at')
    if reset:
        status += ' · 초기화 ' + stamp(reset).strftime('%m/%d %H:%M %z')
    cards = []
    for label, value, note in [
        ('오늘 생성 성공', str(today['successes'])+'건', f"시도 {today['attempts']}건 · 확인 중 {today['pending']}건"),
        ('저장한 영상', f"{today['seconds']:g}초", f"다운로드 {today['collected']}건"),
        ('관측한 잔여 횟수', esc(today['reported_remaining']),
         time_label(today['observed_at'])+' 화면 기준' if today['observed_at'] else '화면에 표시된 경우만 기록'),
    ]:
        cards.append(f'<article>{label}<strong>{value}</strong><small>{note}</small></article>')
    body = []
    for day in summary['daily']:
        first = day['first_limit_at']
        reached = f"{time_label(first)} · 성공 {day['successes_before_limit']}건" if first else '—'
        cells = [day['day'],day['attempts'],day['successes'],f"{day['seconds']:g}",day['failures'],
                 day['pending'],reached,day['reported_remaining']]
        body.append('<tr>'+''.join(f'<td>{esc(v)}</td>' for v in cells)+'</tr>')
        for r in day['settings']:
            body.append(f"<tr><td colspan='8'><small>{esc(r['model'])} · {esc(r['resolution'])} · "
                        f"{r['seconds_per_request']}초 설정 · {r['successes']}건 성공 · "
                        f"한도 거절 {r['quota_hits']}회</small></td></tr>")
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8"><title>AI Studio 영상 사용량</title>
<meta name="viewport" content="width=device-width"><style>
*{{box-sizing:border-box}}body{{font:16px/1.55 system-ui;color:#173830;background:#f5f8f6;max-width:1140px;margin:5vh auto;padding:0 4vw}}
header,section{{display:flex;align-items:center;gap:16px;justify-content:space-between;flex-wrap:wrap}}
article,div{{background:white;border:1px solid #d9e4df;border-radius:16px}}article{{padding:20px;flex:1;min-width:215px}}
strong{{display:block;font-size:2rem;line-height:1.6}}b{{background:#d6f1e9;padding:7px 13px;border-radius:20px}}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}td,th{{padding:13px;text-align:left;border-bottom:1px solid #d9e4df;white-space:nowrap}}
th{{background:#125848;color:white}}small,p{{color:#45635d}}div{{overflow:auto}}h1{{margin:.3em 0}}h2{{font-size:1.2rem;margin-top:32px}}
</style><header><h1>AI Studio 영상 사용량</h1><b>{esc(status)}</b></header>
<p>{esc(summary['profile'])} · {stamp(summary['as_of']).strftime('%Y-%m-%d %H:%M %z')} 기준</p>
<section>{''.join(cards)}</section><h2>날짜별 기록</h2>
<div><table><thead><tr>{''.join('<th>'+k+'</th>' for k in ['날짜','시도','성공','저장(초)','실패','확인 중','첫 한도 도달 시각과 누적 성공','관측 잔여'])}</tr></thead>
<tbody>{''.join(body)}</tbody></table></div>
<p>이 기기에서 기록한 요청의 현지 날짜 기준입니다. 첫 한도 도달 시점의 성공 건수는 관측값이며 공식 한도는 공개되지 않을 수 있습니다.
다른 기기의 사용량이나 Google의 초기화 시각과 다를 수 있습니다. Flow 크레딧은 별도입니다.</p></html>"""


def cli(sub, init):
    init.add_argument('--mode', choices=('flow','studio','auto'), default='flow')
    init.add_argument('--profile', default='default')
    init.add_argument('--studio-browser', choices=BROWSERS, default=DEFAULT_BROWSER)
    for op in ('usage','usage-import','studio-reserve'):
        p = sub.add_parser(op)
        if op == 'studio-reserve':
            p.add_argument('id')
        else:
            p.add_argument('--profile', default='default')
        if op == 'usage':
            p.add_argument('--days', type=int, default=30)
            p.add_argument('--html', action='store_true')
            continue
        if op == 'usage-import':
            p.add_argument('path', type=Path)
            p.add_argument('--at', required=True)
            p.add_argument('--browser', choices=BROWSERS, required=True)
        p.add_argument('--seconds', type=int, required=True)
        p.add_argument('--resolution', required=True)
        p.add_argument('--key-state', required=True)
