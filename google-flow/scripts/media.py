"""Local media operations. Keep the source files and reject unplayable downloads."""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path
from plans import check, number
from portable import HOST, config_home


def digest(p):
    h = hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1024*1024), b''):
            h.update(b)
    return h.hexdigest()


def executable(tool):
    home=Path.home()
    env=config_home(HOST)/'skills/capsule-cinema/.venv'
    binary=tool+'.exe' if os.name=='nt' else tool
    paths=[env/'Scripts',env/'bin',home/'.local/share/rea-video/media']
    if os.getenv('GOOGLE_FLOW_FFMPEG_DIR'):
        paths.insert(0,Path(os.environ['GOOGLE_FLOW_FFMPEG_DIR']))
    if os.name!='nt':
        paths.extend([Path('/opt/homebrew/bin'),Path('/usr/local/bin')])
    return next((str(p/binary) for p in paths if (p/binary).is_file() and os.access(p/binary,os.X_OK)),None) or shutil.which(binary)


def suffix_for(info):
    # The in-app browser may give us a download event with a UUID instead of a filename.
    if info['codec'] in ('png','mjpeg','webp','bmp','tiff') and info['format'] in (
            'jpeg_pipe','png_pipe','webp_pipe','image2','bmp_pipe','tiff_pipe'):
        return {'mjpeg':'.jpg'}.get(info['codec'],'.'+info['codec'])
    if 'matroska' in info['format']:
        return '.mkv'
    return '.avi' if info['format']=='avi' else '.mp4'


