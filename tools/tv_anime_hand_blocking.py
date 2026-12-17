"""Blender 5.2 station handoff. Run in background mode with --factory-startup.

blender -b --factory-startup --python-exit-code 1 -P tools/tv_anime_hand_blocking.py -- \
    --video inputs/handoff.mp4 --blend drafts/handoff.blend

For the direct cel render, choose fresh output paths and add:
    --finish --plate inputs/station.png --width 1536

24 fps. Frame numbers in Blender, the video and the board all start at zero.
Uses native meshes, keyed articulated finger poses, emission shaders and CPU Cycles.
"""
import argparse
from math import cos, sin, pi, radians, hypot
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy
from mathutils import Vector


def color(code):
    def linear(i):
        v = int(code[i:i+2], 16) / 255
        return v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4
    return (linear(0), linear(2), linear(4), 1)


def paint(code, shade=None, *, ink=False):
    mat = bpy.data.materials.new(code)
    mat.diffuse_color = color(code)
    graph = mat.node_tree
    graph.nodes.clear()
    def node(kind, x, y=0):
        obj = graph.nodes.new('ShaderNode' + kind)
        obj.location = x, y
        return obj
    wire = graph.links.new
    output = node('OutputMaterial', 650)
    emission = node('Emission', 150)
    emission.inputs[0].default_value = color(code)
    if shade:
        light = node('VectorMath', -500)
        light.operation = 'DOT_PRODUCT'
        light.inputs[1].default_value = (-.22, .86, .55)
        wire(node('NewGeometry', -750).outputs['Normal'], light.inputs[0])
        palette = node('ValToRGB', -230)
        ramp = palette.color_ramp
        ramp.interpolation = 'CONSTANT'
        ramp.elements[0].color = color(shade)
        ramp.elements[1].position = .06
        ramp.elements[1].color = color(code)
        wire(light.outputs['Value'], palette.inputs[0])
        wire(palette.outputs[0], emission.inputs[0])
    surface = emission.outputs[0]
    if ink:
        mix = node('MixShader', 390)
        wire(node('NewGeometry', 100, 300).outputs['Backfacing'], mix.inputs[0])
        wire(surface, mix.inputs[1])
        wire(node('BsdfTransparent', 100, -200).outputs[0], mix.inputs[2])
        surface = mix.outputs[0]
    wire(surface, output.inputs[0])
    return mat


def mesh(name, parent, material, verts, faces, stroke=None, stroke_width=2.7):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    data.materials.append(material)
    if stroke:
        data.materials.append(stroke)
        shell = obj.modifiers.new("Contour", 'SOLIDIFY')
        shell.thickness = -stroke_width
        shell.use_flip_normals = True
        shell.offset = -1
        shell.material_offset = 1
    return obj


def plate(name, parent, mat, xy, z):
    return mesh(name, parent, mat, [(x, -y, z) for x, y in xy], [tuple(range(len(xy)))])


def group(name, mirror=False):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    if mirror:
        obj.scale.x = -1
    return obj


def rounded(name, parent, mat, center, size, bevel):
    bpy.ops.mesh.primitive_cube_add(size=1)
    box = bpy.context.object
    box.name = name
    box.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    box.location = center
    box.parent = parent
    box.data.materials.append(mat)
    rim = box.modifiers.new('Round', 'BEVEL')
    rim.width = bevel
    rim.segments = 5


def tube(name, parent, mat, points, stroke=None, n=16, *, slant=0, stroke_width=2.7):
    # Points give each joint's centre, breadth and depth. Bridge the rings
    # continuously so the proximal and distal segments share skin at the bend.
    def verts(path):
        xyz = [Vector((x, -y, z)) for x, y, z, w, d in path]
        result = []
        for i, (_, _, _, w, d) in enumerate(path):
            axis = xyz[min(i+1, len(xyz)-1)] - xyz[max(0, i-1)]
            normal = axis.cross(Vector((0, 1, 0))).normalized()
            up = normal.cross(axis).normalized()
            for j in range(n):
                a = 2*pi*j/n
                vertex = xyz[i] + w*cos(a)*up + d*sin(a)*normal
                if slant:
                    vertex.x += slant*(vertex.y-xyz[i].y)
                result.append(vertex)
        return result
    rings = len(points)
    faces = []
    for i in range(rings-1):
        for j in range(n):
            a, b = i*n+j, i*n+(j+1)%n
            faces.append((a, b, b+n, a+n))
    faces.extend([tuple(reversed(range(n))), tuple(range((rings-1)*n, rings*n))])
    obj = mesh(name, parent, mat, verts(points), faces, stroke, stroke_width)
    for f in obj.data.polygons:
        f.use_smooth = True
    smooth = obj.modifiers.new("Skin", 'SUBSURF')
    smooth.levels = smooth.render_levels = 2
    obj.modifiers.move(len(obj.modifiers)-1, 0)
    return obj, verts


