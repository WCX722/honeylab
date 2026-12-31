import tempfile, unittest, json
from pathlib import Path
from unittest.mock import patch
import watch,quality

class Quality(unittest.TestCase):
    def test_gate(self):
        self.assertEqual(quality.evaluate(quality.choose(),quality.TEST),dict(tp=3,fp=0,fn=0,tn=1))
        with patch.object(quality,'TEST',[(False,True,False)]):
            self.assertEqual(quality.choose(),['response'])

    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(watch,'ROOT',Path(tmp)),patch.object(watch,'OUT',Path(tmp)/'reports'),patch.object(watch.ports,'listening',return_value=set()):
            root=Path(tmp)
            cfg=root/'HoneyDefense/galah/config/local.yaml'
            cfg.parent.mkdir(parents=True)
            cfg.write_text('ports:\n  - port: 12345\n')
            log=root/'HoneyDefense/records/galah.jsonl'
            log.parent.mkdir()
            def write(n,h):
                path=root/'Strix/runs'/str(n)
                path.mkdir(parents=True)
                start=f'2026-01-01T0{h}:00:00Z'
                (path/'run.json').write_text(json.dumps(dict(start_time=start,end_time=f'2026-01-01T0{h}:01:00Z',status='completed',targets_info=[dict(details=dict(target_url='http://localhost:12345'))])))
                (path/'findings.sarif').write_text('{"runs":[{"results":[]}]}')
                with log.open('a') as f:f.write(json.dumps(dict(eventTime=start,port=12345,httpRequest=dict(method='GET'),httpResponse=dict(body='x')))+'\n')
            write(1,1)
            write(2,2)
            self.assertIn('最近两轮完整率',watch.review())
            write(3,2)
            self.assertNotIn('最近两轮完整率',watch.review())
            cfg.write_text('ports:\n  - port: 23456\n')
            report=watch.review()
            self.assertIn('23456',report)
            self.assertNotIn('端口不符',report)
            self.assertEqual(len(list(watch.OUT.glob('归档/*/*.json'))),4)
