import sys;sys.path.insert(0,".")
from common import *
W,H,SPP=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]);only=sys.argv[4:] 
s=reset(W,H,SPP);random.seed(4)
wall=mat('wall',(.74,.735,.715),.92,0,(55,.22,.004));rev=mat('rev',(.84,.85,.86),.85,0,(55,.12,.003));pvc=mat('pvc',(.90,.905,.91),.3);sillm=mat('sill',(.80,.80,.79),.22)
steel=mat('steel',(.62,.63,.65),.28,1);radm=mat('rad',(.86,.865,.87),.32);gask=mat('g',(.03,.03,.035),.6)
X,Z0,Z1,T=1.06,.95,2.42,.32
box('wl',(-4,0,-1),(-X,T,4),wall,0);box('wr',(X,0,-1),(4,T,4),wall,0);box('wb',(-X,0,-1),(X,T,Z0),wall,0);box('wt',(-X,0,Z1),(X,T,4),wall,0)
# Laibung
box('ll',(-X,.0,Z0),(-X+.004,.2,Z1),rev,0);box('lr',(X-.004,0,Z0),(X,.2,Z1),rev,0);box('lt',(-X,0,Z1-.004),(X,.2,Z1),rev,0)
box('sill',(-X-.06,-.13,Z0-.03),(X+.06,.2,Z0+.002),sillm,.008)
F=.055 # Blendrahmen
y0,y1=.19,.26
box('f1',(-X,y0,Z0),(-X+F,y1,Z1),pvc);box('f2',(X-F,y0,Z0),(X,y1,Z1),pvc);box('f3',(-X+F,y0+.001,Z1-F),(X-F,y1,Z1),pvc,.002);box('f4',(-X+F,y0+.001,Z0),(X-F,y1,Z0+F),pvc,.002)
box('osill',(-X-.05,.26,Z0-.02),(X+.05,.50,Z0+.0),steel,.004)
g=bpy.data.materials.new('glass');g.use_nodes=True;t=g.node_tree;t.nodes.clear();o=t.nodes.new('ShaderNodeOutputMaterial');mx=t.nodes.new('ShaderNodeMixShader');tr=t.nodes.new('ShaderNodeBsdfTransparent');tr.inputs[0].default_value=(.965,.98,.975,1);gl=t.nodes.new('ShaderNodeBsdfGlossy');gl.inputs['Roughness'].default_value=.02;fr=t.nodes.new('ShaderNodeFresnel');fr.inputs[0].default_value=1.5
t.links.new(fr.outputs[0],mx.inputs[0]);t.links.new(tr.outputs[0],mx.inputs[1]);t.links.new(gl.outputs[0],mx.inputs[2]);t.links.new(mx.outputs[0],o.inputs[0])
hinge={}
for sgn in(-1,1):
    e=bpy.data.objects.new('h',None);bpy.context.collection.objects.link(e);e.location=(sgn*(X-F+.012),.165,0);hinge[sgn]=e
    w=X-F+.012-.002;a,b=(0,w) if sgn<0 else(-w,0);z0,z1=Z0+F-.014,Z1-F+.014;S=.078
    d0,d1=-.0,.062
    box('s',(a,d0,z0),(a+S,d1,z1),pvc,.007,e);box('s',(b-S,d0,z0),(b,d1,z1),pvc,.007,e);box('s',(a+S,d0+.001,z0),(b-S,d1,z0+S),pvc,.007,e);box('s',(a+S,d0+.001,z1-S),(b-S,d1,z1),pvc,.007,e)
    for q in((a+S-.002,z0+S-.002,a+S+.005,z1-S+.002),(b-S-.005,z0+S-.002,b-S+.002,z1-S+.002),(a+S,z0+S-.002,b-S,z0+S+.005),(a+S,z1-S-.005,b-S,z1-S+.002)):box('gk',(q[0],.022,q[1]),(q[2],.04,q[3]),gask,0,e)
    p=mesh('glass',[(a+S,.03,z0+S),(b-S,.03,z0+S),(b-S,.03,z1-S),(a+S,.03,z1-S)],[(0,1,2,3)],g);p.parent=e
    if sgn>0:
        hx=a+S*.5;hz=1.62
        box('ro',(hx-.015,-.010,hz-.035),(hx+.015,.0,hz+.035),steel,.005,e);box('nk',(hx-.009,-.045,hz-.009),(hx+.009,0,hz+.009),steel,.004,e);box('hd',(hx-.011,-.056,hz-.125),(hx+.011,-.038,hz+.012),steel,.007,e)
