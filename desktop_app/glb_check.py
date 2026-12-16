"""Read the GLB container without executing it; check portable base-color material."""
import json
import struct
from pathlib import Path


def inspect_glb(path, textured=False):
    with Path(path).open('rb') as f:
        magic,version,total=struct.unpack('<4sII',f.read(12))
        if magic!=b'glTF' or version!=2 or total!=Path(path).stat().st_size:raise ValueError('Invalid GLB header')
        n,kind=struct.unpack('<I4s',f.read(8))
        if kind!=b'JSON' or n>10_000_000:raise ValueError('Invalid GLB JSON chunk')
        doc=json.loads(f.read(n));bin_header=f.read(8)
        bin_length=0;bin_start=0
        if bin_header:
            bin_length,kind=struct.unpack('<I4s',bin_header)
            if kind!=b'BIN\x00' or f.tell()+bin_length!=total:raise ValueError('Invalid GLB binary chunk')
            bin_start=f.tell()
    triangles=0;vertices=0;primitives=0;uv=True;normals=True;embedded=True
    for mesh in doc.get('meshes',[]):
        for p in mesh.get('primitives',[]):
            primitives+=1;a=p['attributes'];vertices+=doc['accessors'][a['POSITION']]['count']
            if p.get('mode',4)!=4:raise ValueError('Expected triangle mesh')
            count=doc['accessors'][p['indices']]['count'] if 'indices' in p else doc['accessors'][a['POSITION']]['count']
            if count%3:raise ValueError('Invalid triangle indices')
            triangles+=count//3;uv &= 'TEXCOORD_0' in a;normals &= 'NORMAL' in a
            if textured:
                mat=doc['materials'][p['material']]['pbrMetallicRoughness'];tex=mat['baseColorTexture']
                uv &= f"TEXCOORD_{tex.get('texCoord',0)}" in a
                image=doc['images'][doc['textures'][tex['index']]['source']]
                view=doc['bufferViews'][image['bufferView']]
                offset=view.get('byteOffset',0);length=view['byteLength']
                valid=('uri' not in image and image.get('mimeType')=='image/png' and view.get('buffer',0)==0 and 24<=length<=bin_length and 0<=offset<=bin_length-length)
                if valid:
                    with Path(path).open('rb') as binary:
                        binary.seek(bin_start+offset);header=binary.read(24)
                    valid=header[:16]==b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' and all(v>0 for v in struct.unpack('>II',header[16:24]))
                embedded &= valid
    if not primitives or not triangles:raise ValueError('No triangle mesh exported')
    if textured and not (uv and embedded):raise ValueError('Expected embedded PNG base-color texture and UVs in GLB')
    return dict(glb_vertices=vertices,glb_triangles=triangles,glb_primitives=primitives,glb_uv=bool(uv),glb_normals=bool(normals),glb_embedded_base_color=bool(textured and embedded),glb_bytes=total)
