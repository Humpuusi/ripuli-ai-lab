"""Regression tests for the reported Aurora -> solid mismatch using raw mock responses."""
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch
from PIL import Image
import core, iteration, storage


class RevisionGuardTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.out=Path(tmp.name)/'outputs';self.out.mkdir()
        p=patch.object(core,'OUTPUTS',self.out);p.start();self.addCleanup(p.stop)
        self.parent=self.out/'parent';self.parent.mkdir()
        self.original=core.RockAsset(name='creative_aurora_stone',asset_type='rock',width=.45,depth=.38,height=.22,roughness=.6,base_color='gray',material_style='aurora',seed=42)
        (self.parent/'rock_plan.json').write_text(self.original.model_dump_json(),encoding='utf-8')
        for f in ('rock.blend','rock.glb'):(self.parent/f).write_bytes(b'test')
        Image.new('RGB',(16,16),'purple').save(self.parent/'preview.png')
        self.mock=Mock()
        self.mock.list.return_value.models=[SimpleNamespace(model='test')]
        p=patch.object(core,'client',return_value=self.mock);p.start();self.addCleanup(p.stop)

    def reply(self, body):
        self.mock.chat.return_value=SimpleNamespace(done_reason='stop',message=SimpleNamespace(content=json.dumps(body)))

    def propose(self, **kw):
        return iteration.propose_revision('test',self.parent,'Keep this magical aurora style',True,**kw)

    def test_exact_wrong_style_rejected(self):
        self.reply(dict(self.original.model_dump(),material_style='solid'))
        before={p.name:p.read_bytes() for p in self.parent.iterdir()}
        with self.assertRaisesRegex(ValueError,'expected aurora, got solid'):self.propose()
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.parent.iterdir()})
        self.assertEqual(list(self.out.iterdir()),[self.parent])

    def test_missing_style_no_legacy_default(self):
        body=self.original.model_dump();del body['material_style'];self.reply(body)
        self.assertEqual(core.RockAsset.model_validate(body).material_style,'solid')
        with self.assertRaisesRegex(ValueError,'material_style'):self.propose()

    def test_schema_is_required_and_constrained(self):
        self.reply(dict(self.original.model_dump(),roughness=.8))
        result=self.propose()
        schema=self.mock.chat.call_args.kwargs['format']
        self.assertEqual(set(schema['required']),set(schema['properties']))
        self.assertNotIn('default',schema['properties']['material_style'])
        self.assertEqual(schema['properties']['material_style']['enum'],['aurora'])
        for k in iteration.GEOMETRY_FIELDS:self.assertEqual(schema['properties'][k]['enum'],[getattr(self.original,k)])
        self.assertEqual(result.changes,['roughness: 0.6 → 0.8'])
        self.assertIn('fixed',result.limitations[1])

    def test_explicit_target_matches_diff(self):
        self.reply(dict(self.original.model_dump(),material_style='rainbow'))
        result=self.propose(target_style='rainbow')
        self.assertEqual(result.plan.material_style,'rainbow')
        self.assertEqual(result.changes,['material_style: aurora → rainbow'])
        self.assertEqual(self.mock.chat.call_args.kwargs['format']['properties']['material_style']['enum'],['rainbow'])

    def test_explicit_target_rejects_mismatch(self):
        self.reply(dict(self.original.model_dump(),material_style='granite'))
        with self.assertRaisesRegex(ValueError,'expected rainbow, got granite'):self.propose(target_style='rainbow')

    def test_auto_allows_material_choice(self):
        self.reply(dict(self.original.model_dump(),material_style='mossy'))
        result=self.propose(target_style='Auto')
        self.assertEqual(result.plan.material_style,'mossy')
        self.assertEqual(set(self.mock.chat.call_args.kwargs['format']['properties']['material_style']['enum']),set(core.STYLES))

    def test_unchanged_plan_no_build_needed(self):
        self.reply(self.original.model_dump())
        with self.assertRaisesRegex(ValueError,'new build is not needed'):self.propose()

    def test_legacy_parent_and_feedback(self):
        body=self.original.model_dump();del body['material_style'];body['color']=body.pop('base_color')
        (self.parent/'rock_plan.json').write_text(json.dumps(body),encoding='utf-8')
        iteration.save_feedback(self.parent,'soft turquoise')
        self.reply(dict(self.original.model_dump(),roughness=.9))
        result=self.propose(target_style='aurora')
        self.assertIn('material_style: solid → aurora',result.changes)
        self.assertIn('soft turquoise',self.mock.chat.call_args.kwargs['messages'][1]['content'])

    def test_geometry_lock_enforced_even_if_schema_ignored(self):
        self.reply(dict(self.original.model_dump(),seed=99))
        with self.assertRaisesRegex(ValueError,'locked geometry'):self.propose()
        self.assertEqual(self.propose(allow_geometry=True).plan.seed,99)

    def test_approved_plan_rechecked_before_use(self):
        self.reply(dict(self.original.model_dump(),material_style='rainbow'))
        proposal=self.propose(target_style='rainbow')
        self.assertEqual(iteration.verify_approved_plan(self.parent,proposal.plan,proposal.model_dump(),True),proposal.plan)
        altered=proposal.plan.model_copy(update={'material_style':'solid'})
        with self.assertRaisesRegex(ValueError,'differs from the accepted revision'):iteration.verify_approved_plan(self.parent,altered,proposal.model_dump(),True)

    def test_unexpected_rationale_rejected(self):
        self.reply(dict(self.original.model_dump(),roughness=.7,changes=['claimed change']))
        with self.assertRaises(ValueError):self.propose()

if __name__=='__main__':unittest.main()
