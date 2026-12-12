#!/usr/bin/env python3
"""Retrieve the credited archive media and generate the original instrumental bed."""
import json
import shutil
import subprocess
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
RATE = 48000
CHORD_SECONDS = 12
CHORDS = (
    (38, 45, 48, 52, 57), (34, 41, 45, 48, 53), (36, 43, 47, 50, 55), (33, 40, 45, 47, 52),
    (38, 45, 48, 53, 55), (34, 41, 48, 50, 57), (36, 43, 48, 52, 55), (33, 40, 43, 48, 52),
)


def download(asset):
    target = ROOT / asset["file"]
    if target.is_file():
        return
    request = Request(asset["url"], headers={"User-Agent": "FilmStudio documentary archive/1.0"})
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        temporary = Path(folder) / target.name
        with urlopen(request, timeout=60) as response, temporary.open("wb") as stream:
            shutil.copyfileobj(response, stream)
        if asset["kind"] == "image":
            with Image.open(temporary) as image:
                image.verify()
        temporary.replace(target)


def tone(note, time):
    frequency = 440 * 2 ** ((note - 69) / 12)
    phase = 2 * np.pi * frequency * time
    return (np.sin(phase + .13 * np.sin(.37 * time)) + .19 * np.sin(2 * phase + .33)) / 1.19


def compose_score(path, duration):
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / path.name
        with wave.open(str(temporary), "wb") as output:
            output.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
            for second in range(duration):
                time = second + np.arange(RATE) / RATE
                left, right = np.zeros(RATE), np.zeros(RATE)
                chord_index = second // CHORD_SECONDS
                for index in range(max(0, chord_index - 1), chord_index + 1):
                    local = time - index * CHORD_SECONDS
                    attack = np.sin(np.minimum(local / 4, 1) * np.pi / 2) ** 2
                    release = np.cos(np.clip((local - CHORD_SECONDS) / 4, 0, 1) * np.pi / 2) ** 2
                    chord = CHORDS[index % len(CHORDS)]
                    for voice, (note, gain, pan) in enumerate(zip(chord, (.074, .050, .036, .024, .014),
                                                                  (.50, .23, .72, .37, .67))):
                        swell = .82 + .18 * np.sin(2 * np.pi * (.09 + voice * .018) * time + voice)
                        layer = gain * attack * release * swell * tone(note, time)
                        left += layer * np.sqrt(1 - pan)
                        right += layer * np.sqrt(pan)
                    for offset, note in zip((1.25, 4.75, 8.25), (chord[2]+13, chord[3]+12, chord[4]+12)):
                        age = local - offset
                        envelope = np.clip(age * 7, 0, 1) * np.exp(-np.maximum(age, 0) * .78)
                        left += .013 * envelope * tone(note, time)
                        right += .011 * envelope * tone(note, time - .011)
                fade = np.minimum(1, time / 2) * np.minimum(1, (duration - time) / 5)
                stereo = np.stack((left * fade, right * fade), axis=-1)
                output.writeframes(np.rint(np.clip(stereo, -1, 1) * 32767).astype("<i2").tobytes())
        temporary.replace(path)


def main():
    manifest = json.loads((ROOT / "assets.json").read_text(encoding="utf-8"))
    plan = json.loads((ROOT / "timeline.json").read_text(encoding="utf-8"))
    (ROOT / "media").mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(download, (asset for key, asset in manifest.items() if key != "beta-still")))
    still = ROOT / manifest["beta-still"]["file"]
    if not still.is_file():
        subprocess.run(["ffmpeg", "-v", "error", "-ss", "4", "-i", str(ROOT / manifest["beta"]["file"]),
                        "-frames:v", "1", "-q:v", "2", str(still)], check=True)
    score = ROOT / plan["music"]
    if not score.is_file():
        compose_score(score, plan["seconds"])
    print("Roman archive media and instrumental score are ready.")


if __name__ == "__main__":
    main()