def ease(frame, a, b):
    t = min(1, max(0, (frame-a)/(b-a)))
    return t*t*(3-2*t)


def articulation(obj, pose, times):
    """Sample the same flexion arc for finger skin, nail and painted nail rim."""
    obj.shape_key_add(name='Start')
    for i in range(1, 5):
        key = obj.shape_key_add(name=f'Flex {i}/4')
        for point, co in zip(key.data, pose(i/4)):
            point.co = co
        for frame in range(times[0], times[1]+1):
            key.value = max(0, 1-abs(4*ease(frame, *times)-i))
            key.keyframe_insert(data_path='value', frame=frame)


def digit(parent, name, mat, line, base, radius, chain, times, *, fine=False, nail=None):
    """Three fixed-length segments with interpolated pitch and depth flexion."""
    def pose(t):
        x, y, z = base
        rings = [(x-35, y, z, radius*.8, radius*.7), (x, y, z, radius, radius)]
        for i, (length, a, b, c, d) in enumerate(chain):
            pitch, yaw = radians(a+t*(c-a)), radians(b+t*(d-b))
            step = (length*cos(pitch)*cos(yaw), length*sin(pitch)*cos(yaw), length*sin(yaw))
            r = radius*(1-(.151 if fine else .125)*i)
            if i == 2:
                tip = ((.38,.98),(.74,.87),(.93,.60),(1,.21)) if fine else ((.55,.97),(.88,.78),(1,.28))
                for s, f in tip:
                    rings.append((x+step[0]*s, y+step[1]*s, z+step[2]*s, r*f, r*f))
            x, y, z = (p+v for p, v in zip((x, y, z), step))
            if i != 2:
                rings.append((x, y, z, r, r))
                if fine and i == 0:
                    # Keep the proximal hinge distinct after subdivision.
                    rings.insert(-1, (x-step[0]*.18,y-step[1]*.18,z-step[2]*.18,r*.96,r*.96))
        return rings
    obj, verts = tube(name, parent, mat, pose(0), line, stroke_width=1.9 if fine else 2.7)
    articulation(obj, lambda t: verts(pose(t)), times)
    if nail:
        # Each curved nail follows the actual last phalanx, including the
        # foreshortening as the finger curls back underneath the rigid case.
        nail_materials, roll = nail
        for layer, (material, inset) in enumerate(zip(nail_materials, (0, .047, .09))):
            def enamel(t):
                rings = pose(t)
                p, q = rings[-5], rings[-1]
                start = Vector((p[0], -p[1], p[2]))
                axis = Vector((q[0], -q[1], q[2])) - start
                normal = axis.cross(Vector((0, 1, 0))).normalized()
                up = normal.cross(axis).normalized()
                result = []
                for i in range(9):
                    u = (i-4)/4
                    for j in range(9):
                        v = (j-4)/4
                        # Rounded cuticle, flatter free edge, narrow glint.
                        across = u*(.62-inset*1.6)
                        if layer == 2:
                            across = u*.28+.14
                            fraction = .78 + v*.026 - .037*u*u
                        else:
                            fraction = .56 + v*(.303-inset) * (1-.20*u**4)
                        angle = roll + across
                        # When seen end-on, the curved nail turns behind the pad.
                        turn = max(0,.73-normal.z)*.95
                        depth = radius*.698*(1.005-turn-.50*max(0,fraction-.44)**1.45) + .57*layer
                        result.append(start+axis*fraction+depth*(cos(angle)*normal+sin(angle)*up))
                return result
            faces = [(i,i+1,i+10,i+9) for i in range(72) if i%9<8]
            nail_obj = mesh(name+' nail',parent,material,enamel(0),faces)
            articulation(nail_obj, enamel, times)


