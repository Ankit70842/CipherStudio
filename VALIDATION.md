# CipherStudio status — accepted v3 rig available

The previous "artwork preparation blocked" report applied to source-pixel extraction of the flattened detailed turnaround. It did not inspect the completed simplified v3 assets. That report is superseded for the current production path; its original text is preserved under `handoff-history/pre-approved-v3/`.

## Completed and accepted

The user requested a simpler figure, then corrected the hand/joint alignment, then accepted the revised v3 motion. The accepted assets are in `approved-v3/`:

- `review/cipher-motion-test-v3.mp4`: five-second silent H.264 proof, 540x960, 24 fps, 120 frames; full decode previously passed.
- `assets/cipher-rig.blend`: editable parented cutout rig, packed image textures, corrected joint anchors, eye/hand changes and 120-frame proof animation.
- `assets/cipher-layered.ora`: separate positioned neutral-pose RGBA layers.
- `assets/parts/`: transparent components, including eye-free head, separate eye expressions, arm parts with overlap, relaxed hands and pointing hand.
- `assets/rig.json`, `animation.json`: explicit hierarchy, anchors, component dimensions and sampled motion.
- `motion_test.py`, `build_blend.py`: existing proof renderer and editable-scene builder using cached dependencies.

These are reconstructed/simplified artwork assets accepted by the user. They are not original PSD/source layers or lossless pixel extractions of the detailed turnaround. Source-extraction candidates and masks remain intact under the original assets directory.

Visual review of the final proof used representative poses and a 20-frame strip decoded from the actual MP4. It covered idle, anticipation, extension, expression changes and return. The shoulder/elbow/wrist anchors were corrected; the held elbow bend was reduced and hand size adjusted. The user subsequently accepted the improvement. This does not establish that a full explainer is already publishable.

## Remaining

Produce and visually review one original 20–40-second animated explainer using the accepted character, varied scene compositions, narration, captions and sound. The five-second renderer does not already implement that workflow. No full explainer has been produced or approved yet. No publishing is authorized.

There is no missing-artwork blocker for continuing from the accepted v3 motion. Do not restart extraction or request layered originals for components already present. Identify any new concrete artistic limitation honestly when it actually arises.

No spending, downloads or ClipFlow changes. No long job is running as part of this handoff.

## First-explainer implementation (27 November 2026)

The accepted v3 baseline and original working folder were both accessible. All 26 needed assets/scripts already installed in approved-v3 matched the working files by SHA-256; no existing work was overwritten. The obsolete source-extraction path was not restarted.

The first video implementation lives under `first-explainer/`: a six-shot original explanation of why one's recorded voice sounds unfamiliar, based on University of Tokyo and Frontiers hearing-researcher explanations. It extends the accepted cutout renderer and loads the existing accepted Blender rig when creating the editable project. `story.json` records the script, factual sources, and claim boundaries.

Current evidence: representative layout previews and short local preflight checks. Narration, rendered-edit review, and final delivery must be reported separately after the detached production job. No full explainer is yet claimed complete or creatively approved. See `first-explainer/README.md` and `first-explainer/work/status.json` for the production and review boundary.

## Rendered first cut and acting revision

The first cut completed in approximately 248 seconds: 22.25 seconds, 534 frames, 720x1280 at 24 fps, H.264/yuv420p plus AAC stereo. Complete decoding passed. The cached speech recognizer raised no script-mismatch flags. Sampled frames decoded from all six scenes were visually inspected; this is not a real-time playback or listening review. Audio naturalness remains unassessed by direct listening.

The review found awkward orphan caption words; phrase regrouping was encoded into a retained sibling `outputs/voice-note-v1/caption-review-r1/` without regenerating speech. The original cut and assets remain intact.

The user then requested topic-related acting instead of generic hand gestures. This supersedes delivery of the presenter cut. `first-explainer/visuals_lively.py` adds contact-driven play/record taps, recoil after playback, a hand-to-head gesture for bone conduction, and a moving mixer control at the payoff. Four peak contacts were checked against source artwork endpoints to within one stage pixel. Joint offsets and artwork remain unchanged. Layout poses were inspected; this is not yet actual-render review of the revised cut.

The acting revision reuses finished narration at 0.94x with mapped caption times and additional reaction pauses. Its production directory is `first-explainer/work/lively-v2/`; intended outputs are `outputs/voice-note-lively-v2/`. A separate bounded detached job owns rendering, editable-project export and notifications. Final visual/listening review and user creative approval remain required. No publishing is authorized.

## Actual-render review of lively v2

