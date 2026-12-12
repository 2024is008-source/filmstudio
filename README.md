<h1 align="center">FilmStudio</h1>

<p align="center">An archive-first documentary studio for your coding agent.</p>

## Make a documentary

FilmStudio finds real archive images, records their credits, and adds AI illustrations when
a shot needs an explanatory visual. The same timeline produces the video, timed script,
SRT and an OpenMontage cut list. Run the following from the checkout with Python and FFmpeg installed.

```powershell
python -m venv .venv
$python = './.venv/Scripts/python.exe'
& $python -m pip install -r requirements.txt
& $python filmstudio.py new projects/my-film --title "Wright first flight 1903"
& $python filmstudio.py plan projects/my-film
& $python filmstudio.py source projects/my-film opening "File:First flight3.jpg"
& $python filmstudio.py build projects/my-film
```

The new project starts with a ten-second shot. Edit `timeline.json` to add shots,
captions, and a target runtime. Use `source-url` for an image from NASA or another
archive when you already have its source page and reuse terms. `build` downloads selected
archive images and writes the results under the project's `out` folder.

In Codex, describe the topic, runtime and narration preference. The project workflow uses
ImageGen for illustration briefs and imports approved images with an on-screen
**AI-generated illustration** label. The command line can plan and import those images without
requiring an API key. Existing documentary photographs stay credited to their archives.

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-24292f?style=flat" alt="MIT License" /></a>
  &nbsp;
  <img src="https://img.shields.io/badge/agents-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Cursor%20%C2%B7%20Gemini%20%C2%B7%20OpenCode-24292f?style=flat" alt="Works with Claude Code, Codex, Cursor, Gemini CLI and OpenCode" />
  &nbsp;
  <a href="https://github.com/Moh4696/cinematic-skill/actions/workflows/check.yml"><img src="https://github.com/Moh4696/cinematic-skill/actions/workflows/check.yml/badge.svg" alt="Checks" /></a>
</p>

<p align="center">
  <img src="examples/film-cold-open.webp" alt="The cold open of a code-built documentary about the first flight: the date set big on a yellow block, the camera pulls back to a map pin on the Outer Banks, then glides to the 1903 first-flight photograph pinned to a cork wall as counters roll up to 12 seconds and 120 feet." width="100%" />
</p>

Ask your agent for "a 90 second documentary about the Wright brothers" and it writes the script, records a voice, finds public-domain photos with their licences, and builds one continuous camera move over a single designed world. Stamps slam, highlighters swipe and numbers roll up on the exact word the narrator says. It finishes with sound effects, an optional score and burned-in captions.

Nothing is generated video. Every frame is drawn by code (Skia, in Python), so the film renders the same every time, changes are cheap, and a new voice re-times the whole film by itself.

<table>
  <tr>
    <td width="50%"><img src="examples/film-wall.webp" alt="The final pull-back of the documentary: a US map print with Ohio and North Carolina filled, a route from Dayton to Kill Devil Hills, portraits, a typeset letter, Langley's failed machine with two stamps, and the first-flight photo with its counters, all on one cork wall" /></td>
    <td width="50%"><img src="examples/film-explainer.webp" alt="The starter explainer in the light studio look: the title From Cherry to Cup over four cards, Grow, Pick, Roast and Brew, joined by arrows, with a 200 degree counter" /></td>
  </tr>
</table>

<sub>Left: the final frame of "Twelve Seconds", the 90 second documentary that ships as the worked example, made from seven public-domain photos. Right: the starter explainer that every new project begins as.</sub>

## Original Cinematic Skill installation options

```bash
npx skills add Moh4696/cinematic-skill
```

