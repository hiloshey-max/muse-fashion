"""Offline FFmpeg inspection of short clips, optionally against a render at equal times."""
import argparse, json, re, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def run(args):
    p=subprocess.run(args, capture_output=True, timeout=210)
    if p.returncode:
        raise ValueError(p.stderr.decode('utf8','replace')[-700:])
    return p

def inspect(path, out, label):
    src=str(path.resolve(strict=True))
    info=json.loads(run(['ffprobe','-v','error','-show_entries',
      'stream=codec_type,codec_name,width,height,avg_frame_rate,duration:format=duration',
      '-of','json',src]).stdout)
    v=next((s for s in info['streams'] if s['codec_type']=='video'),None)
    if v is None: raise ValueError("没有视频流")
    dur=float(v.get('duration') or info['format'].get('duration') or 0)
    if not (0 < dur <= 120): raise ValueError("用于检查 120 秒以内的短素材，请先选取对应片段。")
    folder=out/label
    folder.mkdir()
    base=['ffmpeg','-nostdin','-hide_banner','-i',src,'-map','0:v:0','-an','-sn','-dn']
    logs=run(base+['-vf',r"setpts=PTS-STARTPTS,scale=256:-2,select='gt(scene,0.32)',showinfo",
                   '-f','null','-']).stderr.decode('utf8','replace')
    cuts=[float(x) for x in re.findall(r'pts_time:\s*([0-9.eE+-]+)',logs)]
    # Keep first, regular half-second samples, and the actual last decoded frame.
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        frames=Path(tmp)
        filt=r"setpts=PTS-STARTPTS,scale=432:640:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1"
        graph="[0:v:0]"+filt+",select='isnan(prev_selected_t)+gt(floor(t*2+0.00001),floor(prev_selected_t*2+0.00001))',showinfo[t]"
        cmd=['ffmpeg','-nostdin','-hide_banner','-i',src,'-an','-filter_complex',graph,'-map','[t]','-fps_mode','vfr','-q:v','3',str(frames/'%04d.jpg')]
        txt=run(cmd).stderr.decode('utf8','replace')
        times=[float(x) for x in re.findall(r'pts_time:\s*([0-9.eE+-]+)',txt)]
        jpgs=sorted(frames.glob("*.jpg"))
        if not jpgs or len(jpgs)!=len(times): raise ValueError("时间戳与抽帧数量不一致")
        for p,t in zip(jpgs,times):
            p.replace(folder/f"t_{t:08.3f}.jpg")
    run(base+['-vf',filt+f",trim=start={max(0,dur-1.0)},reverse",'-frames:v','1','-q:v','3',str(folder/'last.jpg')])
    if not (folder/'last.jpg').exists(): raise ValueError("无法提取尾帧")
    return dict(file=path.name,duration_seconds=dur,video=v,audio_streams=[s['codec_name'] for s in info['streams'] if s['codec_type']=='audio'],
                possible_cuts_seconds=cuts,frame_times=times)

def sheets(out, clips):
    font=ImageFont.load_default(size=16)
    columns=4 if len(clips)==1 else 2
    rows=3
    # Preserve half-second bins even when low or variable fps leaves gaps.
    bins = {k: {int(t*2+0.00001): t for t in clip["frame_times"]}
            for k,clip in clips.items()}
    count=max(max(by_time) for by_time in bins.values())+2
    for page,start in enumerate(range(0,count,rows*columns),1):
        canvas=Image.new("RGB",(columns*len(clips)*243,rows*364),(18,24,32))
        draw=ImageDraw.Draw(canvas)
        for i in range(start,min(count,start+columns*rows)):
            for k,(key,clip) in enumerate(clips.items()):
                x=((i-start)%columns*len(clips)+k)*243
                y=(i-start)//columns*364
                if i==count-1:
                    path=out/key/"last.jpg"
                    text=key+" END"
                elif i in bins[key]:
                    t=clip['frame_times'][i]
                    path=out/key/f"t_{t:08.3f}.jpg"
                    text=f"{key} {t:.3f}s"
                else: continue
                with Image.open(path) as pic:
                    pic.thumbnail((235,324))
                    a=x+(243-pic.width)//2
                    b=y+(324-pic.height)//2+3
                    canvas.paste(pic,(a,b))
                    grid=ImageDraw.Draw(canvas,"RGBA")
                    for j in range(1,10):
                        dx=a+round(pic.width*j/10)
                        dy=b+round(pic.height*j/10)
                        style=(225,248,255,95 if j==5 else 45)
                        grid.line((dx,b,dx,b+pic.height),fill=style)
                        grid.line((a,dy,a+pic.width,dy),fill=style)
                draw.text((x+10,y+332),text,font=font,fill="#9fe5d9" if not k else "#ffd7a2")
        canvas.save(out/f"review_{page:02d}.jpg",quality=93)

if __name__=='__main__':
    p=argparse.ArgumentParser(description="本地短视频拆镜与同秒对照，不上传文件或导出音轨")
    p.add_argument("reference",type=Path)
    p.add_argument("folder",type=Path)
    p.add_argument("--result",type=Path)
    a=p.parse_args()
    a.folder.mkdir(parents=True,exist_ok=False)
    clips={'REF':inspect(a.reference,a.folder,'REF')}
    if a.result: clips["MUSE"]=inspect(a.result,a.folder,'MUSE')
    sheets(a.folder,clips)
    (a.folder/'metrics.json').write_text(json.dumps(clips,ensure_ascii=False,indent=2),encoding='utf8')
    for key,c in clips.items():
        print(key,c['duration_seconds'],'s',len(c['frame_times']),'samples, possible cuts',c['possible_cuts_seconds'][:20])
