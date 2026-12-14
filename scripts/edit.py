#!/usr/bin/env python3
"""Video editing helper: info | cut | transcribe | captions"""
import argparse, json, re, subprocess, sys

def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        sys.exit(p.stderr[-2000:])
    return p

def probe(path):
    d = json.loads(run(["ffprobe","-v","error","-print_format","json","-show_streams","-show_format",path]).stdout)
    v = next(s for s in d["streams"] if s["codec_type"]=="video")
    w, h = v["width"], v["height"]
    rot = next((abs(int(x["rotation"])) for x in v.get("side_data_list",[]) if "rotation" in x), 0)
    if rot in (90, 270): w, h = h, w
    return dict(width=w, height=h, duration=float(d["format"]["duration"]),
                audio=any(s["codec_type"]=="audio" for s in d["streams"]))

def keep_ranges(path, dur, noise, min_sil, pad):
    log = run(["ffmpeg","-hide_banner","-i",path,"-vn","-af",f"silencedetect=noise={noise}dB:d={min_sil}","-f","null","-"]).stderr
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    ends += [dur] * (len(starts) - len(ends))
    keep, pos = [], 0.0
    for s, e in zip(starts, ends):
        a = s + pad if s > 0.05 else 0.0
        b = e - pad if e < dur - 0.05 else dur
        if b <= a: continue
        if a - pos > 0.1: keep.append((pos, a))
        pos = b
    if dur - pos > 0.1: keep.append((pos, dur))
    return keep

def cut(a):
    i = probe(a.input)
    keep = [(0, i["duration"])]
    if not a.no_silence and i["audio"]:
        keep = keep_ranges(a.input, i["duration"], a.noise, a.min_silence, a.pad)
    if not keep: sys.exit("Everything is below the silence threshold; lower --noise (e.g. -45).")
    f, labels = [], ""
    for n,(s,e) in enumerate(keep):
        f.append(f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS[v{n}]"); labels += f"[v{n}]"
        if i["audio"]:
            f.append(f"[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS[a{n}]"); labels += f"[a{n}]"
    f.append(f"{labels}concat=n={len(keep)}:v=1:a={int(i['audio'])}[vc]" + ("[ac]" if i["audio"] else ""))
    if a.format == "keep":
        f.append("[vc]scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1[v]")
    else:
        W,H = {"9:16":(1080,1920),"1:1":(1080,1080),"16:9":(1920,1080)}[a.format]
        if a.fit == "crop":
            f.append(f"[vc]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}:(iw-{W})*{a.focus}:(ih-{H})/2,setsar=1[v]")
        else:
            f.append(f"[vc]split[b][m];[b]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:3[bg];"
                     f"[m]scale={W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]")
    if i["audio"]: f.append("[ac]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    cmd = ["ffmpeg","-y","-i",a.input,"-filter_complex",";".join(f),"-map","[v]"]
    if i["audio"]: cmd += ["-map","[a]","-c:a","aac","-b:a","192k"]
    run(cmd + ["-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",a.output])
    print(json.dumps(dict(before=round(i["duration"],2), after=round(probe(a.output)["duration"],2), segments=len(keep))))

def stamp(t):
    ms = round(t*1000)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"

def transcribe(a):
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel(a.model, compute_type="int8")
    except Exception as e:
        sys.exit(f"Transcription unavailable: {e}\nAsk the user for the spoken text or an SRT file.")
    segs, _ = model.transcribe(a.input, language=a.language, word_timestamps=True)
    words = [w for s in segs for w in s.words]
    lines, cur = [], []
    for w in words:
        if cur and (len(cur) >= a.words or w.start - cur[-1].end > 0.5):
            lines.append(cur); cur = []
        cur.append(w)
    if cur: lines.append(cur)
    with open(a.output,"w",encoding="utf-8") as out:
        for n,l in enumerate(lines,1):
            out.write(f"{n}\n{stamp(l[0].start)} --> {stamp(l[-1].end)}\n{' '.join(w.word.strip() for w in l)}\n\n")
    print(f"{len(lines)} caption lines -> {a.output}")

def captions(a):
    i = probe(a.input); W,H = i["width"], i["height"]
    size = round(min(W,H)*0.075)
    ts = lambda h,m,s,ms: f"{int(h)}:{m}:{s}.{int(ms)//10:02}"
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: D,{a.font},{size},&H00FFFFFF,&H00000000,&H80000000,-1,1,{max(2,size//12)},1,2,{W//12},{W//12},{H//5 if H>W else H//12},-1

[Events]
Format: Layer, Start, End, Style, Text
"""
    events = []
    for block in re.split(r"\n\s*\n", open(a.srt,encoding="utf-8-sig").read().replace("\r","").strip()):
        m = re.search(r"(\d+):(\d\d):(\d\d)[,.](\d+) --> (\d+):(\d\d):(\d\d)[,.](\d+)[^\n]*\n(.+)", block, re.S)
        if m:
            g = m.groups()
            text = g[8].strip().replace("{","(").replace("}",")").replace("\n","\\N")
            events.append(f"Dialogue: 0,{ts(*g[:4])},{ts(*g[4:8])},D,{text}")
    if not events: sys.exit("No captions found in SRT.")
    ass = a.output + ".ass"
    open(ass,"w",encoding="utf-8").write(head + "\n".join(events) + "\n")
    esc = ass.replace("\\","/").replace(":","\\:").replace("'","\\'")
    run(["ffmpeg","-y","-i",a.input,"-vf",f"ass='{esc}'","-c:v","libx264","-preset","veryfast","-crf","20",
         "-pix_fmt","yuv420p","-c:a","copy","-movflags","+faststart",a.output])
    print(f"{len(events)} captions burned -> {a.output}")

p = argparse.ArgumentParser(); s = p.add_subparsers(dest="cmd", required=True)
x = s.add_parser("info"); x.add_argument("input")
x = s.add_parser("cut"); x.add_argument("input"); x.add_argument("output")
x.add_argument("--format", choices=["keep","9:16","1:1","16:9"], default="keep")
x.add_argument("--fit", choices=["blur","crop"], default="blur")
x.add_argument("--focus", type=float, default=0.5, help="crop position 0=left 1=right")
x.add_argument("--no-silence", action="store_true")
x.add_argument("--noise", type=float, default=-35); x.add_argument("--min-silence", type=float, default=0.6); x.add_argument("--pad", type=float, default=0.12)
x = s.add_parser("transcribe"); x.add_argument("input"); x.add_argument("output")
x.add_argument("--language", default="he"); x.add_argument("--model", default="small"); x.add_argument("--words", type=int, default=4)
x = s.add_parser("captions"); x.add_argument("input"); x.add_argument("srt"); x.add_argument("output"); x.add_argument("--font", default="DejaVu Sans")
a = p.parse_args()
{"info": lambda a: print(json.dumps(probe(a.input))), "cut": cut, "transcribe": transcribe, "captions": captions}[a.cmd](a)
