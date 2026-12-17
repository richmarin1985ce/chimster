"""Original concept-led Roman-salvage prototype meshes in fictional mesh units.

No game meshes, skeletons, textures or other extracted assets are used.
The weapon outline and outfit layers are hand-authored interpretations of the reference.
"""
from math import cos,sin,pi,sqrt
from .flora import Mesh,unit,cross
from .asset_forge import Session
from .asset_rig import Rig
from .asset_recipe import create

COLORS={"steel":(.39,.41,.42,1),"blade_edge":(.72,.69,.59,1),"bronze":(.52,.35,.17,1),
        "bronze_trim":(.78,.57,.28,1),"red_cloth":(.38,.10,.09,1),"charcoal":(.14,.15,.15,1),
        "leather":(.22,.14,.09,1),"guard_skin":(.60,.54,.46,1),"olive":(.26,.28,.15,1)}
NAMES=("Aquila Blade","Roadwarden Maul","Ash Guard","Dust Centurion")
POSE={"upper_arm_R":-28,"forearm_R":-40,"upper_arm_L":20,"forearm_L":30,
      "thigh_R":12,"shin_R":-18,"thigh_L":-10,"shin_L":15,"chest":5}

class Builder:
    def __init__(self):self.mesh=Mesh();self.weights=[]
    def add(self,points,uv,faces,group,rows):
        # Mesh.add auto-fills default colors if a channel is already present.
        base=len(self.mesh.vertices)
        self.mesh.add(points,uv,faces,group)
        if not base:self.mesh.colors=[COLORS[group]]*len(points)
        else:self.mesh.colors[base:]=[COLORS[group]]*len(points)
        self.weights.extend(rows)
    def merge(self,m,weight,offset=(0,0,0)):
        for t,g in m.faces:
            self.add([tuple(m.vertices[i][k]+offset[k] for k in range(3)) for i in t],
                     [m.uv[i] for i in t],[(0,1,2)],g,[weight]*3)
    def box(self,center,size,g,w,yaw=0):
        m=create({"schema":1,"parts":[{"shape":"box","center":list(center),"size":list(size),"material":g,"yaw":yaw}]}).mesh
        self.merge(m,w)
    def loft(self,rings,g,axis=(0,0,1),sides=12):
        # All rings share a fixed radial frame; watertight caps and UV seam.
        a=unit(axis);u=unit(cross((0,1,0),a));v=cross(a,u)
        verts=[];uv=[];rows=[];faces=[]
        for j,(center,rx,ry,w) in enumerate(rings):
            for i in range(sides+1):
                th=2*pi*i/sides
                verts.append(tuple(center[k]+rx*cos(th)*u[k]+ry*sin(th)*v[k] for k in range(3)))
                uv.append((i/sides,j/(len(rings)-1)));rows.append(w)
        n=sides+1
        for j in range(len(rings)-1):
            for i in range(sides):
                x=j*n+i;y=x+n
                faces.extend(((x,x+1,y),(x+1,y+1,y)))
        for j,reverse in ((0,True),(len(rings)-1,False)):
            center,_,_,w=rings[j];idx=len(verts);verts.append(center);uv.append((.5,.5));rows.append(w)
            for i in range(sides):
                b,c=j*n+i,j*n+i+1;faces.append((idx,c,b) if reverse else (idx,b,c))
        self.add(verts,uv,faces,g,rows)
    def ellipsoid(self,center,size,g,w):
        x,y,z=center;rx,ry,rz=size
        self.loft([((x,y,z+rz*q),rx*f,ry*f,w) for q,f in [(-1,.12),(-.8,.6),(-.4,.92),(0,1),(.4,.92),(.8,.6),(1,.12)]],g)
    def rod(self,a,b,r,g,w,sides=10,r2=None):
        self.loft([(a,r,r,w),(b,r if r2 is None else r2,r if r2 is None else r2,w)],g,
                  tuple(b[k]-a[k] for k in range(3)),sides)

