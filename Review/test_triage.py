import json, unittest, tempfile
from collections import Counter
from pathlib import Path
from watch import galah, assess

class TriageTest(unittest.TestCase):
    def test_log(self):
        tags=Counter()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'sample'
            event=dict(eventTime='2026-01-01T00:00:00Z',port=80)
            path.write_text(''.join(json.dumps(dict(event,defenseTriage=tag))+'\n'
                for tag in [None,{},dict(decision='review'),dict(decision='unknown'),dict(decision='unflagged')])+'{')
            events,bad=galah(path,tags)
            self.assertEqual((len(events),bad),(5,0))
            self.assertEqual(tags,dict(review=1,unknown=1,unflagged=1,missing=2))

    def test_report(self):
        row=assess({},dict(runs=[dict(results=[{},dict(kind='pass'),dict(kind='other')])]),[],None,set())
        self.assertEqual([row['sarif'][k] for k in ('fail','pass','unknown')],[1,1,1])
