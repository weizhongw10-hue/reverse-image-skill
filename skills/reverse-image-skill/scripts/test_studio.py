import unittest
from studio import prepare
from test_taste import ev, page

class Workflow(unittest.TestCase):
    def test_routes(self):
        job=dict(use='封面',project='航线')
        for mode in ('选样','分析','提示词','归档','反馈'):
            self.assertEqual(prepare(dict(job,route=mode))['deliver'],0)
        for mode in ('复刻','局改'):
            a=prepare(dict(job,route=mode,explore=True),page(ev()))
            self.assertFalse(a['explore'] or a.get('signals'))
        r=prepare(dict(job,route='融合',no_text=True,no_people=True),page(ev()))
        self.assertEqual(r['deliver'],1)
        self.assertEqual(len(r['directions']['新意']),3)
        self.assertTrue(r['signals'])
        self.assertFalse(prepare(dict(job,route='原创',locked=True))['explore'])
    def test_working_without_memory(self):
        j=dict(route='原创',use='头像',project='冬天')
        self.assertIn('memory_error',prepare(j))
        r=prepare(dict(j,history=False),page(ev()))
        self.assertNotIn('signals',r)

    def test_project_boundary(self):
        job = dict(use='封面', route='原创', project='海边', query='鲸鱼')
        data = [{'id':'card-a','项目':'海边','案例':'鲸鱼','审美反馈':'喜欢','IP图':True,'成图':True},
                {'id':'card-a','项目':'沙滩','案例':'鲸鱼海岸','审美反馈':'喜欢','IP图':True,'成图':True},
                {'id':'card-c','案例':'鲸鱼海岸','审美反馈':'喜欢','IP图':True,'成图':True}]
        a=prepare(job, page(ev(project='沙滩')), data)
        self.assertFalse(any(a['signals'].values()))
        self.assertEqual([r['project'] for r in a['cases']['style']],['海边'])
        self.assertNotIn('identity', a['cases'])
        for flags in [dict(ip=True),dict(ip=True,identity_id='card-a',no_people=True),
                      dict(ip=False,identity_id='card-a'),dict(ip=True,identity_id='card-c')]:
            self.assertFalse(prepare(dict(job,**flags),None,data)['cases'].get('identity'))
        j=dict(job,ip=True,identity_id='card-a',source_projects=['沙滩'])
        b=prepare(j,page(ev(project='沙滩')),data)
        self.assertTrue(b['signals']['局部参考'])
        self.assertEqual(len(b['cases']['style']),2)
        self.assertEqual([r['project'] for r in b['cases']['identity']],['海边'])
        self.assertNotIn('cases',prepare(dict(j,history=False),None,data))
        with self.assertRaises(ValueError):
            prepare(dict(j,ip='false'), None, data)

    def test_correction_and_ids(self):
        import taste
        original=ev(project='样稿 A')
        other=ev(project='样稿 a')
        self.assertNotEqual(taste.identify(original), taste.identify(other))
        with self.assertRaises(ValueError):
            taste.plan(page(original),[ev(scope='更正',signal='撤销',feature=taste.identify(original))])


if __name__=='__main__':
    unittest.main()
