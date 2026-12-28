import bpy, math, random, numpy as np
from mathutils import Vector, Matrix
def reset(w,h,spp):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;s.render.engine='CYCLES';c=s.cycles;c.device='CPU';c.samples=spp;c.use_denoising=True
    try:c.denoiser='OPENIMAGEDENOISE'
    except Exception as e:print(e)
    c.max_bounces=6;c.transparent_max_bounces=24;c.use_adaptive_sampling=True;c.adaptive_threshold=.03
    s.render.film_transparent=True;s.render.resolution_x=w;s.render.resolution_y=h;s.render.resolution_percentage=100
    s.render.use_persistent_data=True
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
    s.world=bpy.data.worlds.new('w');s.world.use_nodes=True
    return s
def bg(s,col,st):
    n=s.world.node_tree.nodes;b=n.get('Background') or n.new('ShaderNodeBackground');b.inputs[0].default_value=(*col,1);b.inputs[1].default_value=st
    o=n.get('World Output') or n.new('ShaderNodeOutputWorld');s.world.node_tree.links.new(b.outputs[0],o.inputs[0])
def mat(name,col,rough=.5,metal=0,bump=None,spec=.5,sub=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;t=m.node_tree;b=t.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*col,1);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal;b.inputs['Specular IOR Level'].default_value=spec
    if bump:
        n=t.nodes.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=bump[0];n.inputs['Detail'].default_value=8
        u=t.nodes.new('ShaderNodeBump');u.inputs['Strength'].default_value=bump[1];u.inputs['Distance'].default_value=bump[2]
        g=t.nodes.new('ShaderNodeNewGeometry');t.links.new(g.outputs['Position'],n.inputs['Vector'])
        t.links.new(n.outputs[0],u.inputs['Height']);t.links.new(u.outputs[0],b.inputs['Normal'])
    return m
def mesh(name,v,f,m,smooth=False):
    me=bpy.data.meshes.new(name);me.from_pydata([tuple(map(float,x)) for x in v],[],[tuple(map(int,x)) for x in f]);me.update()
    if m:me.materials.append(m)
    if smooth:me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o);return o
def box(name,a,b,m,bev=.004,parent=None):
    x0,y0,z0=a;x1,y1,z1=b
    v=[(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
    o=mesh(name,v,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
    if bev:
        d=o.modifiers.new('b','BEVEL');d.width=bev;d.segments=3;o.data.polygons.foreach_set('use_smooth',[True]*6)
        w=o.modifiers.new('n','WEIGHTED_NORMAL')
    if parent:o.parent=parent
    return o
def light(kind,loc,rot,energy,col=(1,1,1),size=None,ang=None):
    l=bpy.data.lights.new('l',kind);l.energy=energy;l.color=col
    if size:l.shape='RECTANGLE';l.size,l.size_y=size
    if ang is not None:l.angle=ang
    o=bpy.data.objects.new('l',l);o.location=loc;o.rotation_euler=rot;bpy.context.collection.objects.link(o);return o