# Heizkörper
rz0,rz1=.30,.83;rx=.80
v=[];f=[];n=260
for i in range(n+1):
    x=-rx+2*rx*i/n;y=-.105-.007*(math.sin(i/n*math.pi*2*26)**2>.35)
    v+=[(x,y,rz0),(x,y,rz1)]
f=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(n)]
mesh('radf',v,f,radm);box('radb',(-rx,-.10,rz0),(rx,-.035,rz1-.004),radm,.004);box('radt',(-rx,-.108,rz1-.006),(rx,-.03,rz1+.004),radm,.003)
for i in range(38):box('gr',(-rx+.03+i*.041,-.098,rz1+.003),(-rx+.052+i*.041,-.042,rz1+.0055),gask,0)
def cyl(p,q,r,m,k=28):
    p,q=Vector(p),Vector(q);d=(q-p).to_track_quat('Z','Y').to_matrix();L=(q-p).length;v=[];f=[]
    for z in(0,L):
        for j in range(k):v.append(p+d@Vector((r*math.cos(j*2*math.pi/k),r*math.sin(j*2*math.pi/k),z)))
    f=[(j,(j+1)%k,k+(j+1)%k,k+j) for j in range(k)]+[tuple(range(k))[::-1],tuple(range(k,2*k))]
    o=mesh('c',v,f,m);o.modifiers.new('b','BEVEL').width=.004;return o
cyl((rx,-.07,.76),(rx+.05,-.07,.76),.014,steel);cyl((rx+.05,-.07,.76),(rx+.13,-.07,.76),.026,radm)
# Vorhänge aus Leinen
lin=mat('lin',(.70,.70,.68),.95,0,(420,.25,.002));t=lin.node_tree;pb=t.nodes['Principled BSDF'];tl=t.nodes.new('ShaderNodeBsdfTranslucent');tl.inputs[0].default_value=(.78,.77,.73,1);m2=t.nodes.new('ShaderNodeMixShader');m2.inputs[0].default_value=.35;ou=[q for q in t.nodes if q.type=='OUTPUT_MATERIAL'][0];t.links.new(pb.outputs[0],m2.inputs[1]);t.links.new(tl.outputs[0],m2.inputs[2]);t.links.new(m2.outputs[0],ou.inputs[0])
for sg in(-1,1):
    nu,nv=220,40;v=[];f=[];ph=random.random()*6
    for j in range(nv+1):
        z=2.60-2.66*j/nv;k=j/nv
        for i in range(nu+1):
            u=i/nu;x=sg*(1.20+.40*u+.012*math.sin(5*k+u*3))
            y=-.15+.036*math.sin(u*2*math.pi*6.5+ph+.5*math.sin(k*3))*(.75+.4*k)+.012*math.sin(u*2*math.pi*13+k*4)
            v.append((x,y,z))
    f=[(j*(nu+1)+i,j*(nu+1)+i+1,(j+1)*(nu+1)+i+1,(j+1)*(nu+1)+i) for j in range(nv) for i in range(nu)]
    mesh('cur',v,f,lin,True)
