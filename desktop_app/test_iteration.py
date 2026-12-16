import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace
from PIL import Image
import core, storage, iteration
from test_core import DATA

class IterationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.out=self.root/'outputs';self.out.mkdir()
        p=patch.object(core,'OUTPUTS',self.out);p.start();self.addCleanup(p.stop)
        p=patch.object(storage,'DATA',self.root/'data');p.start();self.addCleanup(p.stop)
        self.original=core.RockAsset.model_validate(DATA)
        self.parent=self.make_asset('parent',self.original)
    def make_asset(self,name,plan):
        path=self.out/name;path.mkdir();(path/'rock_plan.json').write_text(plan.model_dump_json())
        for f in ('rock.blend','rock.glb'):(path/f).write_bytes(b'test')
        Image.new('RGB',(16,16),'brown').save(path/'preview.png');return path
    def test_analysis_keeps_original_and_structured_data(self):
        source=self.root/'drawing.png';Image.new('RGB',(1200,900),'white').save(source);before=source.read_bytes()
        answer=iteration.Observation(observations=['hat'],interpretations=[],uncertainties=['color'],suggestions=[],artist_questions=['What color?'])
        with patch.object(iteration,'structured',return_value=answer) as call:
            folder,record=iteration.analyze_reference('test',source,'describe drawing')
        self.assertEqual(source.read_bytes(),before);self.assertEqual((folder/'original.png').read_bytes(),before)
        with Image.open(folder/'reference.png') as im:self.assertEqual(im.size,(1024,768))
        self.assertEqual(iteration.read_reference(folder),record);self.assertEqual(call.call_args.args[3],[folder/'reference.png'])
    def test_reference_plan_uses_observations_not_suggestions(self):
        folder=self.root/'ref';folder.mkdir();storage.atomic_json(folder/'reference_analysis.json',{'analysis':{'observations':['striped'], 'uncertainties':['color'],'suggestions':['not passed']}})
        with patch.object(core,'plan_asset',return_value=self.original) as call:iteration.plan_from_reference('test','rock',folder)
        prompt=call.call_args.args[1];self.assertIn('striped',prompt);self.assertNotIn('not passed',prompt)
    def test_revision_and_feedback(self):
        iteration.save_feedback(self.parent,'Use more color')
        revised=self.original.model_copy(update={'material_style':'rainbow'})
        with patch.object(iteration,'structured',return_value=revised) as call:
            proposal=iteration.propose_revision('test',self.parent,'rainbow',False,target_style='rainbow')
            self.assertEqual(proposal.plan.model_dump(),revised.model_dump())
            self.assertEqual(proposal.changes,['material_style: solid → rainbow'])
        self.assertIn('Use more color',call.call_args.args[2]);self.assertEqual(call.call_args.args[3],[self.parent/'preview.png'])
    def test_no_op_and_locked_geometry_rejected(self):
        for plan in (self.original.model_copy(update={'name':'new'}),self.original.model_copy(update={'seed':99999})):
            with patch.object(iteration,'structured',return_value=plan):
                with self.assertRaises(ValueError):iteration.propose_revision('test',self.parent,'change',False)
        with patch.object(iteration,'structured',return_value=plan):
            self.assertEqual(iteration.propose_revision('test',self.parent,'change',False,allow_geometry=True).plan.seed,99999)
    def test_lineage_preserves_parent_and_actual_plan(self):
        ref=self.root/'reference';ref.mkdir();Image.new('RGB',(8,8)).save(ref/'reference.png');storage.atomic_json(ref/'reference_analysis.json',{'analysis':{}})
        child=self.make_asset('child',self.original.model_copy(update={'material_style':'aurora'}))
        before={p.name:p.read_bytes() for p in self.parent.iterdir()}
        iteration.record_provenance(child,parent=self.parent,reference=ref,proposal={'plan':{'material_style':'rainbow'}})
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.parent.iterdir()})
        data=json.loads((child/'lineage.json').read_text());self.assertEqual(data['actual_plan']['material_style'],'aurora');self.assertEqual(data['parent_id'],'parent')
        self.assertEqual(iteration.parent_asset(child),self.parent);self.assertTrue((child/'reference.png').is_file())
        grandchild=self.make_asset('grandchild',self.original);iteration.record_provenance(grandchild,parent=child)
        self.assertTrue((grandchild/'reference.png').is_file())
    def test_schema_and_truncation(self):
        client=Mock();client.chat.return_value=SimpleNamespace(done_reason='length',message=SimpleNamespace(content='{}'))
        with patch.object(core,'ensure_local'),patch.object(core,'client',return_value=client):
            with self.assertRaises(ValueError):iteration.structured('test','system','goal',[],iteration.Observation)
        self.assertFalse(client.chat.call_args.kwargs['think'])

if __name__=='__main__':unittest.main()
