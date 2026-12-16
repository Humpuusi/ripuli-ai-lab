import tempfile
import unittest
from pathlib import Path
from report_export import make_report, redact_paths

class ReportTests(unittest.TestCase):
    def test_default_no_chat_or_asset(self):
        t=make_report({'model':'qwen'},'ready')
        self.assertIn('qwen',t);self.assertNotIn('CURRENT CHAT',t);self.assertNotIn('SELECTED ASSET',t)
    def test_chat_opt_in_omits_image_paths(self):
        t=make_report({},'ready',messages=[{'role':'user','content':'hello','images':['secret.png']}])
        self.assertIn('hello',t);self.assertNotIn('secret.png',t)
    def test_asset_allowlist(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'report.json').write_text('report-data');(p/'.env').write_text('secret-data')
            t=make_report({},'ready',folder=p)
            self.assertIn('report-data',t);self.assertNotIn('secret-data',t)
    def test_path_mask(self):
        self.assertNotIn('example-user',redact_paths(r'C:\Users\example-user\Desktop\AI-Lab'))
    def test_hardware(self):
        self.assertIn('HARDWARE SNAPSHOT',make_report({},'ready',hardware={'ram':32}))
if __name__=='__main__':unittest.main()
