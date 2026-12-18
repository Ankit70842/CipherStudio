"""Update caption strips in a sibling copy of the completed Blender edit."""
import bpy,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'outputs/voice-note-v1/caption-review-r1'
data=json.loads((OUT/'captions.json').read_text())
scene=bpy.context.scene
editor=scene.sequence_editor
strips=editor.strips
# Resolve old relative media paths before saving to the sibling revision folder.
bpy.ops.file.make_paths_absolute()
for strip in list(strips):
    if strip.type=='TEXT' and strip.channel==4:strips.remove(strip)
for i,cue in enumerate(data['cues']):
    start=max(1,math.floor(cue['start']*24)+1);end=min(scene.frame_end+1,math.ceil(cue['end']*24)+1)
    strip=strips.new_effect(f'Caption {i+1:02d}',type='TEXT',channel=4,frame_start=start,frame_end=end)
    strip.text=cue['text'];strip.font_size=32;strip.color=(.94,.97,1,1)
    strip.location=(.5,.105);strip.alignment_x='CENTER';strip.wrap_width=.90
    strip.use_box=True;strip.box_color=(.02,.04,.08,1);strip.use_shadow=True
    strip.font=bpy.data.fonts.load('C:/Windows/Fonts/segoeuib.ttf',check_existing=True)
scene['review_status']='Sampled rendered-edit visual review; caption phrase grouping corrected; listening and user creative approval remain pending'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'cipher-voice-note-reviewed.blend'))
bpy.ops.file.make_paths_relative()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'cipher-voice-note-reviewed.blend'))
print('Saved sibling reviewed caption edit; original project retained.')