def ink_stroke(parent, mat, z, width, *points):
    """Brush-shaped fold, tapering at both ends of a Bezier line."""
    curve = []
    for i in range(25):
        t = i/24
        p = [Vector(v) for v in points]
        while len(p) > 1:
            p = [a.lerp(b,t) for a,b in zip(p,p[1:])]
        curve.append(p[0])
    pairs = []
    for i, p in enumerate(curve):
        v = (curve[min(24,i+1)]-curve[max(0,i-1)]).normalized()
        w = Vector((-v.y,v.x))*width*.5*sin(pi*i/24)**.66
        pairs.extend([(p.x+w.x,-p.y-w.y,z),(p.x-w.x,-p.y+w.y,z)])
    mesh("Fold",parent,mat,pairs,[(i,i+1,i+3,i+2) for i in range(0,48,2)])


def detailed_hands():
    a, b = group('Station attendant'), group('Traveller', True)
    skin, palm = paint('ffdac5','e79f8c'), paint('ffcca7','da9073')
    line = paint('5c302f', ink=True)
    fabric_edge = paint('181936', ink=True)
    navy, shade = paint('3c3b67','272746'), paint('242440')
    tube('Uniform', a, navy, [(-869,-96,0,167,155),(-610,-63,0,165,168),
         (-492,-70,0,163,156),(-451,-56,0,147,152),(-336,-17,0,141,154),
         (-229,-3,0,151,155),(-86,22,0,160,154),(-50,24,0,163,151),
         (-37,25,0,156,147)], fabric_edge, slant=.32,stroke_width=2.1)
    tube('Linen', a, paint('fffbff','d8d4eb'), [(-81,16,0,132,117),
         (-26,15,0,134,123),(-4,17,0,129,121),(1,16,0,126,118)], fabric_edge,
         slant=.29,stroke_width=1.6)
    ink_stroke(a,shade,167,32,(-755,-192),(-574,-198),(-502,-155),(-360,-130))
    ink_stroke(a,shade,167,24,(-558,-185),(-478,-158),(-470,-144),(-399,-133))
    ink_stroke(a,shade,167,39,(-678,26),(-469,-12),(-414,-61),(-255,-83))
    ink_stroke(a,shade,167,14,(-435,-16),(-389,-70),(-344,-78))
    ink_stroke(a,shade,168,68,(-619,48),(-398,35),(-241,90),(-116,106))
    ink_stroke(a,paint('585480'),168,8,(-308,-140),(-199,-132),(-49,-112))
    ink_stroke(a,paint('aaa9c6'),146,1.8,(14,-92),(-26,16),(-37,117))
    button = paint('36355f','262645')
    for i in range(2):
        cx, cy = -153-i*55, 109-i*11
        rounded('Button edge',a,shade,(cx,-cy,152),(43,43,43),21)
        rounded('Button',a,button,(cx,-cy,159),(39,39,39),19)
        ink_stroke(a,paint('6b6393'),185,1.8,(cx-12,cy-11),(cx,cy-23),(cx+14,cy-8))

    tube('Back of hand', a, skin, [(-59,0,0,85,64),(6,-2,1,93,73),(66,-6,0,118,76),
         (137,-30,0,143,64),(171,-32,0,138,41),(200,-26,0,112,28),
         (222,-24,0,89,9)], line,stroke_width=1.9)
    nail = (paint('ca816d'),paint('ffd4bd'),paint('fff4d9'))
    # Segment specification: length, initial pitch and yaw, final pitch and yaw.
    digit(a,'Index',skin,line,(152,-137,6),36,
          [(121,9,-2,-6,10),(80,30,-4,11,4),(64,38,-5,24,-7)],(76,89),
          fine=True,nail=(nail,-.27))
    digit(a,'Middle',skin,line,(151,-68,8),41,
          [(129,15,-1,3,9),(86,22,-9,20,2),(67,32,-84,34,-14)],(77,91),
          fine=True,nail=(nail,-.28))
    digit(a,'Ring',skin,line,(145,8,0),39,
          [(121,12,-10,7,9),(75,11,-43,25,-8),(61,-8,-88,42,-19)],(79,93),
          fine=True,nail=(nail,-.27))
    digit(a,'Little',skin,line,(129,76,1),33,
          [(98,1,-7,8,6),(59,-6,-31,28,-8),(48,-23,-74,42,-23)],(80,94),
          fine=True,nail=(nail,-.27))
    digit(a,'Far thumb',skin,line,(59,-24,-42),40,
          [(84,-49,-39,-30,-31),(71,-36,-3,-11,-30),(68,-18,1,4,-28)],(75,88),fine=True)
    crease = paint('d98f78')
    ink_stroke(a,crease,101,1.5,(130,-117),(148,-125),(157,-123),(170,-121))
    ink_stroke(a,crease,101,1.3,(136,-52),(151,-57),(163,-56))
    # Far wrist, foreshortened and enclosed in a rolled linen cuff.
    tube('Traveller coat', b,paint('fff1d2','d9c498'),[(-682,165,0,151,136),
         (-184,63,0,140,132),(-14,12,0,131,130),(2,7,0,121,123)],line,
         slant=.19,stroke_width=2)
    ink_stroke(b,paint('bd976d'),146,2,(-13,-93),(-21,-35),(-27,62),(-43,117))
    ink_stroke(b,paint('e9d1a4'),147,22,(-125,64),(-81,56),(-34,91))
    tube('Palm',b,palm,[(-55,7,0,82,72),(0,1,0,86,77),(76,-8,-15,106,79),
         (166,-41,-43,130,61),(215,-63,-61,133,52),(247,-65,-68,118,41),
         (270,-56,-68,80,24)],line,stroke_width=1.9)
    for i,(label,yy,length) in enumerate((('Index',-149,113),('Middle',-84,114),
                                         ('Ring',-22,100),('Little',28,80))):
        digit(b,'Far '+label,palm,line,(185,yy,-65),36-i*1.75,
              [(length,-7+4*i,-22,-4+4*i,-5),(72,9,-20,30,-2),(51,32,-18,65,5)],
              (43+i*2,54+i*2),fine=True)
    digit(b,'Near thumb',palm,line,(80,1,27),48,
          [(111,-19,22,-34,7),(93,-18,10,-9,1),(96,-16,3,-15,-2)],(44,59),
          fine=True,nail=((paint('b96348'),paint('ffd4ae'),paint('fff8de')),.04))
    ink_stroke(b,paint('bb6950'),101,1.8,(134,-77),(149,-80),(163,-85))
    return a,b


