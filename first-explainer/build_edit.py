"""Load the approved .blend, extend its existing pivots, and assemble a VSE edit.

Executed only in cached Blender 4.5; no Pillow or external package needed here.
"""
from pathlib import Path
import bpy, json, math, sys, os
from mathutils import Matrix

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parent
WORK=ROOT/'work';OUT=PROJECT/'outputs/voice-note-v1'
WORK=Path(os.environ.get('CIPHER_WORK_DIR',WORK))
OUT=Path(os.environ.get('CIPHER_OUTPUT_DIR',OUT))
BLEND_NAME=os.environ.get('CIPHER_BLEND_NAME','cipher-voice-note-v1.blend')
if '--smoke' in sys.argv:
    WORK=ROOT/'smoke';OUT=WORK
timing=json.loads((WORK/'timing.json').read_text())
motion=json.loads((WORK/'rig-motion.json').read_text())
captions=json.loads((WORK/'captions.json').read_text())['cues']
count=len(motion)

# The accepted scene is already loaded by the Blender command line. Keep its
# actual objects, textures, pivots, and dimensions rather than rebuilding them.
rig=bpy.context.scene;rig.name='Cipher v3 - editable rig animation'
rig.frame_start=1;rig.frame_end=count;rig.render.fps=24
rig.render.resolution_x=720;rig.render.resolution_y=1280
rig.render.resolution_percentage=100
bones={ob.name.removesuffix('_pivot'):ob for ob in rig.objects if ob.name.endswith('_pivot')}
for ob in rig.objects:
    ob.animation_data_clear()
    if ob.type=='MESH':
        for material in ob.data.materials:
            if material and material.node_tree:
                material.node_tree.animation_data_clear()
    ob.hide_render=False;ob.hide_viewport=False

for sample in motion:
    frame=sample['frame'];world=sample['world']
    for name,ob in bones.items():
        a=Matrix(world[name])
        if ob.parent:
            parent_name=ob.parent.name.removesuffix('_pivot')
            a=Matrix(world[parent_name]).inverted()@a
        # Convert the renderer's down-positive XY plane into Blender's XZ plane.
        basis=Matrix(((a[0][0],0,-a[0][1],a[0][2]/100),
                      (0,1,0,0),(-a[1][0],0,a[1][1],-a[1][2]/100),(0,0,0,1)))
        ob.matrix_basis=basis
        if name=='eyes':ob.scale.z*=sample['blink']
        ob.keyframe_insert(data_path='location',frame=frame)
        ob.keyframe_insert(data_path='rotation_euler',frame=frame)
        ob.keyframe_insert(data_path='scale',frame=frame)
    for name in ('neutral','happy','surprised'):
        ob=bpy.data.objects['eyes_'+name]
        ob.hide_render=name!=sample['expression'];ob.hide_viewport=ob.hide_render
        ob.keyframe_insert(data_path='hide_render',frame=frame)
        ob.keyframe_insert(data_path='hide_viewport',frame=frame)
    for name,value in [('pointing_hand',sample['pointing']),('hand_L_art',1-sample['pointing'])]:
        node=bpy.data.objects[name].data.materials[0].node_tree.nodes['Pose opacity']
        node.outputs[0].default_value=value
        node.outputs[0].keyframe_insert(data_path='default_value',frame=frame)
rig.frame_set(1)

edit=bpy.data.scenes.new('Voice note - editable final cut')
edit.frame_start=1;edit.frame_end=count;edit.render.fps=24
edit.render.resolution_x=720;edit.render.resolution_y=1280;edit.render.resolution_percentage=100
edit.render.film_transparent=False
edit.view_settings.view_transform='Standard'
editor=edit.sequence_editor_create()
strips=getattr(editor,'strips',None)
if strips is None:strips=editor.sequences
for channel,folder,title in [(1,'graphics','Background, phone and explanatory motion'),(2,'character','Accepted Cipher v3 performance')]:
    first=WORK/folder/'00000.png'
    strip=strips.new_image(title,str(first),channel=channel,frame_start=1)
    for i in range(1,count):strip.elements.append(f'{i:05d}.png')
    strip.frame_final_duration=count
    if channel==2:
        strip.blend_type='ALPHA_OVER'
        if hasattr(strip,'alpha_mode'):strip.alpha_mode='STRAIGHT'
mix=strips.new_sound('Narration and original sound bed',str(OUT/'mix.wav'),channel=3,frame_start=1)
for i,cue in enumerate(captions):
    start=max(1,math.floor(cue['start']*24)+1)
    end=min(count+1,math.ceil(cue['end']*24)+1)
    if end<=start:continue
    strip=strips.new_effect(f'Caption {i+1:02d}',type='TEXT',channel=4,frame_start=start,frame_end=end)
    strip.text=cue['text'];strip.font_size=32;strip.color=(.94,.97,1,1)
    strip.location=(.5,.105);strip.alignment_x='CENTER'
    strip.wrap_width=.90
    if hasattr(strip,'use_box'):
        strip.use_box=True;strip.box_color=(.02,.04,.08,1)
    strip.use_shadow=True
    strip.font=bpy.data.fonts.load('C:/Windows/Fonts/segoeuib.ttf',check_existing=True)
for shot in timing['shots']:
    edit.timeline_markers.new(shot['id'],frame=round(shot['start']*24)+1)
edit['baseline']='Accepted approved-v3/assets/cipher-rig.blend; original joint offsets retained'
edit['review_status']='Rendered edit still requires actual visual/listening review and user creative approval'
edit['source']=str(os.environ.get('CIPHER_STORY_FILE',ROOT/'story.json'))+'; '+str(os.environ.get('CIPHER_VISUAL_SOURCE',ROOT/'visuals.py'))+'; '+str(WORK/'rig-motion.json')+'; '+str(WORK/'captions.json')
edit['editing_note']='Background/character sequences and text captions are independent. Regenerate character frames from the editable rig scene or visuals.py after changing poses.'
if bpy.context.window:bpy.context.window.scene=edit
edit.render.image_settings.file_format='FFMPEG'
edit.render.ffmpeg.format='MPEG4';edit.render.ffmpeg.codec='H264';edit.render.ffmpeg.audio_codec='AAC'
edit.render.filepath=str(OUT/'edited-export.mp4')
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':area.type='SEQUENCE_EDITOR';area.spaces.active.view_type='SEQUENCER_PREVIEW'
# Packed textures retain the approved rig artwork; image sequences stay external.
for image in bpy.data.images:
    if image.source=='FILE' and not image.packed_file:
        try:image.pack()
        except RuntimeError:pass
for text_name,path in [('Story and factual sources',Path(os.environ.get('CIPHER_STORY_FILE',ROOT/'story.json'))),('Measured narration and shots',WORK/'timing.json')]:
    block=bpy.data.texts.new(text_name);block.write(path.read_text(encoding='utf-8'))
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/BLEND_NAME))
# Make external media paths portable with the project folder.
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/BLEND_NAME))
print('Saved existing v3 rig animation plus editable layered VSE cut, captions and sound.')
if '--smoke' in sys.argv:
    edit.frame_set(1)
    edit.render.image_settings.file_format='PNG';edit.render.filepath=str(OUT/'edit-smoke.png')
    bpy.ops.render.render(write_still=True)
