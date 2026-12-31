import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import watch

class Check(unittest.TestCase):
    def test_updates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            cfg=root/'HoneyDefense/galah/config/local.yaml'
            cfg.parent.mkdir(parents=True)
            cfg.write_text('ports:\n  - port: 18762\n')
            folder=root/'Strix/runs/sample'
            folder.mkdir(parents=True)
            log=root/'HoneyDefense/records/galah.jsonl'
            log.parent.mkdir(parents=True)
            meta=dict(start_time='2026-01-01T00:00:00Z',end_time='2026-01-01T00:01:00Z',
                      status='completed',targets_info=[dict(details=dict(target_url='http://localhost:18762'))])
            event=dict(eventTime='2026-01-01 08:00:01.111 +0800 CST',port='18762',httpRequest=dict(method='GET',body='PRIVATE'),httpResponse=dict(body='PRIVATE'))
            with patch.object(watch,'ROOT',root),patch.object(watch,'OUT',root/'reports'):
                (folder/'run.json').write_text(json.dumps(meta))
                log.write_text(json.dumps(event))
                self.assertIn('未观察到同期事件',watch.review())
                log.write_text(log.read_text()+'\n')
                self.assertIn('100.0%',watch.review())
                self.assertIn('报告待确认',watch.review())
                (folder/'findings.sarif').write_text('{"runs":[{"results":[{"kind":"pass"},{"kind":"fail"}]}]}')
                del event['httpResponse']
                with log.open('a') as f:f.write(json.dumps(event)+'\ninvalid\n')
                report=watch.review()
                self.assertIn('50.0%',report)
                self.assertIn('需人工复核',report)
                self.assertIn('无法归档行 1',report)
                self.assertNotIn('PRIVATE',report)
                meta['targets_info'][0]['details']['target_url']='http://localhost:18080'
                (folder/'run.json').write_text(json.dumps(meta))
                self.assertIn('端口不符',watch.review())
if __name__=='__main__':unittest.main()