def hands():
    line = paint('7b463a', ink=True)
    trim = paint('20203d', ink=True)
    a, b = group('Station attendant'), group('Traveller', True)
    skin = paint('ffdac3', 'e8a08d')
    palm = paint('ffcca3', 'db8f6f')
    navy = paint('42416f', '262746')
    tube('Navy sleeve', a, navy, [(-860,-132,0,154,156),(-420,-86,0,171,167),
         (-100,12,0,161,151),(-47,23,0,159,146),(-35,26,0,156,142)], trim)
    tube('Shirt cuff', a, paint('fff9ff','c7c4db'), [(-89,12,0,126,115),
         (-29,13,0,135,124),(-2,12,0,133,120),(3,11,0,130,118)], trim)
    buttons = paint('36345c','252542')
    for i in range(2):
        rounded('Button', a, buttons, (-127-i*55,-108+i*11,122),(42,42,42),20)
    tube('Hand', a, skin, [(-60,0,0,90,68),(0,0,0,97,75),(74,-5,0,117,78),
         (143,-24,0,149,72),(183,-27,0,149,49),(212,-24,0,122,26),
         (225,-26,0,88,9)], line)
    # The attendant shows the back of her hand. The thumb bears on the far face.
    digit(a,'Index',skin,line,(151,-136,6),36,
          [(130,10,-2,-7,8),(80,30,-4,10,6),(66,31,-4,24,-5)],(76,89))
    digit(a,'Middle',skin,line,(151,-61,8),41,
          [(135,14,-2,2,10),(91,24,-7,18,3),(69,26,-72,35,-11)],(77,90))
    digit(a,'Ring',skin,line,(145,15,0),38,
          [(123,12,-11,5,9),(80,18,-35,26,-5),(61,6,-80,40,-19)],(79,92))
    digit(a,'Little',skin,line,(131,78,-10),32,
          [(96,3,-8,9,6),(58,-8,-27,29,-8),(48,-23,-73,45,-23)],(80,93))
    digit(a,'Far thumb',skin,line,(59,-24,-42),40,
          [(81,-45,-34,-31,-33),(80,-38,0,-18,-25),(61,-29,4,-11,-24)],(75,87))
    tube('Cream sleeve',b,paint('fff0d4','d8c297'),[(-650,165,0,151,136),
         (-180,62,0,145,132),(-18,10,0,131,130),(0,9,0,123,124)], line)
    tube('Palm',b,palm,[(-54,5,0,85,75),(0,3,0,89,77),(91,-4,-15,113,81),
         (181,-48,-39,149,67),(235,-66,-47,130,58),(264,-56,-68,93,35)],line)
    for i, (label, yy, length) in enumerate((('Index',-145,108),('Middle',-84,113),
                                             ('Ring',-25,104),('Little',28,79))):
        digit(b,'Far '+label,palm,line,(185,yy,-64),34-i*1.8,
              [(length,-7+4*i,-22,-4+3*i,-5),(71,8,-20,30,-2),(52,31,-18,65,6)],
              (43+i*2,54+i*2))
    digit(b,'Near thumb',palm,line,(84,-6,23),47,
          [(109,-19,22,-32,8),(94,-19,10,-16,1),(87,-19,3,-12,0)],(44,59))
    return a, b


