"""Deterministic low-poly nature geometry, pure Python (also runs inside Blender)."""
from math import sin,cos,pi,tau,isfinite
import random

PALETTES={
 'natural': {'stem':(.11,.25,.055),'leaf':(.18,.37,.075),'petal':(.92,.89,.76),'center':(.95,.60,.075),'cap':(.29,.105,.04),'rim':(.47,.27,.11),'gill':(.69,.52,.33),'stalk':(.73,.65,.49)},
 'aurora': {'stem':(.08,.27,.23),'leaf':(.12,.48,.36),'petal':(.48,.83,.72),'center':(.76,.49,.89),'cap':(.23,.44,.47),'rim':(.48,.34,.73),'gill':(.30,.64,.59),'stalk':(.64,.78,.70)}
}

def geometry(plan):
    """Returns one triangle mesh, per-face material names, grounded exact height & max XY spread."""
    v=[];f=[];m=[];rng=random.Random(plan['seed']);detail=plan['detail']
    def tri(a,b,c,mat):f.append((a,b,c));m.append(mat)
    def ring_shape(center, rings, segments, rotation, mat, *, angle=0, scales=(1,1,1)):
        # Profile ordered bottom->top; capped with two center vertices. Rings are positive radii.
        start=len(v); cx,cy,cz=center; ax,ay,az=scales
        def put(x,y,z):
            v.append((cx+cos(angle)*x-sin(angle)*y,cy+sin(angle)*x+cos(angle)*y,cz+z))
        for z,r in rings:
            for i in range(segments):
                t=rotation+tau*i/segments;put(r*cos(t)*ax,r*sin(t)*ay,z*az)
        for j in range(len(rings)-1):
            material=mat[j] if isinstance(mat,list) else mat
            for i in range(segments):
                a=start+j*segments+i;b=start+j*segments+(i+1)%segments;c=b+segments;d=a+segments
                tri(a,b,c,material);tri(a,c,d,material)
        bottom=len(v);put(0,0,rings[0][0]*az);top=len(v);put(0,0,rings[-1][0]*az)
        for i in range(segments):
            a=start+i;b=start+(i+1)%segments;c=start+(len(rings)-1)*segments+i;d=start+(len(rings)-1)*segments+(i+1)%segments
            tri(bottom,b,a,mat[0] if isinstance(mat,list) else mat);tri(top,c,d,mat[-1] if isinstance(mat,list) else mat)
    def ellipsoid(center,scale,angle,mat):
        # Faceted rounded shape with flat tiny end caps rather than degenerate pole rings.
        ring_shape(center,[(-.96,.28),(-.45,.89),(0,1),(.45,.89),(.96,.28)],8,pi/8,mat,angle=angle,scales=scale)
    phase=rng.uniform(0,tau)
    if plan['asset_type']=='flower':
        ring_shape((0,0,0),[(0,.035),(.34,.03),(.72,.023),(.86,.027)],8,phase,'stem')
        for i in range(2):
            a=phase+i*pi+.35;z=.27+i*.21
            ellipsoid((cos(a)*.18,sin(a)*.18,z),(.23,.075,.035),a,'leaf')
        for i in range(detail):
            a=phase+tau*i/detail;length=rng.uniform(.18,.22)
            ellipsoid((cos(a)*.21,sin(a)*.21,.86+rng.uniform(-.015,.015)),(length,.115,.045),a,'petal')
        ellipsoid((0,0,.91),(.105,.105,.05),phase,'center')
    elif plan['asset_type']=='mushroom':
        n=detail*2
        ring_shape((0,0,0),[(0,.12),(.08,.13),(.44,.09),(.67,.10)],n,phase,'stalk')
        ring_shape((0,0,0),[(.58,.12),(.60,.33),(.67,.46),(.77,.43),(.91,.27),(.98,.08)],n,phase,['gill','gill','rim','cap','cap'])
    else:raise ValueError('Unsupported nature geometry')
    lo=[min(p[j] for p in v) for j in range(3)];hi=[max(p[j] for p in v) for j in range(3)]
    xy=plan['spread']/max(hi[0]-lo[0],hi[1]-lo[1]);z=plan['height']/(hi[2]-lo[2])
    v=[((p[0]-(lo[0]+hi[0])/2)*xy,(p[1]-(lo[1]+hi[1])/2)*xy,(p[2]-lo[2])*z) for p in v]
    if len(f)>1800 or not all(isfinite(x) for p in v for x in p):raise ValueError('Mesh budget or finite-coordinate check failed')
    return v,f,m