The revision completed: 25.79 seconds, 619 frames at 720x1280/24 fps, H.264/yuv420p with AAC stereo; full decoding and editable Blender export passed. Inspected 18 decoded scene samples and nine additional targeted frames from the actual MP4, covering play, recoil, head-touch return, recording and fader contact. This is sampled visual review, not a claim of real-time viewing or direct audio listening.

Verdict: improved draft requiring polish. Phone taps and fader contact read clearly, and orphan caption words have been regrouped. At approximately 12.2 seconds the returning forearm leaves the right edge of the close-up. Gaze remains predominantly toward the viewer during prop interactions; two explanation scenes still have long static stances. The head-touch and amber graphic need a clearer visual relationship to the mechanism. These findings are recorded in `outputs/voice-note-lively-v2/review-notes.json`; production status is `reviewed_needs_revision`. Narration naturalness and user creative approval remain pending. No new render or publishing was launched during this review.

## Directness and reference review

Following the user's retention and usage feedback, opened and played an Explanators reel and a Bioforceman reel in logged-in Vivaldi and inspected successive playback screenshots. Saved the observed staging/comparison techniques, exact links, limits, and specific applications in `first-explainer/reference-observations.json`. This was actual sampled browser playback, not profile-only research; no direct listening, full viewing, exact timing or measured retention claim is made.

Saved a five-shot direct revision in `first-explainer/story-direct-v3.json`: state the real question immediately, explain the air and bone routes, show microphone capture, and end on the missing internal contribution. The redundant mixer/soundtrack ending is removed from the proposed revision. Three mechanism narration beats are reusable. This script/staging revision has not yet been rendered; the latest playable cut remains lively v2 with its recorded limitations. No new production job, downloads, spending or publishing was started during the bounded reference review.

## Direct v3 implementation and audio capability

Implemented `visuals_direct.py` and `direct_produce.py` using the accepted assets and existing renderer/worker functions. Design previews were inspected. A bounded check sampled 120 poses; the bone scene's arm remains inside the frame after removing the ambiguous head-touch. The amber explanation is attached to the character/ear region, gaze is directed toward props, the mixer ending is removed, and the final shot returns to playback.

Objective review of lively-v2 audio found zero clipped PCM samples in narration, background and final mix. The final mix peak was approximately -3.92 dBFS. Per-sentence speech rates ranged from 147 to 205 words/minute; inserted pauses totaled 4.2 seconds. These are signal/timing findings, not direct listening or proof of a natural voice.

No enabled tool delivers browser/local speaker audio for perceptual listening. Unmuting Instagram would not resolve that limitation. The direct revision generates only two changed narration beats, reuses three cached beats, eases the fastest delivery, reduces pauses, and measures the new mix. It preserves prior files in a separate output folder. `first-explainer/NEXT-STEPS.md` records the remaining actual-edit, technical audio and creative/listening review steps. Completion remains unclaimed until the detached job and actual-output review finish.

## Eight popular reel references and next performance direction

At the user's request, opened and played two popular examples from each of Bioforceman, Explanators, Swolo (@swolotips), and Rick the Engineer (@rick.theengineer). Used rounded play counts observed on their Instagram reel grids: 1.5M/852K, 5.2M/5.1M, 3.6M/3.4M, and 1.4M/768K respectively. Compared 78 distinct grid entries in bounded samples. This supports selecting high-performing examples, not certifying the all-time top two from each entire account.

Inspected sampled visual playback and successive scene states for all eight. Some Bioforceman clips are multi-minute; their opening/demonstration excerpts were sampled. No complete-viewing, direct-listening, fitness/security fact-verification, or measured-retention claim is made. Saved exact links, observations, applications and limitations in `research/eight-reel-study-2026-11-27.json`, with count evidence in a companion JSON.

The synthesis is that Cipher needs a coherent physical task rather than more independent gestures. Updated the next steps to first prove an eight-second phone pickup/listen/reaction excerpt with grip continuity, weight shift, gaze and readable consequences, then integrate it with the current concise narration and a live-versus-playback mechanism cutaway. This research turn did not alter the approved character, launch another render, spend money, or publish anything.

## Physical performance excerpt implementation

Reviewed direct-v3's actual decoded scene samples and saved findings under its output directory. Its last caption contains a visible ASR phrase error despite high character similarity: the raw recognition says “That's whether according sounds unfamiliar.” The authored ending is “That's why the recording sounds unfamiliar.” This is recorded for sentence-span correction during the next full edit; direct listening remains unavailable.