def station():
    # Orthographic scenery, with the vanishing point on the platform horizon.
    plate('Sky',None,paint('a6d4fd'),[(0,0),(1672,0),(1672,941),(0,941)],-1500)
    plate('Hills',None,paint('9ac9bc'),[(0,180),(644,394),(1440,168),(1672,157),
          (1672,532),(0,548)],-1400)
    plate('Ground',None,paint('dec2b5'),[(0,497),(1672,497),(1672,941),(0,941)],-1300)
    plate('Track',None,paint('b49792'),[(565,492),(1672,590),(1672,940),(1098,940)],-1200)
    for x in (1170,1520,2010,2900):
        plate('Rail',None,paint('927676'),[(565,492),(x,941),(x+78,941)],-1100)
    plate('Platform',None,paint('fee4d7'),[(0,485),(555,485),(840,941),(0,941)],-1000)
    plate('Strip',None,paint('ffd49c'),[(555,485),(940,941),(1060,941)],-900)
    for k in (0, 1):
        plate('Roof',None,paint('b89780'),([(0,0),(920,0),(577,432),(0,174)],
              [(1150,347),(1672,195),(1672,308),(1217,388)])[k],-800)
    column = paint('eacfc1')
    for x,w,t,h in ((168,55,0,941),(366,45,0,870),(468,26,185,692),(1255,15,350,539),
                    (1389,18,324,552),(1542,23,294,566)):
        plate('Pillar',None,column,[(x-w/2,t),(x+w/2,t),(x+w/2,h),(x-w/2,h)],-710)
    plate('Jacket',None,paint('323356'),[(0,0),(63,0),(118,549),(0,752)],-610)


def round_path(w, h, r):
    points = []
    for i, (x,y) in enumerate(((w-r,h-r),(-w+r,h-r),(-w+r,-h+r),(w-r,-h+r))):
        for j in range(13):
            angle = pi/2*(i+j/12)
            points.append((x+r*cos(angle),y+r*sin(angle)))
    return points


