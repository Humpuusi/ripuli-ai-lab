import io
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace
from PIL import Image
import core
from material_system import BASE_COLORS, STYLES, color_at, make_atlas
from glb_check import inspect_glb
from test_core import DATA

FACES=[((0,0,0),(1,0,0),(0,1,1)),((1,1,1),(1,0,0),(0,1,1))]

class MaterialTests(unittest.TestCase):
    def test_legacy_and_new_schema(self):
        a=core.RockAsset.model_validate(DATA)
        self.assertEqual(a.base_color,'moss_green');self.assertEqual(a.material_style,'solid')
        self.assertEqual(core.legacy_plan(a),DATA)
        b=core.RockAsset.model_validate({**a.model_dump(),'material_style':'rainbow'})
        self.assertEqual(b.material_style,'rainbow')
        with self.assertRaises(ValueError):core.legacy_plan(b)
        self.assertEqual(set(core.RockAsset.model_json_schema()['properties']['base_color']['enum']),set(BASE_COLORS))
        self.assertEqual(set(core.RockAsset.model_json_schema()['properties']['material_style']['enum']),set(STYLES))
    def test_reject_bad_style(self):
        with self.assertRaises(ValueError):core.RockAsset.model_validate({**DATA,'material_style':'script'})
        with self.assertRaises(ValueError):core.RockAsset.model_validate({**DATA,'base_color':'gray'})
    def test_presets_bounded_distinct(self):
        points=[(x/10,y/10,z/10) for x in range(11) for y in range(0,11,5) for z in range(0,11,5)]
        result=[]
        for style in STYLES:
            samples=[color_at(style,'gray',p,42,i) for i,p in enumerate(points)]
            self.assertTrue(all(0<=c<=1 for rgb in samples for c in rgb));result.append(samples)
            if style!='solid':self.assertGreater(len(set(samples)),5)
        self.assertEqual(len(set(map(tuple,result))),len(STYLES))
    def test_rainbow_hues(self):
        rgb=[color_at('rainbow','gray',(i/30,i/30,i/30),42) for i in range(31)]
        self.assertTrue(any(r>g*1.3 and r>b*1.3 for r,g,b in rgb))
        self.assertTrue(any(g>r*1.3 and g>b*1.3 for r,g,b in rgb))
        self.assertTrue(any(b>r*1.3 and b>g*1.1 for r,g,b in rgb))
    def test_png_determinism_uv_and_decode(self):
        a,uv=make_atlas(FACES,'granite','gray',42,size=96)
        b,_=make_atlas(FACES,'granite','gray',42,size=96)
        c,_=make_atlas(FACES,'granite','gray',43,size=96)
        self.assertEqual(a,b);self.assertNotEqual(a,c)
        self.assertTrue(all(0<u<1 and 0<v<1 for face in uv for u,v in face))
        with Image.open(io.BytesIO(a)) as im:
            self.assertEqual(im.size,(96,96));self.assertEqual(im.mode,'RGB');self.assertGreater(len(set(im.getdata())),50)
    def test_uv_orientation_and_corner_sampling(self):
        png,uv=make_atlas(FACES,'rainbow','gray',42,size=96)
        with Image.open(io.BytesIO(png)) as im:
            for i,coords in enumerate(uv):
                for j,(u,v) in enumerate(coords):
                    xy=(int(u*96),int((1-v)*96));expect=tuple(round(c*255) for c in color_at('rainbow','gray',FACES[i][j],42,i))
                    self.assertEqual(im.getpixel(xy),expect)
    def test_explicit_style_and_warning(self):
        mock=Mock();mock.list.return_value.models=[SimpleNamespace(model=core.DEFAULT_MODEL)]
        mock.chat.return_value.message.content=json.dumps({**DATA,'material_style':'rainbow'})
        with patch.object(core,'client',return_value=mock):
            a=core.plan_asset(core.DEFAULT_MODEL,'unicorn rock all colors',True,'rainbow')
            self.assertEqual(a.material_style,'rainbow')
            schema=mock.chat.call_args.kwargs['format'];self.assertEqual(schema['properties']['material_style']['enum'],['rainbow'])
            self.assertIn('material_style',schema['required'])
            self.assertTrue(core.plan_warnings('unicorn rock all colors',a))
            mock.chat.return_value.message.content=json.dumps(DATA)
            with self.assertRaises(ValueError):core.plan_asset(core.DEFAULT_MODEL,'rainbow',True,'rainbow')
        self.assertTrue(core.plan_warnings('all colors',core.RockAsset.model_validate(DATA)))
    def test_failed_build_excluded(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);exe=root/'blender.exe';exe.touch();out=root/'outputs';out.mkdir()
            def fail(exe,script,folder,emit,logname):
                (folder/'rock.blend').write_bytes(b'x');(folder/'rock.glb').write_bytes(b'x');raise RuntimeError('invalid export')
            with patch.object(core,'OUTPUTS',out),patch.object(core,'run_blender',side_effect=fail):
                with self.assertRaises(RuntimeError):core.build_studio(core.RockAsset.model_validate(DATA),exe,lambda _:None)
                self.assertEqual(core.asset_library(),[]);self.assertIsNone(core.latest_output())
                self.assertTrue(next(out.iterdir()).joinpath('.incomplete').exists())
    def test_glb_checks(self):
        # Synthetic container tests only; actual Blender integration is a separate smoke test.
        doc={'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':0,'TEXCOORD_0':0},'indices':1,'material':0}]}],
             'accessors':[{'count':3},{'count':3}], 'materials':[{'pbrMetallicRoughness':{'baseColorTexture':{'index':0}}}],
             'textures':[{'source':0}],'images':[{'mimeType':'image/png','bufferView':0}], 'bufferViews':[{'buffer':0,'byteLength':24}]}
        def fixture(path):
            j=json.dumps(doc).encode();j+=b' '*(-len(j)%4);b=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'+struct.pack('>II',512,512);path.write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(b))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(b),b'BIN\x00')+b)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'rock.glb';fixture(p);r=inspect_glb(p,True);self.assertTrue(r['glb_embedded_base_color']);self.assertEqual(r['glb_triangles'],1)
            del doc['materials'][0]['pbrMetallicRoughness']['baseColorTexture'];fixture(p)
            with self.assertRaises((ValueError,KeyError)):inspect_glb(p,True)
            self.assertEqual(inspect_glb(p,False)['glb_triangles'],1)

if __name__=='__main__':unittest.main()
