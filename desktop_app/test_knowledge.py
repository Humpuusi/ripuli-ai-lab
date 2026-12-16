import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import knowledge,storage

class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        p=patch.object(storage,'DATA',Path(tmp.name));p.start();self.addCleanup(p.stop)
    def test_opt_in_and_no_creation(self):
        self.assertEqual(knowledge.retrieve('aurora'),{'guide':'','notes':[]});self.assertFalse(knowledge.path().exists())
    def test_rank_and_persistence(self):
        other=knowledge.add_note('soft green leaves','flower')
        wanted=knowledge.add_note('soft violet','aurora crystal',asset_id='a',plan={'material_style':'aurora'})
        r=knowledge.retrieve('aurora magical stone',enabled=True)
        self.assertEqual([n['id'] for n in r['notes']],[wanted['id']]);self.assertIn('soft violet',knowledge.context(r));self.assertNotIn(other['id'],knowledge.context(r))
        self.assertEqual(knowledge.load()['notes'][1]['asset_id'],'a')
    def test_delete_guide_and_no_match(self):
        note=knowledge.add_note('violet','aurora');knowledge.delete_note(note['id']);knowledge.set_guide('new guide')
        r=knowledge.retrieve('aurora',enabled=True);self.assertEqual(r,{'guide':'new guide','notes':[]})
    def test_bounded_context(self):
        for i in range(5):knowledge.add_note('aurora '+str(i)+' x'*500,'aurora')
        r=knowledge.retrieve('aurora',enabled=True);self.assertEqual(len(r['notes']),3);self.assertLess(len(knowledge.context(r)),3000)
    def test_invalid_note(self):
        with self.assertRaises(ValueError):knowledge.add_note('')
        with self.assertRaises(ValueError):knowledge.add_note('a'*1201)