def weapon(name):
    if name not in NAMES[:2]:raise ValueError("Unknown weapon")
    b=Builder();w=((0,1.),)
    if name==NAMES[0]:
        # Faceted leaf-shaped ceremonial silhouette, raised center ridge.
        b.loft([((0,0,z),rx,ry,w) for z,rx,ry in [(0,.026,.023),(.04,.06,.028),(.14,.095,.024),(.30,.12,.019),(.47,.081,.013),(.64,.008,.005)]],"steel",sides=8)
        b.loft([((0,0,z),rx,ry,w) for z,rx,ry in [(-.02,.12,.024),(.035,.085,.027),(.065,.055,.026)]],"bronze_trim",sides=8)
        b.rod((0,0,-.25),(0,0,-.025),.036,"red_cloth",w)
        for i in range(5):
            z=-.235+i*.04;b.rod((0,0,z),(0,0,z+.009),.039,"leather",w)
        b.loft([((0,0,z),r,r,w) for z,r in [(-.34,.008),(-.30,.067),(-.245,.036)]],"bronze",sides=6)
    else:
        b.rod((0,0,-.40),(0,0,.24),.034,"olive",w)
        for i in range(8):
            z=-.34+i*.059;b.rod((0,0,z),(0,0,z+.009),.039,"leather",w)
        for z in (-.42,.10,.20):b.rod((0,0,z),(0,0,z+.032),.057,"bronze_trim",w,sides=8)
        b.loft([((0,0,z),x,y,w) for z,x,y in [(.19,.12,.09),(.24,.22,.13),(.35,.23,.14),(.43,.13,.10)]],"steel",sides=6)
        for x in (-.10,.10):
            b.box((x,.115,.31),(.046,.04,.23),"bronze",w)
            b.ellipsoid((x,.15,.31),(.024,.018,.024),"bronze_trim",w)
    session=Session(b.mesh)
    for group in session.groups():
        session.bind(group,"textures/chimster/legion_study/"+group+".dds")
    return session