That uses the [`npx skills`](https://github.com/vercel-labs/skills) CLI (Node 22.20+). It installs for Claude Code, Codex, Cursor, Gemini CLI, OpenCode and dozens more. Start a new agent session afterwards.

<details>
<summary>Claude Code plugin</summary>

```
/plugin marketplace add Moh4696/cinematic-skill
/plugin install cinematic-skill@cinematic-skill
```

</details>

<details>
<summary>Codex plugin</summary>

```bash
codex plugin marketplace add Moh4696/cinematic-skill
codex plugin add cinematic-skill@cinematic-skill
```

</details>

<details>
<summary>Gemini CLI</summary>

```bash
gemini extensions install https://github.com/Moh4696/cinematic-skill
```

</details>

<details>
<summary>Without Node: the shell installer</summary>

```bash
curl -fsSL https://raw.githubusercontent.com/Moh4696/cinematic-skill/main/install.sh | bash
```

It clones to `~/.cinematic-skill` and links the skill into every coding agent it finds. Run it again to update. From a clone: `./install.sh --claude --codex`, `./install.sh --dir path/to/skills`, `./install.sh --copy`, `./install.sh --uninstall`.

</details>

Then install what the scripts use:

```bash
pip install -r requirements.txt      # skia-python, numpy, pillow (scipy optional)
```

ffmpeg must be on your PATH. The skill's `check_setup.py` checks everything and says what's missing.

### Windows setup from a checkout

Run these commands in PowerShell from the repository folder. Install FFmpeg first if `ffmpeg -version` fails.

```powershell
python -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
& $python .\skills\cinematic-film\scripts\check_setup.py
```

The scratch narration uses an installed Windows Speech voice when `say` and `espeak-ng` are unavailable. Use `--voice` with the name of an installed voice to select a different one.

### Archive documentaries without narration

FilmStudio can edit real photographs and footage from a shot timeline without a voice track.
The montage workflow uses an asset manifest, exact shot lengths, slow camera moves over stills,
source labels, optional instrumental music, and timed on-screen text. It exports an MP4, a
timed Markdown script, an SRT, image credits, and a cut list using OpenMontage's edit-decisions schema.
The cut list is an interchange file for basic cuts and subtitle timing. FilmStudio retains its
exact camera moves and title styling in the project timeline.

```powershell
$python = './.venv/Scripts/python.exe'
& $python ./projects/roman-first-light/prepare_media.py
& $python ./filmstudio.py build ./projects/roman-first-light
```

Edit the example's `timeline.json` and `assets.json` to change the story or sources. Add
`--preview 2` to render only the opening two shots. Use `--clean` to export a video
with separate captions for YouTube. The original narrated scene renderer remains available.

See the [OpenMontage documentary montage workflow](https://github.com/OpenMontageInc/OpenMontage/tree/816c0f8aa4ab23ca1b0363282592a6441a1efd28/skills/pipelines/documentary-montage).

## What it makes

| Kind | Look | Images |
| --- | --- | --- |
| Documentary, history, true crime | Cork evidence wall, slate | Archive photos and documents, black and white |
| Product launch, brand or founder story | Studio, charcoal | Your own product shots and photos, in colour |
| Science, engineering, how it works | Blueprint, paper | Diagrams, archive or AI stills |
| Tech, space, trailers | Night | Screenshots, renders, AI stills |

The items work on every look:

- photos and torn newspaper clippings
- typeset documents with real quotes
- clean cards
- big distressed type and rolling counters
- stamps, pen circles and highlighter swipes
- red string between prints
- maps of any country, with filled regions, routes and markers

A spotlight follows the camera so each line has one hero.

## How it works

1. **Story.** The agent researches, fact-checks and writes the script: one idea per line, and time only moves forward after the opening. Each line also says what the camera shows. A beat table with a chronology lint goes to you for approval.
2. **Voice.** A free scratch voice (macOS `say` or espeak-ng) times the film first. The final voice can be any TTS or a person, recorded one section at a time and split into timed lines automatically. Suspect cuts get flagged.
3. **Images.** Wikimedia Commons search and download, with each licence recorded. Non-free files are refused. You can also add your own photos or AI stills. `credits.md` is written for you.
4. **Scene.** A short Python file places items on the voice's timing (`doc.W(line, "word")`) and keys the camera.
5. **Review.** The agent renders stills and contact strips of every move and checks them for known mistakes before showing you a draft.
6. **Sound and finish.** It synthesises the sound effects (nothing to license) and mixes them with the voice and an optional score, ducked and loudness-normalised. A memory-aware parallel render follows, then four caption styles and an SRT.

The agent stops for your approval after the beat table, the look, and a 30 second draft.

## Try the example

```bash
cd skills/cinematic-film/scripts
python3 new_project.py ~/wright --example
python3 fetch_commons.py get --project ~/wright
python3 make_map.py --project ~/wright && python3 prep_assets.py --project ~/wright
python3 tts_say.py --project ~/wright && python3 split_takes.py --project ~/wright && python3 build_narration.py --project ~/wright
python3 render.py --project ~/wright --size 1280x720 --out out/draft.mp4 --audio audio/narration.m4a
```

On a 16 GB laptop the 92 second film renders at 1080p in about 6 minutes.

## Credits

Built from a 5 minute documentary about Al Capone that exploraX made with an agent, then opened up to any subject. The rules and code here were written from what broke along the way. The example film uses public-domain photographs from Wikimedia Commons; see its `photos.json`.

## Works well with

- [Open 3D Skills](https://github.com/Moh4696/open-3d-skills): three.js scenes, scroll films and frame-exact recording, from the same author. Its `motion-assets` skill plans AI stills.

## Feedback

Open an issue or a pull request, or find me on X at [@exploraX_](https://x.com/exploraX_).

## License

[MIT License](LICENSE) · Copyright (c) 2026 exploraX
