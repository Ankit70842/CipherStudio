"""Five small isolated prop stills for visual review, no video/narration jobs."""
import bpy,sys,math,json
from pathlib import Path
from mathutils import Vector
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];sys.path.insert(0,str(HERE));import props
sys.path.insert(0,str(ROOT/'long-form/ghost-army'));from helpers import material,box,area
out=HERE/'prop-stills';out.mkdir(exist_ok=True)
for name in ('train_car','period_wagon','harbour_ship','palace_block','globe'):
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 scene=bpy.context.scene;scene.render.engine='BLENDER_EEVEE_NEXT';scene.eevee.taa_render_samples=16;scene.render.resolution_x=640;scene.render.resolution_y=360;scene.render.resolution_percentage=100;scene.view_settings.view_transform='Standard';scene.world.use_nodes=True;bg=scene.world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.07,.10,.13,1);bg.inputs[1].default_value=.5
 body=(.14,.28,.38) if name not in ('period_wagon','globe') else (.30,.18,.09) if name=='period_wagon' else (.03,.34,.55)
 mats={key:material(name+' '+key,color) for key,color in {'body':body,'trim':(.10,.16,.19),'glass':(.05,.17,.23),'wheel':(.035,.045,.055),'cream':(.76,.71,.56)}.items()}
 root=getattr(props,name)(name,mats);floor=material('Quiet ground',(.14,.19,.20));box('Review ground',(0,0,-.08),(50,50,.16),floor,0)
 area('Review key',(-4,-6,10),1700,(1,.88,.72),5,(0,0,1));area('Review fill',(5,-2,6),900,(.55,.77,1),5,(0,0,1))
 bpy.ops.object.camera_add(location=(7,-11,6));cam=bpy.context.object;cam.data.type='ORTHO';cam.data.ortho_scale=8.5 if name!='globe' else 4.8;cam.rotation_euler=(Vector((0,0,1.25))-cam.location).to_track_quat('-Z','Y').to_euler();scene.camera=cam
 scene.render.image_settings.file_format='PNG';scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
(HERE/'prop-stills.json').write_text(json.dumps({'stills':5,'size':[640,360],'narration':False,'video_render':False,'limits':'Prop appearance only, not actor/motion/framing of full videos'},indent=2))
