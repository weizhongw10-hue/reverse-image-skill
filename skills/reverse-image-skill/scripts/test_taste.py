import unittest
from taste import plan,parse,recall,encode,identify
from studio import prepare

def ev(**changes):
    r=dict(day="2026-12-18",use="封面",project="海边",version="稿一",scope="局部",
           feature="铜色边缘",signal="喜欢",evidence="我只喜欢这个铜色的边",source="本次改图")
    r.update(changes)
    return r

def page(*items):
    return dict(text="## 反馈记录\n"+"\n".join(map(encode,items)))

def read(*items):
    return recall(parse(page(*items)['text']),'封面','新项目',source_projects=['海边','森林','林间'])

class Memory(unittest.TestCase):
    def test_separate(self):
        r=read(ev(),ev(scope='整图',feature='整张',signal='不喜欢',evidence='其他不行'))
        self.assertEqual(len(r['同类整图']),1)
        self.assertEqual(r['局部参考'][0]['项目数'],1)
        self.assertFalse(r['相反证据'])
    def test_no_learning(self):
        for bad in (dict(signal='沉默'),dict(signal='推测'),dict(scope='行为'),
                    dict(signal='采用'),dict(evidence='https://private.invalid'),
                    dict(evidence=''),dict(use='通用'),dict(version='未知')):
            with self.assertRaises(ValueError):
                encode(ev(**bad))
        self.assertIsNone(plan(page(),[]))
    def test_correction(self):
        correction=ev(signal='撤销',feature=identify(ev()),scope='更正',evidence='这条理解反了')
        r=read(ev(),correction)
        self.assertFalse(r['局部参考'])
        with self.assertRaises(ValueError):
            plan(page(),[correction])
    def test_weak(self):
        r=ev(scope='行为',feature='整张',signal='备选',evidence='先用二稿改')
        self.assertFalse(any(read(r).values()))
        self.assertEqual(len(recall(parse(page(r)['text']),'封面','海边')['本项目']),1)
    def test_distinct(self):
        r=read(ev(),ev(version='稿二'),ev(use='头像'),ev(project='森林'))
        self.assertEqual(r['局部参考'][0]['项目数'],2)
        c=read(ev(),ev(signal='不喜欢',project='林间',evidence='这次边缘不要铜色'))
        self.assertTrue(c['相反证据'])
        self.assertFalse(c['局部参考'])
    def test_no_duplicates(self):
        action=plan(page(),[ev(),ev(day='2026-12-19')])
        self.assertEqual(action['content'],encode(ev()))
        self.assertIsNone(plan(page(ev()),[ev(day='2026-12-20')]))
    def test_guard(self):
        for v in (dict(truncated=True),dict(text=''),dict(unknown_block_count=1)):
            with self.assertRaises(ValueError):plan(dict(page(),**v),[ev()])
    def test_long_term(self):
        long=ev(use='通用',signal='长期偏好',evidence='以后所有图片里我都要这种边缘')
        self.assertTrue(read(long)['明确长期'])

if __name__=='__main__':
    unittest.main()
