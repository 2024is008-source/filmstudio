#!/usr/bin/env python3
"""Render an archive-led documentary from timeline.json and assets.json, without a voice track."""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from render import encoder_args

FPS = 24
IMAGE_SIZE = (3840, 2160)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def run(*args, cwd=None):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"{args[0]} returned {result.returncode}")
    return result.stdout


def local_file(project, relative):
    path = (project / relative).resolve()
    if not path.is_relative_to(project):
        raise ValueError(f"file must be inside the project: {relative}")
    if not path.is_file():
        raise ValueError(f"missing project file: {relative}")
    return path


def load_project(project, preview=None):
    plan = read_json(project / "timeline.json")
    assets = read_json(project / "assets.json")
    seconds = 0
    for index, shot in enumerate(plan["shots"], 1):
        duration = shot["seconds"]
        if type(duration) is not int or duration < 1:
            raise ValueError(f"shot {index} must have a positive whole-second duration")
        asset = assets[shot["asset"]]
        if preview is None or index <= preview:
            if asset["kind"] not in ("image", "video") or not all(asset.get(key, "").strip() for key in ("title", "source", "credit")):
                raise ValueError(f"shot {index} needs a supported asset with a title, source and credit")
            local_file(project, asset["file"])
        if asset["kind"] == "video" and (shot.get("in", 0) < 0 or not 0 < shot.get("speed", 1) <= 4):
            raise ValueError(f"shot {index} has an invalid clip in-point or speed")
        end_before = 0
        for start, end, caption in shot.get("captions", []):
            if not 0 <= end_before <= start < end <= duration or not caption.strip():
                raise ValueError(f"shot {index} contains an overlapping, empty, or out-of-range subtitle")
            if len(caption.split()) / (end - start) > 4:
                raise ValueError(f"shot {index} has a subtitle above 240 words per minute")
            end_before = end
        for key in ("from", "to"):
            if key in shot:
                zoom, x, y = shot[key]
                if not 1 <= zoom <= 4 or not 0 <= x <= 1 or not 0 <= y <= 1:
                    raise ValueError(f"shot {index} has an invalid camera position")
        seconds += duration
    if not seconds or seconds != plan["seconds"]:
        raise ValueError(f"shot durations total {seconds}s but the plan specifies {plan['seconds']}s")
    return plan, assets


def timecode(seconds):
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_deliverables(out, plan, assets):
    script = [f"# {plan['title']}", "", "The text is timed for on-screen reading.", ""]
    subtitles = []
    credits = ["# Image and footage credits", ""]
    cuts = []
    offset = 0
    for shot in plan["shots"]:
        asset = assets[shot["asset"]]
        end = offset + shot["seconds"]
        in_point, speed = shot.get("in", 0), shot.get("speed", 1)
        cut = {"id": f"shot-{len(cuts)+1:03d}", "source": asset["file"], "in_seconds": in_point,
               "out_seconds": in_point + shot["seconds"] * speed, "speed": speed, "layer": "primary"}
        if asset["kind"] == "image":
            cut["transform"] = {"animation": "ken-burns-slow-zoom"}
        if shot.get("fade_out"):
            cut.update(transition_out="fade", transition_duration=1.5)
        cuts.append(cut)
        script += [f"## {timecode(offset)[:8]}–{timecode(end)[:8]} · {shot.get('headline', asset['title'])}",
                   "", f"**Visual** · {asset['title']}", ""]
        for start, stop, caption in shot.get("captions", []):
            first, last = timecode(offset + start), timecode(offset + stop)
            script += [f"**{first[:8]}–{last[:8]}**  {caption}", ""]
            text = textwrap.fill(caption, width=46, break_long_words=False, break_on_hyphens=False)
            subtitles.append(f"{len(subtitles)+1}\n{first} --> {last}\n{text}")
        offset = end
    for key in dict.fromkeys(shot["asset"] for shot in plan["shots"]):
        asset = assets[key]
        licence = asset.get("license")
        if licence and asset.get("license_url"):
            licence = f"[{licence}]({asset['license_url']})"
        rights = f" · {licence}" if licence else ""
        source = " · AI-generated illustration" if asset.get("provenance") == "ai" else f". [Source]({asset['source']})"
        credits.append(f"- {asset['title']} · {asset['credit']}{rights}{source}")
    if plan.get("music_credit"):
        credits += ["", f"**Music** · {plan['music_credit']}"]
    for filename, body in (("script.md", "\n".join(script)), ("captions.srt", "\n\n".join(subtitles)),
                           ("credits.md", "\n".join(credits))):
        (out / filename).write_text(body.rstrip() + "\n", encoding="utf-8")
    decisions = {"version": "1.0", "renderer_family": "documentary-montage", "render_runtime": "ffmpeg",
                 "cuts": cuts, "subtitles": {"enabled": bool(subtitles), "source": "captions.srt"}}
    if plan.get("music"):
        decisions["audio"] = {"music": {"asset_id": plan["music"]}}
    (out / "edit_decisions.json").write_text(json.dumps(decisions, indent=2) + "\n", encoding="utf-8")


ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Caption,Arial,50,&H00FFFFFF,&H00FFFFFF,&H1A0E0907,&H00000000,0,0,0,0,100,100,0,0,3,13,0,2,155,155,92,1
Style: Label,Arial,27,&H00FFE1AE,&H00FFE1AE,&H000B1018,&H66000000,-1,0,0,0,100,100,4,0,1,2,1,7,90,90,65,1
Style: Headline,Georgia,99,&H00FFFFFF,&H00FFFFFF,&H00090E18,&H29000000,-1,0,0,0,100,100,0,0,1,1.4,1,4,90,120,0,1
Style: Credit,Arial,23,&H00E7E6E4,&H00E7E6E4,&H000A1018,&H00000000,0,0,0,0,100,100,0,0,1,2,0,9,90,90,68,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ass_seconds(seconds):
    return timecode(seconds)[1:-1].replace(",", ".")