def run(tool, *args):
    exe=executable(tool)
    check(exe, f'{tool} 실행 파일을 찾지 못했습니다.')
    cmd = [exe,'-v','error']
    if tool=='ffmpeg':
        cmd += ['-nostdin','-n','-xerror']
    proc = subprocess.run(cmd+list(map(str,args)),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    check(not proc.returncode, tool+' '+proc.stderr.decode(errors='replace')[-650:])
    return proc.stdout


def inspect(path, kind='video', decode=True):
    path = Path(path).resolve()
    d = json.loads(run('ffprobe','-protocol_whitelist','file','-show_streams','-show_format','-of','json',path))
    v = next((s for s in d['streams'] if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic')),None)
    check(v and v.get('width') and v.get('height'), '화면이 있는 미디어 파일이 필요합니다.')
    fmt = d['format']['format_name']
    audio = next((s for s in d['streams'] if s['codec_type']=='audio'),None)
    if kind=='image':
        check(fmt in ('jpeg_pipe','png_pipe','webp_pipe','image2','bmp_pipe','tiff_pipe') and
              v['codec_name'] in ('mjpeg','png','webp','bmp','tiff'), '지원 이미지 형식: PNG/JPEG/WebP/BMP/TIFF')
    else:
        check(set(fmt.split(',')) & {'mp4','mov','webm','matroska','avi'}, 'MP4/MOV/WebM/MKV/AVI 영상 필요')
    duration = float(v.get('duration') or d['format'].get('duration') or 0)
    check(kind=='image' or duration>0, '재생 길이가 없는 동영상입니다.')
    if decode:
        run('ffmpeg','-protocol_whitelist','file','-i',path,'-map','0:v:0','-map','0:a:0?','-f','null','-')
    angle=next((item['rotation'] for item in v.get('side_data_list',[]) if 'rotation' in item),
               v.get('tags',{}).get('rotate',0))
    w,h=v['width'],v['height']
    if round(float(angle))%180==90:
        w,h=h,w
    return dict(width=w,height=h,fps=v['avg_frame_rate'],frames=v.get('nb_frames'),
                seconds=duration,audio=bool(audio),audio_seconds=(audio or {}).get('duration'),format=fmt,codec=v['codec_name'])


def segment(base, j, dest):
    v = inspect(base,decode=False)
    check(j['end']<=v['seconds']+.001,'편집 구간이 원본보다 깁니다.')
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp)/'source.mp4'
        run('ffmpeg','-ss',j['start'],'-i',base,'-t',j['end']-j['start'],'-map','0:v:0','-map','0:a:0?',
            '-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-c:a','aac',out)
        inspect(out)
        os.replace(out,dest)


def render(work, data, rows, target):
    """Conform to one CFR. For edits keep original audio and insert only selected picture spans."""
    check(rows, '조립할 영상이 없습니다.')
    edit = rows[0][0]['kind']=='edit'
    check(all((j['kind']=='edit')==edit for j,_ in rows),'신규 영상과 원본 교체는 별도 조립하세요.')
    base = data.get('base') if edit else None
    check(not edit or base, '구간 교체에는 base가 필요합니다.')
    if edit:
        check(all('start' in j and 'end' in j for j,_ in rows),'구간 조립에는 start와 end가 필요합니다.')
        rows.sort(key=lambda r:r[0]['start'])
    sample = inspect(base or rows[0][1],decode=False)
    fps = Fraction(sample['fps'])
    check(0<fps<=240, '프레임 속도를 확인하세요.')
    w,h = (sample[k]//2*2 for k in ('width','height'))
    frames = lambda sec: round(number(sec)*fps)
    goal = frames(sample['seconds'])
    spans,clips,filters,inputs = [],[],[],[]
    cursor = 0
    elapsed = 0.0
    for j,p in rows:
        inf = inspect(p,decode=False)
        if edit:
            a,b = frames(j['start']), frames(j['end'])
            check(cursor<=a<b<=goal, '구간이 겹치거나 원본 범위를 벗어났습니다.')
            if cursor<a:
                spans.append((base,cursor,a-cursor,None))
            cursor=b
            n=b-a
        else:
            elapsed += number(j.get('duration',inf['seconds']-j.get('offset',0)))
            n=frames(elapsed)-cursor
            cursor+=n
        offset = frames(j.get('offset',0))
        check(n>0 and n+offset<=frames(inf['seconds']), j['id']+' 길이가 부족합니다. 명시적으로 편집하세요.')
        spans.append((p,offset,n,j['id']))
    if edit and cursor<goal:
        spans.append((base,cursor,goal-cursor,None))
    total=0
    graph=[]
    for i,(p,off,n,key) in enumerate(spans):
        inputs += ['-i',p]
        clips.append(dict(cut=key or 'base',source=str(p),start=float(total/fps),duration=float(n/fps),
                          offset=float(off/fps),first=total,end_exclusive=total+n))
        total+=n
        filters.append(f'[{i}:v]fps={fps},trim=start_frame={off}:end_frame={off+n},setpts=PTS-STARTPTS,'
                       f'scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,'
                       f'pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p[v{i}]')
        graph.append(f'[v{i}]')
        if not edit:
            sound=(f'[{i}:a]atrim=start={float(off/fps)},asetpts=PTS-STARTPTS,aresample=48000,'
                   'aformat=channel_layouts=stereo,apad' if inspect(p,decode=False)['audio']
                   else 'anullsrc=r=48000:cl=stereo')
            filters.append(f'{sound},atrim=duration={float(n/fps)}[a{i}]')
            graph.append(f'[a{i}]')
    filters.append(''.join(graph)+f'concat=n={len(spans)}:v=1:a={int(not edit)}[v]'+('' if edit else '[a]'))
    audio = ['-map','[a]'] if not edit else []
    if edit and sample['audio']:
        inputs += ['-i',base]
        audio=['-map',f'{len(spans)}:a:0']
    length=float(total/fps)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest=Path(tmp)/'review.mp4'
        run('ffmpeg',*inputs,'-filter_complex',';'.join(filters),'-map','[v]',*audio,
            '-c:v','libx264','-crf','17','-threads','4','-r',fps,'-t',length,'-c:a','aac','-b:a','192k',
            '-movflags','+faststart',dest)
        qa=inspect(dest)
        check(int(qa['frames'])==total and (qa['width'],qa['height'])==(w,h) and
              abs(qa['seconds']-length)<.001+float(1/fps) and Fraction(qa['fps'])==fps and
              qa['audio']==bool(audio), '조립본 프레임·크기·길이·음원 검수 실패')
        if audio:
            check(abs(float(qa['audio_seconds'])-length)<.12,'음성 길이 차이를 확인하세요.')
        qa.update(sha256=digest(dest),expected_frames=total,decoded=True)
        for file,value in [('timeline.json',clips),('qa.json',qa)]:
            (Path(tmp)/file).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
        check(not target.exists(), '출력 폴더가 이미 있습니다.')
        os.rename(tmp,target)
    return qa