def leather_case():
    card = group('Rigid ticket case')
    path = round_path(262,185,26)
    count = len(path)
    verts = [(x,-y,z) for z in (-14,14) for x,y in path]
    faces = [(i,(i+1)%count,(i+1)%count+count,i+count) for i in range(count)]
    faces.extend([tuple(range(count)),tuple(reversed(range(count,2*count)))])
    mesh('Navy edge',card,paint('101934'),verts,faces)
    plate('Lower piping',card,paint('184184'),round_path(259,182,23),14.5)
    plate('Upper piping',card,paint('92ccff'),[(x,y-2) for x,y in round_path(258,179,22)],15)
    face = [(x+1,y-1) for x,y in round_path(255,176,20)]
    plate('Leather',card,paint('4a86ec'),face,16)
    # Clip the diagonal band to the rounded leather panel.
    strip = face
    for sign, limit in ((1,55),(-1,10)):
        out = []
        for p, q in zip(strip,strip[1:]+strip[:1]):
            d = sign*(p[0]+1.126*p[1])-limit
            e = sign*(q[0]+1.126*q[1])-limit
            if d <= 0:
                out.append(p)
            if (d < 0 < e) or (e < 0 < d):
                out.append(tuple(v + (w-v)*d/(d-e) for v,w in zip(p,q)))
        strip = out
    # The offset follows S02's lower-left to upper-right slope.
    plate('White diagonal',card,paint('cae2ff'),strip,17)
    ink_stroke(card,paint('a7d7ff'),17.5,2.5,(-236,-56),(-241,-164),(-237,-164),(-158,-163))
    thread = paint('142f65')
    seam = round_path(243,166,15)
    stitches = []
    quads = []
    for p,q in zip(seam,seam[1:]+seam[:1]):
        dx,dy = q[0]-p[0],q[1]-p[1]
        length = hypot(dx,dy)
        steps = max(1,round(length/18))
        for k in range(steps):
            start = len(stitches)
            quads.append(tuple(range(start,start+4)))
            gap = .105 if steps>1 else 0
            for t, side in ((gap,1),(1-gap,1),(1-gap,-1),(gap,-1)):
                u = (k+t)/steps
                stitches.append((p[0]+u*dx-side*dy/length,-p[1]-u*dy-side*dx/length,18))
    mesh('Seam',card,thread,stitches,quads)
    # Hand-painted contact shadows remain on the front face. The near thumb
    # approaches from the right and the index shadow lifts before withdrawal.
    shade = paint('305cab')
    thumb = plate('Thumb contact',card,shade,[(0,-14),(-54,-18),(-64,-15),(-64,-9),
          (-61,-1),(-55,6),(-41,15),(-29,21),(-12,26),(0,29)],0)
    thumb.location = (258,121,19)
    index = plate('Index contact',card,shade,[(-60,-38),(-18,-42),(21,-18),
          (64,11),(72,19),(68,24),(57,25),(42,17),(1,-8),(-58,-29)],0)
    index.location = (-150,-137,19)
    for f in range(124):
        touch = ease(f,46,50)
        leave = ease(f,77,85)
        thumb.scale.x = .001 + .999*touch
        thumb.location.y = 121+12*(1-ease(f,49,59))
        thumb.keyframe_insert(data_path='scale',frame=f)
        thumb.keyframe_insert(data_path='location',frame=f)
        index.scale = (1-.999*leave,1-.999*leave,1)
        index.location.y = -137 + 20*leave
        index.keyframe_insert(data_path='scale',frame=f)
        index.keyframe_insert(data_path='location',frame=f)
    return card


def background(path):
    image = bpy.data.images.load(str(path.resolve()))
    w,h = image.size
    if abs(w/h-16/9) > .03:
        raise ValueError('use a landscape 16:9 station background')
    image.pack()
    image.filepath = '//' + path.name
    mat = paint('ffffff')
    graph = mat.node_tree
    tex = graph.nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = -210,0
    graph.links.new(tex.outputs['Color'],graph.nodes['Emission'].inputs['Color'])
    back = plate('Empty platform',None,mat,[(0,0),(1672,0),(1672,940.5),(0,940.5)],-1500)
    uv = back.data.uv_layers.new()
    for loop, co in zip(uv.data,((0,1),(1,1),(1,0),(0,0))):
        loop.uv = co
    navy = paint('393965')
    plate('Jacket edge',None,paint('171935'),[(-20,-20),(49,-20),(69,102),(85,304),
          (77,423),(106,508),(99,558),(43,704),(-20,887)],-611)
    plate('Jacket',None,navy,[(-20,-20),(47,-20),(67,102),(83,304),
          (75,423),(104,508),(97,558),(41,704),(-20,887)],-610)
    dark = paint('242441')
    ink_stroke(None,dark,-609,53,(-20,-80),(67,119),(-7,270),(-28,362))
    ink_stroke(None,dark,-608,39,(-64,498),(64,373),(71,273))
    ink_stroke(None,dark,-608,17,(-15,493),(47,458),(95,507))


