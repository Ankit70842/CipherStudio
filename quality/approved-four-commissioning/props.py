"""Original reusable bpy primitive props. Import has no side effects.

NOT run in Blender, rendered, or physically/creatively approved. Caller supplies
materials dict with keys body, trim, glass, wheel, cream. Each function returns an
unparented empty root at the origin; meshes are parented under it at local coords.
Conventions: travel +x (length), width y, z up, camera from -y. Land props bottom>=0.
"""
import bpy
import math
from mathutils import Matrix


def _run(op, **kw):
    result = op(**kw)
    if 'FINISHED' not in result:
        raise RuntimeError('primitive op failed: %r' % (result,))
    return bpy.context.active_object


def _place(obj, name, mat, parent, location=(0., 0., 0.), scale=None, rotation=(0., 0., 0.)):
    obj.name = name
    obj.location = location
    obj.rotation_euler = rotation
    if scale is not None:
        obj.data.transform(Matrix.Diagonal((*scale,1.)))
        obj.data.update()
    if mat is not None:
        obj.data.materials.append(mat)
    obj.parent = parent
    return obj


def _root(name):
    obj = _run(bpy.ops.object.empty_add, type='PLAIN_AXES', location=(0., 0., 0.))
    obj.name = name
    return obj


def _cube(name, mat, parent, location, scale):
    return _place(_run(bpy.ops.mesh.primitive_cube_add, size=1., location=location),
                  name, mat, parent, location, scale)


def _cyl(name, mat, parent, location, radius, depth, rotation=(0., 0., 0.), vertices=16):
    return _place(_run(bpy.ops.mesh.primitive_cylinder_add, radius=radius, depth=depth,
                       vertices=vertices, location=location, rotation=rotation),
                  name, mat, parent, location, rotation=rotation)


def _sphere(name, mat, parent, location, scale, segments=16, rings=8):
    obj = _run(bpy.ops.mesh.primitive_uv_sphere_add, radius=1., segments=segments,
               ring_count=rings, location=location)
    for polygon in obj.data.polygons:polygon.use_smooth=True
    return _place(obj, name, mat, parent, location, scale)


def train_car(name, mats):
    root = _root(name)
    _cube(name + '-body', mats['body'], root, (0., 0., 1.45), (6., 1.4, 1.9))
    _cube(name + '-roof', mats['trim'], root, (0., 0., 2.45), (6., 1.4, 0.1))
    _cube(name + '-stripe', mats['trim'], root, (0., -0.71, 1.0), (6., 0.02, 0.3))
    for i, wx in enumerate((-2.2, -0.7, 0.8, 2.2)):
        _cube('%s-window-%d' % (name, i), mats['glass'], root, (wx, -0.71, 1.9), (0.9, 0.02, 0.6))
    for i, wx in enumerate((-2., 2.)):
        for j, wy in enumerate((-0.6, 0.6)):
            _cyl('%s-wheel-%d-%d' % (name, i, j), mats['wheel'], root, (wx, wy, 0.35),
                 0.35, 0.2, rotation=(math.pi / 2, 0., 0.))
    return root


def period_wagon(name, mats):
    root = _root(name)
    _cube(name + '-floor', mats['body'], root, (0., 0., 0.5), (2.8, 1.5, 0.1))
    _cube(name + '-side-a', mats['trim'], root, (0., -0.7, 0.8), (2.8, 0.1, 0.5))
    _cube(name + '-side-b', mats['trim'], root, (0., 0.7, 0.8), (2.8, 0.1, 0.5))
    _cube(name + '-end-a', mats['trim'], root, (-1.35, 0., 0.8), (0.1, 1.5, 0.5))
    _cube(name + '-end-b', mats['trim'], root, (1.35, 0., 0.8), (0.1, 1.5, 0.5))
    for i, wx in enumerate((-0.9, 0.9)):
        for j, wy in enumerate((-0.65, 0.65)):
            w = _cyl('%s-wheel-%d-%d' % (name, i, j), mats['wheel'], root, (wx, wy, 0.4),
                     0.4, 0.2, rotation=(math.pi / 2, 0., 0.))
            w['role'] = 'wheel'
            w['wheel_radius'] = 0.4
    return root


def harbour_ship(name, mats):
    root = _root(name)
    _sphere(name + '-hull', mats['body'], root, (0., 0., 0.), (3., 0.75, 0.7), 24, 12)
    _cube(name + '-deck', mats['trim'], root, (0., 0., 0.5), (5., 1.3, 0.1))
    _cube(name + '-cabin', mats['cream'], root, (-0.5, 0., 0.9), (1.6, 1.0, 0.7))
    for i, fx in enumerate((0.6, 1.4)):
        _cyl('%s-funnel-%d' % (name, i), mats['trim'], root, (fx, 0., 1.3), 0.18, 0.8, vertices=24)
    return root


def palace_block(name, mats):
    root = _root(name)
    _cube(name + '-lower', mats['cream'], root, (0., 0., 1.), (5., 2., 2.))
    _cube(name + '-upper', mats['cream'], root, (0., 0., 2.5), (4., 1.6, 1.))
    _cube(name + '-roof', mats['trim'], root, (0., 0., 3.05), (5.2, 2.2, 0.1))
    for i, wx in enumerate((-1.6, -0.5, 0.6, 1.7)):
        _cube('%s-window-%d' % (name, i), mats['glass'], root, (wx, -1.01, 1.4), (0.6, 0.02, 0.8))
    _cube(name + '-door', mats['trim'], root, (0., -1.01, 0.5), (0.6, 0.02, 1.0))
    return root


def globe(name, mats):
    root = _root(name)
    _sphere(name + '-sphere', mats['body'], root, (0., 0., 1.), (1., 1., 1.), 24, 16)
    return root