def write_overlay(path, shot, captions):
    lines = [ASS_HEADER]

    def add(style, start, end, text, effects=""):
        text = text.replace("\\", "＼").replace("{", "｛").replace("}", "｝").replace("\n", r"\N")
        lines.append(f"Dialogue: 0,{ass_seconds(start)},{ass_seconds(end)},{style},,0,0,0,,{effects}{text}\n")

    duration = shot["seconds"]
    if label := shot.get("label"):
        add("Label", 0, duration, label, r"{\fad(250,180)}")
    if credit := shot.get("credit"):
        add("Credit", 0, duration, credit, r"{\fad(250,180)}")
    if headline := shot.get("headline"):
        add("Headline", 0.12, duration - 0.12, headline, r"{\pos(90,468)\fad(400,250)}")
    if captions:
        for start, end, caption in shot.get("captions", []):
            add("Caption", start, end, textwrap.fill(caption, 60, break_long_words=False, break_on_hyphens=False))
    path.write_text("".join(lines), encoding="utf-8")


def image_filter(shot, frames, size):
    w, h = IMAGE_SIZE
    a = shot.get("from", (1.04, 0.48, 0.47))
    b = shot.get("to", (1.16, 0.55, 0.50))
    progress = f"(on/{max(1, frames - 1)})"
    ease = f"({progress}*{progress}*(3-2*{progress}))"
    z, x, y = [f"({start:.5f}+({end-start:.5f})*{ease})" for start, end in zip(a, b)]
    return (f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,"
            f"zoompan=z='{z}':x='(iw-iw/zoom)*{x}':y='(ih-ih/zoom)*{y}':"
            f"d={frames}:s={size}:fps={FPS}")