cyl((-1.75,-.15,2.612),(1.75,-.15,2.612),.013,steel)
# Pflanze (Gummibaum) auf Hocker
wood=mat('wood',(.42,.27,.16),.5,0,(14,.2,.002));pot=mat('pot',(.80,.79,.76),.6,0,(40,.1,.002));leafm=mat('leaf',(.045,.16,.045),.3,0,(18,.12,.003),.6);stem=mat('stem',(.10,.09,.05),.7);soil=mat('soil',(.03,.02,.015),1)
px,py=-1.50,-.62
cyl((px,py,.52),(px,py,.555),.19,wood,48)
k=48;v=[];f=[];prof=[(.105,.555),(.135,.70),(.142,.79),(.148,.80),(.148,.825),(.134,.825),(.130,.79)]
for r,z in prof:
    for j in range(k):v.append((px+r*math.cos(j*2*math.pi/k),py+r*math.sin(j*2*math.pi/k),z))
f=[(a*k+j,a*k+(j+1)%k,(a+1)*k+(j+1)%k,(a+1)*k+j) for a in range(len(prof)-1) for j in range(k)]
mesh('pot',v,f,pot,True);cyl((px,py,.77),(px,py,.795),.132,soil,48)
def leaf(base,az,el,L,wd,droop):
    nu,nv=14,6;v=[];d=Vector((math.cos(az),math.sin(az),0));sd=Vector((-math.sin(az),math.cos(az),0));p=Vector(base);e=el
    for i in range(nu+1):
        q=i/nu;w=wd*(math.sin(math.pi*min(1,q**.8))**.75)*(1-.25*q)
        up=Vector((-math.cos(az)*math.sin(e),-math.sin(az)*math.sin(e),math.cos(e)))
        for j in range(-nv,nv+1):
            c=j/nv;v.append(p+sd*c*w+up*(abs(c)**1.3*w*.32+.004*math.sin(q*22)*abs(c)))
        p=p+(d*math.cos(e)+Vector((0,0,math.sin(e))))*L/nu;e-=droop/nu
    r=2*nv+1;mesh('leaf',v,[(i*r+j,i*r+j+1,(i+1)*r+j+1,(i+1)*r+j) for i in range(nu) for j in range(r-1)],leafm,True)
for b,(bx,by,h) in enumerate([(.02,0,1.02),(-.04,.03,.78),(.05,-.04,.60)]):
    pts=[Vector((px+bx*(1+2.4*q),py+by*(1+2.4*q),.79+h*q)) for q in np.linspace(0,1,8)]
    for a,c in zip(pts,pts[1:]):cyl(a,c+(c-a)*.05,.008-.003*b/2,stem,10)
    m=int(h*17)
    for i in range(m):
        q=.18+.82*i/(m-1);p=pts[0].lerp(pts[-1],q);az=i*2.4+b
        leaf(p,az,.35+.75*q,random.uniform(.19,.27)*(1.05-.35*q),random.uniform(.055,.075),random.uniform(.7,1.3))
# Kamera und Licht
cam=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',cam);bpy.context.collection.objects.link(co);s.camera=co
co.location=(.42,-4.9,1.62);co.rotation_euler=(math.radians(90),0,0);cam.sensor_width=36;cam.lens=36*4.9/3.75;cam.shift_x=-.112;cam.shift_y=-.008
bg(s,(.86,.90,1),.42)
light('AREA',(0,1.5,2.2),(math.radians(-100),0,0),150,(.92,.96,1),(3.4,2.4))
light('AREA',(1.6,-3.2,2.9),(math.radians(38),math.radians(16),0),92,(1,.955,.89),(2.4,1.6))
light('AREA',(-2.8,-2.6,2.5),(math.radians(55),math.radians(-38),0),34,(1,.97,.93),(1.4,1.4))
jobs=[(f'b{i:02d}',a,a) for i,a in enumerate(np.linspace(0,74,10))]+[(f'r{i:02d}',0,a) for i,a in enumerate(np.linspace(0,30,6)) if i]
for n,l,r in jobs:
    if only and n not in only:continue
    hinge[-1].rotation_euler[2]=-math.radians(l);hinge[1].rotation_euler[2]=math.radians(r)
    s.render.filepath=f'out/{n}.png';bpy.ops.render.render(write_still=True)
