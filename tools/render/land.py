import sys;sys.path.insert(0,".")
from common import *
W,H,SPP=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]);season,skyk=sys.argv[4].split('_')
s=reset(W,H,SPP);R=np.random.default_rng(7);random.seed(7)
P={'spring':dict(g=(.085,.17,.03),g2=(.13,.21,.045),leaf=[(.17,.29,.05),(.13,.25,.045)],dens=.75),
'summer':dict(g=(.075,.135,.028),g2=(.14,.17,.05),leaf=[(.07,.16,.027),(.095,.195,.035)],dens=1),
'autumn':dict(g=(.10,.12,.035),g2=(.17,.15,.055),leaf=[(.42,.17,.03),(.50,.27,.04),(.27,.09,.025)],dens=.62),
'winter':dict(g=(.105,.11,.045),g2=(.17,.145,.075),leaf=[],dens=0),
'snow':dict(g=(.80,.83,.88),g2=(.86,.88,.92),leaf=[],dens=0)}[season]
snow=season=='snow';sun=skyk=='sun'
haze=(.60,.72,.86) if sun else (.66,.70,.75)
def finish(m,sn=0,trans=None):
    t=m.node_tree;b=t.nodes['Principled BSDF'];o=[q for q in t.nodes if q.type=='OUTPUT_MATERIAL'][0];cur=b.outputs[0]
    if trans:
        tl=t.nodes.new('ShaderNodeBsdfTranslucent');tl.inputs[0].default_value=(*[min(1,c*1.7) for c in trans],1);mx=t.nodes.new('ShaderNodeMixShader');mx.inputs[0].default_value=.42;t.links.new(cur,mx.inputs[1]);t.links.new(tl.outputs[0],mx.inputs[2]);cur=mx.outputs[0]
    if sn:
        g=t.nodes.new('ShaderNodeNewGeometry');sp=t.nodes.new('ShaderNodeSeparateXYZ');t.links.new(g.outputs['Normal'],sp.inputs[0]);mr=t.nodes.new('ShaderNodeMapRange');mr.inputs[1].default_value=sn;mr.inputs[2].default_value=sn+.25;t.links.new(sp.outputs[2],mr.inputs[0]);w=t.nodes.new('ShaderNodeBsdfDiffuse');w.inputs[0].default_value=(.86,.89,.94,1);mx=t.nodes.new('ShaderNodeMixShader');t.links.new(mr.outputs[0],mx.inputs[0]);t.links.new(cur,mx.inputs[1]);t.links.new(w.outputs[0],mx.inputs[2]);cur=mx.outputs[0]
    cd=t.nodes.new('ShaderNodeCameraData');mr=t.nodes.new('ShaderNodeMapRange');mr.inputs[1].default_value=30;mr.inputs[2].default_value=1500;mr.inputs[4].default_value=.93 if sun else .97
    pw=t.nodes.new('ShaderNodeMath');pw.operation='POWER';pw.inputs[1].default_value=.55 if sun else .45
    t.links.new(cd.outputs['View Distance'],mr.inputs[0]);t.links.new(mr.outputs[0],pw.inputs[0]);e=t.nodes.new('ShaderNodeEmission');e.inputs[0].default_value=(*haze,1);e.inputs[1].default_value=.85;mx=t.nodes.new('ShaderNodeMixShader');t.links.new(pw.outputs[0],mx.inputs[0]);t.links.new(cur,mx.inputs[1]);t.links.new(e.outputs[0],mx.inputs[2]);t.links.new(mx.outputs[0],o.inputs[0])
    return m
def two(m,c2,scale):
    t=m.node_tree;b=t.nodes['Principled BSDF'];c1=tuple(b.inputs['Base Color'].default_value);n=t.nodes.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=6;g=t.nodes.new('ShaderNodeNewGeometry');t.links.new(g.outputs['Position'],n.inputs['Vector']);r=t.nodes.new('ShaderNodeValToRGB');r.color_ramp.elements[0].position=.36;r.color_ramp.elements[1].position=.64;r.color_ramp.elements[0].color=c1;r.color_ramp.elements[1].color=(*c2,1);t.links.new(n.outputs[0],r.inputs[0]);t.links.new(r.outputs[0],b.inputs['Base Color']);return m
ground=finish(two(mat('gr',P['g'],.95,0,(3 if snow else 9,.35 if snow else .6,.06),.1),P['g2'],.16))
def height(x,y):
    d=np.sqrt(x*x+y*y);far=np.clip((y-150)/520,0,1)
    return .5*np.sin(x*.045+1)*np.sin(y*.05)+far**1.3*(26+34*np.sin(x*.0042+.6)+15*np.sin(x*.0105+y*.004+2))+np.clip((y-60)/90,0,1)*1.5
