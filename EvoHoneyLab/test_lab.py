import unittest
from engine import Lab

class Test(unittest.TestCase):
    def setUp(self):
        self.lab=Lab(':memory:')
        self.addCleanup(self.lab.close)

    def test_workers(self):
        self.assertEqual(len({p.pid for p in self.lab.pool.jobs.values()}),3)
        self.assertEqual(len(self.lab.pool.cases),24)

    def test_learning_and_branch(self):
        a=self.lab.step(2)
        self.assertGreater(a['red'],0)
        self.assertGreater(a['blue'],0)
        self.lab.change(0)
        b=self.lab.step(1)
        self.assertEqual(b['report']['parent'],0)
        self.assertEqual(self.lab.state(1)['report'],a['report'])

    def test_manual(self):
        a=self.lab.step(0,['首页','工单','留言','工单','留言'])
        self.assertEqual(a['red'],0)
        self.assertIn('2 条',a['report']['trace'][-1]['text'])
        with self.assertRaises(ValueError):
            self.lab.step(0,['首页','演示单'])
        self.assertEqual(self.lab.head(),1)

    def test_same_input(self):
        a=self.lab.step(2,['首页','样例库'])
        self.lab.change(0)
        b=self.lab.step(0,['首页','样例库'])
        self.assertEqual(a['report']['trace'],b['report']['trace'])
        self.assertNotEqual(a['report']['judge']['truth'],b['report']['judge']['truth'])

    def test_benchmark(self):
        prior=None
        for i in range(12):
            r=self.lab.step()['report']
            if prior:
                self.assertEqual(prior,{k:r['judge'][k] for k in prior})
            prior=r['after']
