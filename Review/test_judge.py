import json,unittest
from unittest.mock import patch,MagicMock
import judge
class Judge(unittest.TestCase):
    def test_no_evidence(self):
        self.assertEqual(judge.options(judge.summary([],[],0,[])),['limited'])
    def test_cloud_mock(self):
        with patch.object(judge,'build_opener') as client,patch.object(judge.Path,'read_text',return_value=json.dumps({'env':{'STRIX_LLM':'openrouter/test/name:free','LLM_API_BASE':judge.BASE}})),patch.dict(judge.os.environ,HONEYLAB_NEW_KEY='fake'):
            response=client.return_value.open.return_value.__enter__.return_value
            response.read.return_value='{"choices":[{"message":{"content":"limited"}}]}'
            self.assertEqual(judge.infer(judge.summary([],[],0,[]),True),('test/name:free','limited'))
            response.read.return_value='{"choices":[{"message":{"content":"coverage"}}]}'
            with self.assertRaises(ValueError):judge.infer(judge.summary([],[],0,[]),True)