xs=np.sign(np.linspace(-1,1,221))*np.abs(np.linspace(-1,1,221))**1.6*900;ys=3+np.linspace(0,1,220)**2.4*1250
gx,gy=np.meshgrid(xs,ys);gz=height(gx,gy);v=np.stack([gx,gy,gz],-1).reshape(-1,3);n=221
f=[(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i) for j in range(219) for i in range(n-1)]
mesh('ground',v,f,ground,True)
# Gras
if not snow:
    N=230000;y=7+38*R.random(N)**1.5;x=(R.random(N)*2-1)*(y*.62+2);z=height(x,y);a=R.random(N)*6.28;h=(.05+.07*R.random(N))*(1 if season!='winter' else .7);w=.006+.00045*y;lx=(R.random(N)-.5)*.09;ly=(R.random(N)-.5)*.09
    V=np.stack([np.stack([x-np.cos(a)*w,y-np.sin(a)*w,z],-1),np.stack([x+np.cos(a)*w,y+np.sin(a)*w,z],-1),np.stack([x+lx,y+ly,z+h],-1)],1).reshape(-1,3)
    me=bpy.data.meshes.new('grass');me.vertices.add(3*N);me.vertices.foreach_set('co',V.ravel());me.loops.add(3*N);me.loops.foreach_set('vertex_index',np.arange(3*N));me.polygons.add(N);me.polygons.foreach_set('loop_start',np.arange(N)*3);me.update(calc_edges=True)
    gm=finish(two(mat('blade',tuple(c*1.15 for c in P['g']),.6,0,None,.2),tuple(c*1.25 for c in P['g2']),.3),0,P['g2']);me.materials.append(gm);o=bpy.data.objects.new('grass',me);bpy.context.collection.objects.link(o)
def quads(C,D,U,mats,mi,name):
    N=len(C);V=np.stack([C-D,C+U*.55,C+D,C-U*.55],1).reshape(-1,3);return V
bark=finish(mat('bark',(.11,.085,.065),.95,0,(22,.8,.02),.1),.45 if snow else 0)
birch=finish(two(mat('birch',(.55,.53,.49),.8),(.08,.07,.06),7),.45 if snow else 0)
def addleaves(name,C,size,cols,trans=True,flat=0,sn=0):
    N=len(C);D=R.normal(size=(N,3));D/=np.linalg.norm(D,axis=1)[:,None];U=np.cross(D,R.normal(size=(N,3)));U/=np.linalg.norm(U,axis=1)[:,None]
    if flat:D[:,2]*=.3;U[:,2]*=.3
    sz=(size*(.7+.6*R.random(N)))[:,None];D*=sz;U*=sz
    V=np.stack([C-D,C+U*.55,C+D,C-U*.55],1).reshape(-1,3).astype('f4');me=bpy.data.meshes.new(name);me.vertices.add(4*N);me.vertices.foreach_set('co',V.ravel());me.loops.add(4*N);me.loops.foreach_set('vertex_index',np.arange(4*N));me.polygons.add(N);me.polygons.foreach_set('loop_start',np.arange(N)*4)
    for i,c in enumerate(cols):me.materials.append(finish(mat(f'{name}{i}',c,.5,0,None,.3),sn,c if trans else None))
    me.polygons.foreach_set('material_index',R.integers(0,len(cols),N).astype('i4'));me.update(calc_edges=True);return me
def deciduous(seed,Ht,spread,cols,leafn,bm):
    rr=random.Random(seed);V=[];F=[];tips=[]
    def tube(p,q,r0,r1):
        d=(q-p).to_track_quat('Z','Y').to_matrix();k=7 if r0>.05 else 4;b=len(V)
        for c,r in((p,r0),(q,r1)):
            for j in range(k):V.append(c+d@Vector((r*math.cos(j*6.283/k),r*math.sin(j*6.283/k),0)))
        F.extend((b+j,b+(j+1)%k,b+k+(j+1)%k,b+k+j) for j in range(k))
    def grow(p,d,L,r,lev):
        n=5 if lev<2 else 3
        for i in range(n):
            d=(d+Vector((rr.gauss(0,.11),rr.gauss(0,.11),rr.gauss(.03,.07)+(.05 if lev else 0)))).normalized();q=p+d*L/n;r1=r*(1-.45/n*(1.2 if lev==0 else 1));tube(p,q,r,r1);p,r=q,r1
            if lev>=3:tips.append(tuple(p))
            if lev<5 and (lev>0 or i>=2):
                for _ in range(2 if lev<3 else 1):
                    ax=Vector((rr.gauss(0,1),rr.gauss(0,1),rr.gauss(.15,.5))).normalized();dd=(d*.55+ax*spread).normalized();grow(p,dd,L*rr.uniform(.5,.72),r*rr.uniform(.45,.62),lev+1)
        if lev<5:grow(p,(d+Vector((rr.gauss(0,.3),rr.gauss(0,.3),.1))).normalized(),L*.68,r*.85,lev+1)
    grow(Vector((0,0,-.2)),Vector((0,0,1)),Ht*.42,Ht*.021,0)
    a=mesh('tree',V,F,bm,True);bpy.context.collection.objects.unlink(a);out=[a.data]
    if leafn:
        T=np.array(tips);idx=R.integers(0,len(T),leafn);C=T[idx]+R.normal(size=(leafn,3))*.17;out.append(addleaves('leaves'+str(seed),C,.085,cols))
    return out