Implemented an eight-second silent phone performance using the accepted v3 parts, measured joint offsets and existing renderer. Authored attention, reach, grasp, lift/listen, recoil, examine and settle key poses in `first-explainer/phone-performance-keys.json`. The phone becomes hand-relative at 1.8 seconds; feet remain planted through hip/torso weight shifts. Existing relaxed hand artwork supplies corner occlusion; no new character/grip artwork was generated.

Inspected eight design poses and corrected an excessively bent initial leg stance and phone overlap with the face. Numeric checks over 192 poses pass with subpixel foot/prop drift and continuous attachment. These checks establish geometry continuity, not final artistic quality. The excerpt's bounded detached worker renders only this performance and an editable Blender copy with a separately parented phone. Actual rendered-motion review is still required before full-cut integration. No narration generation, downloads, spending or publishing is needed for this stage.

## Full-cut performance integration

Reviewed the rendered excerpt's eight decoded poses and retained numeric results, and saved observations in `outputs/phone-performance-v1/review-notes.json`. The visible grip, planted feet, lift/listen and recoil are suitable for integration, with front-view cutout and stylized hand limitations retained. This is sampled actual-frame review, not a claim of real-time viewing or direct listening.

Implemented a continuous held-phone performance across the concise edit. The existing pickup sequence occupies the opening; the free hand touches the collarbone during the internal-vibration explanation; microphone and playback shots raise the same held phone. Camera cuts transform the actor and prop together. Fixed a foreground-depth issue that initially hid the chest-contact forearm behind the shirt, and mirrored that depth change in the editable Blender scene. Numeric checks over all 473 poses preserve corrected arm offsets and the hand-relative phone transform.

Reused the existing narration and timing; the final caption is replaced with the authored sentence over the original measured sentence span, retaining raw recognition and a listening-review flag. No new voice or ASR generation is used. The separate integrated-v4 worker will rebuild the quiet sound bed with cues tied to actual grasp/playback events, render once, export the editable character and phone, and create decoded actual-edit review frames. Final review remains pending until those outputs exist. Earlier outputs and ClipFlow are preserved; no spending, downloads or publishing.

## Integrated v4 actual-output review and delivery

Integrated v4 completed: 19.71 seconds, 473 frames, 720x1280/24 fps, H.264/yuv420p with AAC stereo. Full decode and native Blender export passed. Inspected decoded actual-edit frames covering pickup, held listening, recoil, air route, foreground collarbone contact, microphone capture and final playback. The phone remains in the sampled grasp/camera transitions, the foreground arm is visible, and the final caption contains the authored sentence. No new unintended joint separation or character clipping was identified in those samples.

Audio signal measurements: -16.6 integrated LUFS, -4.2 dBFS measured true peak and zero clipped PCM samples. Narration was reused unchanged. Direct listening remains unavailable, so naturalness and exact final spoken wording are not certified. The corrected caption retains its original sentence timing and recognition discrepancy record.

Verified the playable MP4, editable Blender project and caption/review files under `outputs/voice-note-integrated-v4/`. Detailed findings and remaining front-view cutout, simplified grip, small phone and external image-sequence limitations are saved in `review-notes.json`. Status is `reviewed_awaiting_user_approval`. This is sampled actual-output review rather than real-time playback; stop here for the owner's creative/listening review. No publishing, spending, downloads or ClipFlow changes.

## Owner feedback and studio v5 implementation

The owner reports that the integrated-v4 voice feels unnatural and that the background and character motion remain insufficient. That listening/creative feedback supersedes technical meter-based readiness. Implemented a room setting with a window, skyline, acoustic treatment, shelf, desk, practical lamp, plant, rug and perspective floor, retaining the same character artwork. Added a two-foot stepping trajectory with planted stance phases before pickup and closer framing tied to grasp/listening/mechanism shots. Inspected nine layout poses and checked solvability across a 473-frame trial timeline. Previous render files and default performance settings remain intact.

The new voice path generates one continuous 54-word conversational take from the already cached model, with no per-shot synthesis resets or time stretching. A separate cached Kokoro George comparison is optional and must not block the primary render. One whole-take recognition pass provides measured shot/caption spans; raw recognition and differences remain retained. Neither ASR nor loudness checks establish naturalness. Direct listening remains unavailable, and no claim is made that the new voice sounds better before the owner evaluates it.

The separate studio-v5 worker owns bounded voice generation, optional comparison, timing, quiet mix, rendering, editable export and completion/failure notification. Actual rendered-edit and listening approval remain pending. No new models, downloads, spending, account changes or publishing are involved.
