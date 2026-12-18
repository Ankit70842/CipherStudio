# CipherStudio

CipherStudio is an experimental Python workspace for prototyping animated educational explainers. It brings together character motion, scene composition, narration, captions, and video assembly across short- and long-form projects.

This repository is a **source-only practice snapshot**, not a packaged application. It contains selected scripts and design notes; required artwork, runtime assets, and local tools are intentionally not included.

## Project map

| Path | Contents |
| --- | --- |
| `approved-v3/` | Character-rig and motion-proof code, plus the small JSON rig and animation descriptions |
| `automation/approvals/` | Local approval and review tooling |
| `automation/approved-topics/` | Reusable scene, motion, and worker components |
| `first-explainer/` | Short-form explainer scene, narration, caption, and edit experiments |
| `long-form/` | Topic-specific long-form scene and worker code |
| `second-explainer/` | Short-form topic scenes, motion, and workers |
| `quality/` | Focused validation, preview, and support utilities |
| `DESIGN_SYSTEM.md` | Visual, motion, narration, and caption direction |
| `CREATIVE_IMPROVEMENTS.md` | Improvement ideas and implementation priorities |
| `VALIDATION.md` | Project history and validation notes |

## Published examples

- [Ghost Army: WWII's Inflatable Tanks](https://www.youtube.com/watch?v=HzG6eD1gcRw) — long-form animated explainer
- [Underwater sprint](https://www.youtube.com/shorts/ow7BnOemuQs) — short-form explainer

## Scope and limitations

Generated renders, image/audio/video assets, Blender project files, model weights, local runtime state, and private approval/publication records are excluded. The account-specific uploader and machine-specific setup are also omitted. `.gitignore` keeps these files out of future commits.

There is no single application entry point or root dependency manifest. Individual scripts may require local assets, Python packages, Blender, FFmpeg, or model files that are not part of this snapshot. Treat the scripts as project examples; a fresh clone is not ready to produce a video without separately restoring and configuring its dependencies and assets.

No project-wide license is declared for CipherStudio-authored material. The included `quality/youtube-skill-tools/` utilities retain their upstream MIT license files.