def conifer(seed,Ht):
    rr=random.Random(seed);C=[];V=[];k=7
    for z,r in((-.3,Ht*.014),(Ht,.01)):V+=[(r*math.cos(j*6.283/k),r*math.sin(j*6.283/k),z) for j in range(k)]
    a=mesh('ct',V,[(j,(j+1)%k,k+(j+1)%k,k+j) for j in range(k)],bark);bpy.context.collection.objects.unlink(a)
    z=Ht*.1
    while z<Ht*.99:
        L=(Ht-z)*.27*rr.uniform(.85,1.1)+.12;m=max(5,int(9*(1-z/Ht)+4));o=rr.random()*6
        for j in range(m):
            az=o+j*6.283/m+rr.gauss(0,.12)
            n=int(L*26)+5
            for i in range(n):
                q=i/n;w=.17*(1-q)*L+.04;C.append((math.cos(az)*q*L+rr.gauss(0,w*.7),math.sin(az)*q*L+rr.gauss(0,w*.7),z-.28*q*L-.05*rr.random()+rr.gauss(0,.09)))
        z+=Ht*.017+.03
    return [a.data,addleaves('ndl'+str(seed),np.array(C),.13,[(.022,.05,.026),(.03,.064,.03)],False,1,.30 if snow else 0)]
L=P['leaf'];d=P['dens']
A=[deciduous(1,10,.85,L[:1] if season=='autumn' else L,int(46000*d),bark),deciduous(5,9,.8,L[1:] if season=='autumn' else L,int(42000*d),bark),deciduous(9,8,.62,([(.62,.42,.44),(.70,.56,.57)] if season=='spring' else L[1:2] or L),int(34000*d),birch)]
B=[conifer(3,11),conifer(8,9)]
def put(kind,x,y,sc,rot):
    for me in kind:
        o=bpy.data.objects.new('i',me);o.location=(x,y,float(height(np.array(x),np.array(y))));o.scale=(sc,sc,sc*random.uniform(.93,1.08));o.rotation_euler[2]=rot;bpy.context.collection.objects.link(o)
for k,x,y,sc in[(A[0],-10.5,27,1.05),(A[2],-4.2,33,.85),(A[1],11.5,30,1.1),(A[2],17,44,.95),(A[0],5.5,56,1.0),(A[1],-20,46,1.1),(B[0],-15,52,1.0),(B[1],21,58,1.1)]:put(k,x,y,sc,random.random()*6)
for i in range(520):
    y=random.uniform(78,170);x=random.uniform(-1,1)*(y*.75+10);put(random.choice(A[:2]+B+B if random.random()<.6 else A),x,y,random.uniform(.75,1.25),random.random()*6)
for i in range(3000):
    y=random.uniform(200,800);x=random.uniform(-1,1)*(y*.7)
    if math.sin(x*.012+y*.009)+math.sin(x*.027-y*.015)>-.25:put(random.choice(B+A[:1]),x,y,random.uniform(1,1.6),random.random()*6)
if season=='autumn':
    N=9000;c=np.array([(-10.5,27),(-4.2,33),(11.5,30)])[R.integers(0,3,N)];x=c[:,0]+R.normal(size=N)*3.2;y=c[:,1]+R.normal(size=N)*3.6-1;me=addleaves('fall',np.stack([x,y,height(x,y)+.06],-1),.075,L,False,1);o=bpy.data.objects.new('fall',me);bpy.context.collection.objects.link(o)
cam=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',cam);bpy.context.collection.objects.link(co);s.camera=co;co.location=(0,0,4.6);co.rotation_euler=(math.radians(91.2),0,0);cam.lens=36;cam.clip_end=4000
cam.dof.use_dof=True;cam.dof.focus_distance=34;cam.dof.aperture_fstop=1.0
if sun:
    low=season in('winter','snow','autumn')
    bg(s,(.42,.60,.95),1.05);light('SUN',(0,0,0),(math.radians(62 if low else 47),0,math.radians(-52)),6.6,(1,.88,.72) if low else (1,.94,.84),None,math.radians(.6))
else:bg(s,(.80,.88,1),1.25 if not snow else 1.15)
s.render.filepath=f'out/{season}_{skyk}.png';bpy.ops.render.render(write_still=True)
