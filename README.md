# Claude Shorts Skills

**English** · [Bahasa Indonesia](README.id.md)

[![check](https://github.com/fahniazz/claude-shorts-skills/actions/workflows/check.yml/badge.svg)](https://github.com/fahniazz/claude-shorts-skills/actions/workflows/check.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE) [![GitHub stars](https://img.shields.io/github/stars/fahniazz/claude-shorts-skills?style=social)](https://github.com/fahniazz/claude-shorts-skills/stargazers)

[Claude Code](https://claude.com/claude-code) skills for making vertical short videos (YouTube Shorts, TikTok, Reels): animated 3D story shorts, 3D educational reels with two original looks, and word-synced captions. No AI video generator: the picture is rendered with three.js inside [Remotion](https://www.remotion.dev/).

## Made with these skills

<p align="center">
  <a href="https://www.youtube.com/shorts/SyGejh7OGvc"><img src="docs/demo/cut-the-rope.gif" width="190" alt="Cut the Rope"></a>
  <a href="https://www.youtube.com/shorts/-dr5RuXq-is"><img src="docs/demo/invented-electricity.gif" width="190" alt="How You Invented Electricity"></a>
  <a href="https://www.youtube.com/shorts/JcwlOpPGPBg"><img src="docs/demo/saved-by-the-stink.gif" width="190" alt="Saved by the Stink"></a>
  <a href="https://www.youtube.com/shorts/D0rqckAfzV8"><img src="docs/demo/invented-lighthouse.gif" width="190" alt="How You Invented the Lighthouse"></a>
</p>
<p align="center"><i>Cartoon 3D shorts. Click a clip to watch the full short on YouTube.</i></p>

Every frame is rendered on a home PC with three.js inside Remotion; no AI video generator, no stock footage.

### More videos made with these skills

| Channel | Videos |
|---|---|
| [UntoldAnimation](https://www.youtube.com/@UntoldAnimationYT) (English, `cartoon-3d-short`) | [Why Perfect Escape Tunnels Collapse](https://www.youtube.com/shorts/WZYyPAWdEp4) · [The Ships That Climbed a Hill](https://www.youtube.com/shorts/Gdv81sMPrAI) · [The Plumber Who Held the Door for the Mona Lisa Thief](https://www.youtube.com/shorts/pZ3_YFUlHmw) · [Stopped by Thin Air](https://www.youtube.com/shorts/dZ-4eEUPRvQ) · [The Thief Who Died On Time](https://www.youtube.com/shorts/RD29XwYLITE) · [The Thief Who Cried Wolf](https://www.youtube.com/shorts/xkngcssRhjw) |

## The skills

| Skill | What it does |
|---|---|
| [`cartoon-3d-short`](skills/cartoon-3d-short) | 55-70 s vertical cartoon story shorts: 2D characters in a 3D world. Script formulas, voice-over, shot plan, camera, acting presets, sound mix, QA review agents and the final render. Looks: painted, PBR, paper diorama. |
| [`edu-reels-3d`](skills/edu-reels-3d) | 20-60 s 3D educational reels (1080x1920, 30 fps) with two original looks: `preset_explorer_world` (clean stylized explainer) and `preset_shinobi_world` (anime-style cel shading, energy flows). Smooth frame-based camera, one focus per beat, labels inside the safe zone. |
| [`captions`](skills/captions) | Word-synced captions as a separate green-screen (and optional ProRes 4444 alpha) clip for After Effects, timed to the narration and kept clear of the Shorts UI. |

## Install

Step-by-step guide for beginners (Windows): [README.id.md](README.id.md) (Indonesian).

1. Clone this repo.
2. Copy the skills you want into `~/.claude/skills/`:
   ```bash
   cp -r skills/* ~/.claude/skills/
   ```
3. Install the tools the video skills use: Node 20+, [Remotion](https://www.remotion.dev/) with `@remotion/three`, Python 3 and ffmpeg.
4. In Claude Code, ask for example: *"Use the cartoon short skill and make a short about the first elevator brake."*

### macOS

> Tested on macOS (Apple Silicon / M1 Pro, arm64) across `cartoon-3d-short` and `captions`. Linux is not tested yet — reports welcome in [issue #5](https://github.com/fahniazz/claude-shorts-skills/issues/5).

In Terminal:

```bash
# 1. Homebrew (skip if you have it), then the base tools
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install git node python ffmpeg
pip3 install pillow numpy

# 2. Claude Code (run `claude` once and log in)
curl -fsSL https://claude.ai/install.sh | bash

# 3. + 4. Get the skills and copy them into Claude's folder
git clone https://github.com/fahniazz/claude-shorts-skills
mkdir -p ~/.claude/skills && cp -r claude-shorts-skills/skills/* ~/.claude/skills/

# 5. A Remotion project to render in
npx create-video@latest
cd my-video
npm install @remotion/three three @react-three/fiber
claude
```

**macOS notes:**
- **Browser & GL:** Render scripts auto-detect Google Chrome at `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` (or set `CHROME_PATH`, otherwise Remotion uses its own browser). `REMOTION_GL=angle` is the default and works on Apple Silicon.
- **Python:** Use `python3` when running Python scripts directly on macOS (the render/gate scripts already default to `python3` on non-Windows; override with `PYTHON`).
- **TypeScript config (rail template):** A fresh `create-video` project needs `"resolveJsonModule": true`, `"noUnusedLocals": false`, and `"exclude": ["remotion.config.ts", "scripts"]` in `tsconfig.json` (ready-to-use copy in [`skills/cartoon-3d-short/templates/tsconfig.json`](skills/cartoon-3d-short/templates/tsconfig.json)).
- **Captions:** `captions.py` picks `/System/Library/Fonts/Supplemental/Arial Black.ttf` automatically; pass `--font` to use another font.
- **Temp folder:** Optionally set `REMOTION_TMP=.tmp` so Remotion bundle caches stay easy to clean up.

### Linux (not tested yet)

Nobody has rendered a full short on Linux yet, so treat this as a starting point and report what you find in [issue #5](https://github.com/fahniazz/claude-shorts-skills/issues/5).

- **Claude Code:** `curl -fsSL https://claude.ai/install.sh | bash`, then the same steps as macOS with `apt` instead of `brew` (e.g. `sudo apt install git python3 python3-pip ffmpeg`, plus Node 20+ from [nodejs.org](https://nodejs.org/)).
- **Browser:** the render scripts use Google Chrome at `/usr/bin/google-chrome` or `/usr/bin/chromium` when present (or `CHROME_PATH`). Otherwise Remotion downloads its own headless browser, which needs a few system libraries; see Remotion's [Linux dependencies](https://www.remotion.dev/docs/miscellaneous/linux-dependencies).
- **GL:** if `angle` fails, try `REMOTION_GL=angle-egl` (GPU) or `REMOTION_GL=swangle` (no GPU, much slower).
- **Captions:** `captions.py` uses Arial Black from `ttf-mscorefonts-installer` if installed, else DejaVu Sans Bold; `--font` overrides.

## Settings

| Variable | Used for |
|---|---|
| `REMOTION_TMP` | Temp folder for Remotion bundles; put it on a big drive (defaults to the system temp folder). |
| `CHROME_PATH` | Optional Chrome/Chromium for rendering. If unset, the scripts use Chrome's usual Windows, macOS or Linux install when it exists, otherwise Remotion's own downloaded browser. |
| `REMOTION_GL` | Optional Chromium OpenGL renderer (`angle` by default; e.g. `swangle` if there is no usable GPU). |
| `PYTHON` | Optional Python executable called by Node QA/render scripts (defaults to `python` on Windows, `python3` on macOS/Linux). |
| `ELEVENLABS_API_KEY` | Optional AI voice (`templates/scripts/eleven_voice.py`). Put it in your project's `.env`; never commit it. |
| `HF_CACHE_DIR` | Optional cache folder for the faster-whisper model used for word timings. |
| `<ASSETS_DIR>` | In the docs, the folder where you keep your own asset kits (for example [Kenney](https://kenney.nl/) CC0 models). |

## Rules the skills follow

- Story, characters and voice are your own. References are for measuring the look, never for copying content.
- Sound effects are recorded (CC0 / free-licence), not synthesised.
- Characters and captions stay inside the YouTube Shorts safe zone.

## Contributing

Pull requests are welcome. Start with a [`good first issue`](https://github.com/fahniazz/claude-shorts-skills/labels/good%20first%20issue) and read [CONTRIBUTING.md](CONTRIBUTING.md).

## Contributors

Thank you to everyone who has sent a pull request:

- [@vugn](https://github.com/vugn): macOS support (Chrome/GL/python3 fallbacks, rail tsconfig template, macOS notes), tested on Apple Silicon.
- [@FSA-G](https://github.com/FSA-G): portable doc paths, `short_qa.py --help`, and the TypeScript check for the Minecraft engine in CI.
- [@tun1r](https://github.com/tun1r): `--help` for `words_from_voice.py`, `contact_sheet.py` and `beat_sheet.py`.
- [@Divyanshgupta2580](https://github.com/Divyanshgupta2580): the link check (lychee) for the READMEs in CI.
- [@cloudgpuapp](https://github.com/cloudgpuapp): `--help` for `fx_diff.py`, `look_compare.py` and `hdr_sky.py`.
- [@Carlos-Soares706](https://github.com/Carlos-Soares706): one shared Chrome-finder helper for the render scripts, and the bug report template.
- [@Primo2004](https://github.com/Primo2004): Minecraft engine phantoms, held torches, blink, player bed and sheep shear.

## Credits

`cartoon-3d-short` started from the MIT-licensed skill by **Mr omi** (see [`skills/cartoon-3d-short/LICENSE`](skills/cartoon-3d-short/LICENSE)) and was extended here with the diorama and Minecraft looks, an AI director, motion presets, a recorded-SFX audio pipeline, review agents and lessons from shipped shorts. Third-party reference frames from the original package are not included in this repo.

Minecraft is a trademark of Mojang Synergies AB. This project is not affiliated with Mojang or Microsoft.

## License

MIT, see [`LICENSE`](LICENSE). `skills/cartoon-3d-short` keeps its original MIT notice as well.