def render_shot(project, cache, job, width, height, captions):
    index, shot, asset = job
    source = local_file(project, asset["file"])
    stamp = source.stat()
    key = json.dumps([shot, asset, stamp.st_size, stamp.st_mtime_ns, width, height, captions], sort_keys=True)
    signature = hashlib.sha256(Path(__file__).read_bytes() + key.encode()).hexdigest()[:20]
    output = cache / f"{index:03d}-{signature}.mp4"
    if output.is_file():
        return output
    frames = shot["seconds"] * FPS
    with tempfile.TemporaryDirectory(prefix=f"{index:03d}-", dir=cache) as folder:
        work = Path(folder)
        visible = dict(shot)
        if asset.get("provenance") == "ai":
            visible["credit"] = "AI-GENERATED ILLUSTRATION"
        elif asset.get("provenance") == "archive":
            visible.setdefault("credit", textwrap.shorten(asset["credit"], width=58, placeholder="…"))
        write_overlay(work / "overlay.ass", visible, captions)
        size = f"{width}x{height}"
        if asset["kind"] == "video":
            options = ["-ss", str(shot.get("in", 0))]
            speed = shot.get("speed", 1)
            chain = (f"setpts=(PTS-STARTPTS)/{speed},fps={FPS},scale={width}:{height}:force_original_aspect_ratio=decrease,"
                     f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=0x090d16,setsar=1,"
                     f"tpad=stop_mode=clone:stop_duration={shot['seconds']}")
        else:
            options = []
            chain = image_filter(shot, frames, size)
        if "headline" in shot:
            chain += ",eq=brightness=-0.14:saturation=0.86"
        if shot.get("fade_out"):
            chain += f",fade=t=out:st={shot['seconds']-1.5}:d=1.5"
        chain += ",ass=overlay.ass,format=yuv420p"
        encoding = encoder_args(width, 20)
        encoding[encoding.index("-preset") + 1] = "veryfast"
        run("ffmpeg", "-v", "error", "-nostdin", "-filter_threads", "2", *options, "-i", str(source),
            "-an", "-vf", chain, "-frames:v", str(frames), *encoding, "-threads", "2",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "shot.mp4", cwd=work)
        (work / "shot.mp4").replace(output)
    print(f"Shot {index:02d} rendered", flush=True)
    return output


def assemble(out, clips, music, frames):
    target = out / "documentary.mp4"
    with tempfile.TemporaryDirectory(prefix=".assembly-", dir=out) as folder:
        work = Path(folder)
        listing = work / "clips.txt"
        listing.write_text("".join(f"file '../{clip.relative_to(out).as_posix()}'\n" for clip in clips),
                           encoding="utf-8")
        audio = []
        if music is not None:
            audio = ["-i", str(music), "-map", "0:v:0", "-map", "1:a:0", "-af", "apad",
                     "-c:a", "aac", "-b:a", "192k"]
        video = work / "documentary.mp4"
        run("ffmpeg", "-v", "error", "-nostdin", "-f", "concat", "-safe", "0", "-i", str(listing),
            *audio, "-t", str(frames / FPS), "-c:v", "copy", "-movflags", "+faststart", str(video))
        probe = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)))
        streams = probe["streams"]
        picture = next(s for s in streams if s["codec_type"] == "video")
        if int(picture["nb_frames"]) != frames or abs(float(probe["format"]["duration"]) - frames / FPS) > 1 / FPS:
            raise ValueError("output duration or frame count does not match the timeline")
        if sum(s["codec_type"] == "audio" for s in streams) != (music is not None):
            raise ValueError("unexpected audio stream configuration")
        video.replace(target)
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--size", default="1920x1080")
    parser.add_argument("--workers", type=int, default=min(4, max(1, (os.cpu_count() or 2) // 2)))
    parser.add_argument("--clean", action="store_true", help="omit burned-in subtitle text and still export SRT")
    parser.add_argument("--preview", type=int, help="render the first N shots in a separate preview folder")
    args = parser.parse_args(argv)
    try:
        width, height = map(int, args.size.lower().split("x"))
        if width <= 0 or height <= 0 or width % 2 or height % 2 or args.workers < 1:
            raise ValueError("size must contain two positive even dimensions and workers must be positive")
        project = args.project.resolve()
        plan, assets = load_project(project, args.preview)
        shots = plan["shots"]
        if args.preview is not None and not 1 <= args.preview <= len(shots):
            raise ValueError("preview shot count must be between 1 and the number of shots")
        selected = shots[:args.preview]
        music = local_file(project, plan["music"]) if plan.get("music") else None
        out = project / "out" / "preview" if args.preview is not None else project / "out"
        cache = out / ".shots"
        cache.mkdir(parents=True, exist_ok=True)
        jobs = [(i, shot, assets[shot["asset"]]) for i, shot in enumerate(selected, 1)]
        with ThreadPoolExecutor(args.workers) as pool:
            clips = list(pool.map(lambda job: render_shot(project, cache, job, width, height, not args.clean), jobs))
        frames = sum(shot["seconds"] for shot in selected) * FPS
        target = assemble(out, clips, music, frames)
        write_deliverables(out, {**plan, "shots": selected, "seconds": frames // FPS}, assets)
        print(f"Wrote {target} ({frames} frames at {FPS} fps)")
    except (KeyError, OSError, ValueError, TypeError) as error:
        parser.exit(1, f"documentary: {error}\n")


if __name__ == "__main__":
    main()
