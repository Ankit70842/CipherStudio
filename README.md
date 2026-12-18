<div align="center">

# CipherStudio

**A Python and Blender workspace for experimenting with animated educational explainers**

![Python](https://img.shields.io/badge/Python-workspace-3776AB?logo=python&logoColor=white)
![Blender](https://img.shields.io/badge/Blender-animation-E87D0D?logo=blender&logoColor=white)
![Project status](https://img.shields.io/badge/status-source%20snapshot-64748B)

</div>

CipherStudio explores how character performance, scene composition, narration, captions, and sound can work together in short- and long-form explainers. The repository is a **source-only practice snapshot**, not a packaged application or turnkey video generator.

## Selected work

Two published examples show the range of explainer experiments:

| Example | Format |
| --- | --- |
| [Ghost Army: WWII's Inflatable Tanks](https://www.youtube.com/watch?v=HzG6eD1gcRw) | Long-form animated explainer |
| [Underwater sprint](https://www.youtube.com/shorts/ow7BnOemuQs) | Short-form explainer |

The accepted simplified character baseline is represented by this transparent cutout-parts atlas. It is a character-art reference, not a frame from a finished explainer.

<img src="approved-v3/assets/cipher-parts-atlas.png" alt="Accepted Cipher character cutout-parts atlas" width="760">

## Production ideas explored

- **Character animation:** cutout-rig experiments, pivots, poses, and expressive movement.
- **Visual explanation:** topic-specific scenes, motion graphics, and composition tests.
- **Editorial assembly:** narration, captions, sound, and timing considered alongside the visuals.
- **Review-first workflow:** validation notes distinguish previews and drafts from reviewed or approved delivery.

These are areas explored across separate scripts and project folders, not promises of a single integrated production pipeline.

## Project map

| Path | Focus |
| --- | --- |
| `approved-v3/` | Accepted simplified character-rig baseline and motion proof |
| `first-explainer/` | Short-form explainer experiments and review records |
| `second-explainer/`, `long-form/` | Additional topic and format experiments |
| `automation/` | Local approval, scene, motion, and worker utilities |
| `quality/` | Focused validation and support tools |
| `DESIGN_SYSTEM.md` | Visual, motion, narration, and caption direction |
| `CREATIVE_IMPROVEMENTS.md` | Improvement ideas and implementation priorities |
| `VALIDATION.md` | Project status, evidence, and known review limits |

## Environment and use

There is no single application entry point or root dependency manifest. Individual experiments may require Python packages, Blender, FFmpeg, local artwork, audio, or model files. Dependencies and assets are not bundled consistently, so a fresh clone is **not** ready to render a video without restoring and configuring the inputs for a specific experiment.

Start with the README in the selected experiment folder and its accompanying validation notes. Treat project scripts as examples; do not assume one command works across all experiments.

## Scope and licensing

Generated media, large art/audio/video assets, local runtime state, and private approval or publication records are not part of this source snapshot. Account-specific uploader configuration and machine-specific setup are also excluded.

No project-wide license is declared for CipherStudio-authored material. The included `quality/youtube-skill-tools/` utilities retain their upstream MIT license files; those notices do not license the rest of this repository.
