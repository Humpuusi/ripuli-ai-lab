"""Deterministic, portable rock base-color materials. Standard library only.
Atlas PNG stores sRGB colors; one padded triangle island per face. No external files or AI code.
"""
import math
import random
import struct
import zlib
from pathlib import Path

# Legacy solid values are scene-linear and kept unchanged.
BASE_COLORS = {'gray':(.25,.27,.29),'moss_green':(.19,.28,.12),'brown':(.26,.18,.12),
               'warm_gray':(.31,.28,.24),'dark_gray':(.095,.11,.13),
               'reddish_brown':(.34,.14,.085),'crystal_blue':(.08,.27,.48)}
STYLES = ('solid','granite','mossy','rainbow','aurora','crystal')
STYLE_HELP = 'Solid: single color; granite: mineral flecks; mossy: surface color patches (no moss geometry); rainbow: multicolor bands; aurora: teal/violet gradient; crystal: blue/violet facets (opaque, not crystal geometry).'

def srgb(x):
    x=max(0.,min(1.,x))
    return 12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055

def mix(a,b,t):
    t=max(0.,min(1.,t))
    return tuple(x+(y-x)*t for x,y in zip(a,b))

def scale(a,s):return tuple(max(0.,min(1.,x*s)) for x in a)

def ramp(colors,t):
    p=max(0.,min(1.,t))*(len(colors)-1);i=min(int(p),len(colors)-2)
    return mix(colors[i],colors[i+1],p-i)

def hash_noise(x,y,z,seed):
    n=(x*73856093 ^ y*19349663 ^ z*83492791 ^ seed*2654435761)&0xffffffff
    n=((n^(n>>16))*0x7feb352d)&0xffffffff
    n=((n^(n>>15))*0x846ca68b)&0xffffffff
    return (n^(n>>16))/4294967295

def noise(p,freq,seed):
    return hash_noise(*(math.floor(v*freq) for v in p),seed)

def color_at(style,base_color,p,seed,face_index=0):
    """p is normalized mesh position; result is sRGB [0,1]."""
    base=tuple(srgb(v) for v in BASE_COLORS[base_color]); x,y,z=p
    phase=(seed%997)*.017
    wave=math.sin(x*9+y*4+math.sin(z*12+phase)*1.5+phase)
    grain=noise(p,90,seed); coarse=noise(p,29,seed+7)
    if style=='solid':return base
    if style=='granite':
        c=scale(base,.84+.22*coarse+.10*grain)
        if grain<.12:c=mix(c,(.12,.13,.15),.77)
        elif grain>.86:c=mix(c,(.90,.87,.82),.79)
        if coarse>.94:c=mix(c,(.70,.47,.40),.45)
        return c
    if style=='mossy':
        pattern=.49+.20*wave+.15*math.sin(y*17-z*10+phase)+.10*(grain-.5)+.22*(z-.5)
        stone=scale(base,.83+.27*coarse)
        moss=mix((.17,.30,.13),(.55,.65,.25),.25+.65*coarse)
        return mix(stone,moss,(pattern-.40)*8)
    if style=='rainbow':
        palette=((.94,.18,.27),(1,.57,.17),(.95,.90,.21),(.18,.75,.34),(.13,.64,.92),(.42,.27,.84),(.88,.31,.74))
        t=max(0.,min(1.,.72*x+.23*z+.05*y+.045*wave))
        return scale(ramp(palette,t),.91+.09*coarse)
    if style=='aurora':
        palette=((.07,.15,.28),(.16,.44,.60),(.22,.85,.67),(.49,.91,.76),(.43,.36,.78),(.80,.43,.83))
        t=max(0.,min(1.,.48*x+.42*z+.10*y+.15*wave))
        return mix(ramp(palette,t),base,.10)
    if style=='crystal':
        facet=hash_noise(face_index,0,0,seed)
        c=ramp(((.09,.20,.43),(.16,.55,.83),(.55,.78,.96),(.55,.39,.83)),facet)
        return mix(c,base,.16)
    raise ValueError(f'Unsupported material style: {style}')

def png_bytes(width,height,rows):
    def chunk(tag,body):return struct.pack('>I',len(body))+tag+body+struct.pack('>I',zlib.crc32(tag+body)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(b'\x00'+row for row in rows),6))+chunk(b'IEND',b'')

def make_atlas(faces, style, base_color, seed, size=512):
    """faces: list of 3 normalized xyz corners. Returns PNG and per-face UVs.
    PNG rows top-down, Blender UVs bottom-up. Fill tile with nearest barycentric edge color.
    """
    if not faces or any(len(f)!=3 for f in faces):raise ValueError('Triangle faces required')
    if style not in STYLES or base_color not in BASE_COLORS:raise ValueError('Invalid material')
    grid=math.ceil(math.sqrt(len(faces))); tile=size//grid;pad=3;span=tile-2*pad-1
    if span<8:raise ValueError('Atlas resolution too small')
    rows=[bytearray([100,100,100]*size) for _ in range(size)];uvs=[]
    for i,face in enumerate(faces):
        ox=(i%grid)*tile;oy=(i//grid)*tile
        uvs.append(tuple(((ox+u+.5)/size,1-(oy+v+.5)/size) for u,v in ((pad,pad),(pad+span,pad),(pad,pad+span))))
        for yy in range(tile):
            v0=max(0.,min(1.,(yy-pad)/span))
            for xx in range(tile):
                u=max(0.,min(1.,(xx-pad)/span));v=v0
                if u+v>1: u,v=u/(u+v),v/(u+v)
                p=tuple(face[0][j]*(1-u-v)+face[1][j]*u+face[2][j]*v for j in range(3))
                c=color_at(style,base_color,p,seed,i)
                k=(ox+xx)*3;rows[oy+yy][k:k+3]=bytes(round(max(0.,min(1.,t))*255) for t in c)
    return png_bytes(size,size,rows),uvs