def animate(finish=False, backdrop=None):
    if backdrop:
        background(backdrop)
    else:
        station()
    if finish:
        a,b = detailed_hands()
        card = leather_case()
    else:
        a,b = hands()
        card = blocking_case()
    for f in range(124):
        reach = ease(f,17,46)
        carry = ease(f,91,114)
        # The card follows the giver until the receiver has closed the grip.
        # Once released, only the recipient and card follow the carrying arc.
        offer_x = 581 + 470*reach - 8*sin(pi*ease(f,0,20))
        offer_y = 480 - 22*sin(pi*reach) + 6*sin(pi*ease(f,47,84))
        if finish:
            # Settle the weight when the recipient takes up the load.
            offer_x += 6*sin(pi*ease(f,50,85))
            offer_y += 7*sin(pi*ease(f,56,90))
        x = offer_x + 982*carry
        y = offer_y - 41*sin(pi*carry) - 41*carry
        card.location = (x,-y,0)
        card.rotation_euler.z = .019 + .025*sin(pi*reach) - .06*carry
        relax = ease(f,77,94)
        withdraw = ease(f,89,120)
        a.location = (offer_x-457-140*withdraw, -offer_y-198+22*relax-17*withdraw, 56+53*relax)
        a.rotation_euler.z = .09*relax-.045*withdraw
        approach = ease(f,20,50)
        b.location = (x+550+1080*(1-approach),-y+44+31*sin(pi*approach),22)
        b.rotation_euler.z = -.12*(1-approach)-.06*carry
        if finish:
            release = sin(pi*ease(f,79,112))
            settle = sin(pi*ease(f,108,123))
            a.location.x -= 22*release + 7*settle
            a.location.y += 8*release + 10*withdraw - 4*settle
            a.rotation_euler.z += .041*release + .015*settle
            b.location.y -= 17*carry
        for obj in (a, b, card):
            for key in ('location','rotation_euler'):
                obj.keyframe_insert(data_path=key,frame=f)


def blocking_case():
    card = group('Rigid ticket case')
    rounded('Rim',card,paint('14244a'),(0,0,0),(526,372,30),14)
    rounded('Case',card,paint('4b88eb'),(0,0,2),(519,365,31),15)
    plate('Inset',card,paint('24457b'),[(-244,-168),(244,-168),(244,168),(-244,168)],18)
    plate('Front',card,paint('4b88eb'),[(-241,-165),(241,-165),(241,165),(-241,165)],19)
    plate('Stripe',card,paint('cfe5ff'),[(-200,177),(-141,177),(251,-176),(195,-176)],20)
    return card


def main():
    p = argparse.ArgumentParser(description=__doc__)
    if not bpy.app.background:
        p.error('run Blender with -b --factory-startup in a separate process')
    p.add_argument('--video', type=Path)
    p.add_argument('--blend', type=Path)
    p.add_argument('--width', type=int, default=512)
    p.add_argument('--plate', type=Path, help='16:9 empty platform, packed into the project')
    p.add_argument('--finish', action='store_true', help='add cel details and refine the weight transfer')
    args = p.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not args.video and not args.blend:
        p.error('choose --video or --blend or both')
    if args.width < 512 or args.width % 512:
        p.error('use a multiple of 512 for 16:9 dimensions divisible by 32')
    for target, suffix in ((args.video, '.mp4'), (args.blend, '.blend')):
        if target:
            if target.suffix.lower() != suffix:
                p.error(f'expected {suffix} output: {target}')
            if target.exists():
                p.error(f'output already exists: {target}')
            target.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.object.camera_add(location=(836,-470.25,4000))
    scene.camera = bpy.context.object
    cam = scene.camera.data
    cam.type = 'ORTHO'
    cam.ortho_scale = 1672
    cam.clip_end = 7000
    r = scene.render
    r.threads_mode = 'FIXED'
    r.threads = 4
    if args.finish:
        r.filter_size = .25
    r.fps = 24
    scene.frame_start,scene.frame_end = 0,123
    r.resolution_x, r.resolution_y = args.width*2,args.width*9//8
    r.resolution_percentage = 100
    scene.view_settings.view_transform = 'Standard'
    r.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.cycles.transparent_max_bounces = 12
    r.use_persistent_data = True
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.compression = 10
    animate(args.finish, args.plate)
    scene.frame_set(0)
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(args.blend.resolve()), compress=True)
    if args.video:
        with tempfile.TemporaryDirectory(prefix='handoff-') as root:
            r.filepath = str(Path(root)/'frame_')
            bpy.ops.render.render(animation=True)
            subprocess.run(['ffmpeg','-v','error','-n','-threads','4','-filter_threads','4',
                '-framerate','24','-start_number','0',
                '-i',str(Path(root)/'frame_%04d.png'),'-vf','scale=iw/2:ih/2:flags=lanczos',
                '-c:v','libx264','-threads','4','-pix_fmt','yuv420p','-crf','14','-movflags','+faststart',
                str(args.video.resolve())],check=True)


if __name__ == '__main__':
    main()