def npc(name,held=None):
    if name not in NAMES[2:] or (held is not None and held not in NAMES[:2]):raise ValueError("Unknown outfit or weapon")
    b=Builder();bones=[]
    def bone(n,p,xyz):
        i=len(bones);bones.append({"name":n,"parent":p,"pivot":list(xyz)});return i
    def w(i):return ((i,1.),)
    def mix(i,j):return ((i,.5),(j,.5))
    root=bone("root",-1,(0,0,0));hip=bone("pelvis",root,(0,0,.94))
    chest=bone("chest",hip,(0,0,1.25));neck=bone("head",chest,(0,0,1.58))
    b.loft([((0,0,z),rx,ry,row) for z,rx,ry,row in [(.88,.16,.11,w(hip)),(1.04,.18,.12,w(hip)),(1.25,.19,.13,mix(hip,chest)),(1.49,.25,.13,w(chest)),(1.56,.13,.09,w(chest))]],"red_cloth" if name==NAMES[2] else "charcoal")
    b.rod((0,0,1.52),(0,0,1.66),.071,"guard_skin",w(neck))
    b.ellipsoid((0,0,1.74),(.108,.102,.153),"guard_skin",w(neck))
    # Layered torso, belt, and asymmetric tabard, distinct to each original concept.
    if name==NAMES[2]:
        for z,rx in [(1.21,.201),(1.29,.215),(1.37,.23),(1.45,.252)]:
            b.loft([((0,0,z),rx,.148,w(chest)),((0,0,z+.059),rx+.006,.152,w(chest))],"bronze")
            b.loft([((0,0,z+.055),rx+.01,.155,w(chest)),((0,0,z+.068),rx+.01,.155,w(chest))],"bronze_trim")
        for i in range(7):
            a=2*pi*i/7
            center=(.18*cos(a),.124*sin(a),.87)
            b.box(center,(.087,.04,.32),"bronze",w(hip),(a*180/pi+90)%360)
    else:
        for i in range(5):
            b.box((-.12+i*.055,.145,1.49-i*.055),(.10,.038,.093),"red_cloth",w(chest),-10)
        b.box((.13,.13,.94),(.10,.04,.43),"red_cloth",w(hip),-12)
    b.loft([((0,0,.99),.194,.14,w(hip)),((0,0,1.06),.194,.14,w(hip))],"leather")
    b.box((0,.15,1.025),(.11,.04,.064),"bronze_trim",w(hip))
    for label,sign in (("L",-1),("R",1)):
        shoulder=(sign*.24,0,1.48);elbow=(sign*.37,0,1.23);hand=(sign*.45,0,1.02)
        arm=bone("upper_arm_"+label,chest,shoulder)
        fore=bone("forearm_"+label,arm,elbow);fist=bone("hand_"+label,fore,hand)
        # Continuous weighted upper/forearm skin. The elbow ring blends both joints.
        b.loft([(shoulder,.074,.079,w(arm)),((sign*.31,0,1.36),.068,.063,w(arm)),
                (elbow,.052,.054,mix(arm,fore)),((sign*.41,0,1.13),.056,.052,w(fore)),(hand,.041,.043,w(fore))],
               "guard_skin",axis=(sign*.42,0,-.9))
        b.ellipsoid((sign*.46,0,.98),(.045,.043,.075),"guard_skin",w(fist))
        if name==NAMES[2] or label=="L":
            for j in range(3):
                b.ellipsoid((sign*(.246+j*.027),0,1.49-j*.041),(.098,.108,.045),"bronze",w(arm))
        b.loft([((sign*.39,0,1.205),.061,.059,w(fore)),((sign*.44,0,1.065),.049,.053,w(fore))],
               "bronze" if name==NAMES[2] else "leather",axis=(sign*.42,0,-.9))
        thigh_center=(sign*.10,0,.92);knee=(sign*.13,0,.50);ankle=(sign*.14,0,.15)
        thigh=bone("thigh_"+label,hip,thigh_center);shin=bone("shin_"+label,thigh,knee)
        foot=bone("foot_"+label,shin,ankle)
        b.loft([(thigh_center,.089,.092,w(thigh)),((sign*.115,0,.71),.082,.083,w(thigh)),
                (knee,.060,.064,mix(thigh,shin)),((sign*.14,0,.33),.071,.069,w(shin)),
                (ankle,.049,.05,w(shin))],"guard_skin" if name==NAMES[2] else "charcoal",axis=(sign*.04,0,-1))
        b.box((sign*.14,.022,.085),(.14,.25,.16),"leather",w(foot))
        b.loft([((sign*.14,0,.20),.066,.067,w(shin)),((sign*.135,0,.40),.079,.079,w(shin))],"bronze")
        for z in (.20,.39):b.rod((sign*.14,0,z),(sign*.14,0,z+.025),.079,"bronze_trim",w(shin))
        b.box((sign*.165,.10,.94),(.10,.08,.14),"leather",w(hip))
        if label=="R" and held:
            # Rigid attachment rides the hand, without bending the weapon.
            b.merge(weapon(held).mesh,w(fist),offset=(hand[0],hand[1],hand[2]+(.14 if held==NAMES[0] else .18)))
    s=Session(b.mesh);s.set_rig(Rig.from_data({"bones":bones,"weights":[[list(q) for q in r] for r in b.weights]},len(b.mesh.vertices)))
    for group in s.groups():s.bind(group,"textures/chimster/legion_study/"+group+".dds")
    return s

def sample(name,with_weapon=False):
    if name in NAMES[:2]:return weapon(name)
    return npc(name,(NAMES[0] if name==NAMES[2] else NAMES[1]) if with_weapon else None)

def build_all(folder,concept):
    """Save four standalone editable projects and two equipped, animated NPC previews."""
    from pathlib import Path
    from .asset_project import save
    p=Path(folder);p.mkdir(parents=True,exist_ok=True)
    from PIL import Image
    textures=p/"textures"/"chimster"/"legion_study";textures.mkdir(parents=True,exist_ok=True)
    for group,color in COLORS.items():
        # Prototype flat albedo; a production pass must author UV-mapped wear/normal textures.
        target=textures/(group+".dds")
        with target.open("xb") as f:
            Image.new("RGBA",(16,16),tuple(round(c*255) for c in color)).save(f,format="DDS")
    for name in NAMES:
        s=sample(name,with_weapon=True);s.attach_concept(concept)
        slug=name.lower().replace(" ","-")
        save(s,p/(slug+".casset"));s.export_glb(p/(slug+".glb"),POSE if s.rig else None)
