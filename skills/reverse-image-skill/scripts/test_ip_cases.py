"""Synthetic offline tests."""
import json
import unittest
from ip_cases import case_id, rank as select


def rank(*args, **kwargs):
    return select(*args, project="示例", **kwargs)


def row(n, name='小红书封面', like='喜欢', ip=True, out=True, **extra):
    return {'项目': '示例', 'id': 'demo-%s' % n, '案例': name,
            '处理状态': '已归档', '审美反馈': like,
            'IP图': ['https://temporary.invalid/private?token=secret'] if ip else '[]',
            '成图': '["temporary"]' if out else None, **extra}


def ids(items):
    return [int(i['page_id'][5:]) for i in items]


class Selector(unittest.TestCase):
    def test_tutorial_examples_never_become_preferences(self):
        data = [row(1, name='【虚构演示】书店海报'), row('rain-v1', name='书店海报'),
                row(3, name='书店海报', 处理状态='虚构演示，未调用，未生成'),
                row(4, name='书店海报', 项目='虚构演示'), row(5, name='书店海报')]
        self.assertEqual(ids(rank(data, '书店海报')['style']), [5])
        self.assertFalse(any(select(data, '书店海报', project='虚构演示').values()))

    def test_roles(self):
        data = [row(1, like='不喜欢'), row(2, like='需修改'), row(3, ip=False), row(4, out=False),
                row(5, like='待评审')]
        a = rank({'results': data}, '小红书 封面')
        self.assertEqual(ids(a['identity']), [])
        self.assertEqual(ids(a['style']), [3])
        self.assertEqual(ids(a['negative']), [1])
        self.assertEqual(ids(a['revision']), [2])
        self.assertNotIn('temporary', json.dumps(a))

    def test_relevance(self):
        data = [row(1, 'AI 小白入门｜小红书封面'), row(2, '小红书封面'), row(3, '旅行')]
        a = rank(data, 'AI小白学习0-1 小红书封面')
        self.assertEqual(ids(a['style']), [1, 2])
        self.assertEqual(ids(rank(data, 'AI小白学习0-1 小红书封面', min_score=7)['style']), [1])
        self.assertFalse(any(rank(data, '青鸟 头像 自然生活照').values()))
        self.assertFalse(any(rank(data, '').values()))
        self.assertFalse(any(rank(data, 'https://temporary.invalid/token').values()))
        with self.assertRaises(ValueError):
            rank(data, '封面', min_score=0)

    def test_boundaries(self):
        data = [row(1, 'Nike Air 好审美'), row(2, 'AirPods Max'), row(3, 'AI审美'),
                row(4, '审美', 批次='AI-海报'), row(5, 'AI之眼'), row(6, 'XAI2'), row(7, 'AI！'), row(8, 'A11')]
        self.assertEqual(ids(rank(data, 'ＡＩ 审美')['style']), [3, 4])
        self.assertCountEqual(ids(rank(data, 'ai', 20)['style']), [3, 4, 5, 7])
        self.assertEqual(ids(rank(data, 'Air')['style']), [1])
        self.assertEqual(rank(data, 'A1')['style'], [])

    def test_scope(self):
        data = [row(1, '春茶', 批次='同图试字·控制变量'), row(2, '春茶', 认可范围='构图'),
                row(3, '春茶', like='待评审', 认可范围='图文关系'), row(4, '春茶', like='待评审'),
                row(5, '春茶｜字体重排', like='不喜欢'), row(6, '春茶重做', like='不喜欢')]
        a = rank(data, '春茶')
        self.assertEqual(a['style'], [])
        self.assertCountEqual(ids(a['partial']), [1, 2])
        self.assertEqual({i['scope'] for i in a['partial']}, {'局部', '构图'})
        self.assertEqual({i['scope'] for i in a['negative']}, {'局部', '整图'})
        self.assertEqual(ids(rank(data, '春茶', purpose='review')['review']), [4, 3])

    def test_pending_advice(self):
        data = [row(1, '茶山', like='待评审', 修改建议='色彩过艳 https://temporary.invalid/private?token=secret'),
                row(2, '茶山', like='需修改', out=False, 修改建议='调整字距'),
                row(3, '茶山', like='喜欢', 用户反馈='喜欢'), row(4, '茶山', like='不喜欢', 修改建议='构图')]
        a = rank(data, '茶山')
        self.assertCountEqual(ids(a['revision']), [1, 2, 4])
        self.assertEqual(ids(a['negative']), [4])
        self.assertEqual(ids(a['identity']), [])
        self.assertEqual(ids(a['style']), [3])
        self.assertIn('色彩过艳', [i['suggestion'] for i in a['revision']])
        self.assertNotIn('secret', json.dumps(a))
        self.assertEqual(rank(data, purpose='review')['review'], [])

    def test_filters(self):
        data = [row(1, '小红书封面', 批次='新春'), row(2, '阅读海报', 批次='新春', ip=False),
                row(3, '阅读海报', 批次='秋日'), row(4, '人物', 批次='冬日', out=False, 用途='头像')]
        self.assertEqual(ids(rank(data, batch='新春', usage='海报')['style']), [2])
        self.assertEqual(ids(rank(data, purpose='identity', usage='头像',identity_id='demo-4')['identity']), [4])
        self.assertEqual(ids(rank(data, purpose='identity')['identity']), [])
        self.assertFalse(any(rank(data, '封面', batch='秋日').values()))
        self.assertEqual(list(rank(data, purpose='style')), ['style'])

    def test_missing_and_failure(self):
        data = [row(1, 处理状态='生成失败'), row(2, ip=False, out=False), row(3, IP图='false', 成图='null')]
        self.assertFalse(any(rank(data, '小红书').values()))

    def test_nested(self):
        r = row(4)
        nested = {'content': [{'type': 'text', 'text': json.dumps(
            {'rows': [{'id': case_id(r['id']), 'properties': r}]})}]}
        self.assertEqual(rank(nested, '封面'), rank([r], '封面'))
        props = dict(r, 案例={'title': [{'plain_text': '小红书封面'}]}, 审美反馈={'select': {'name': '喜欢'}})
        self.assertEqual(ids(rank({'results': [{'id': case_id(r['id']), 'properties': props}]}, '封面')['style']), [4])

    def test_paginated_results_replace_duplicates(self):
        pages = [{'results': [row(1)]}, {'rows': [row(1, like='不喜欢'), row(2)]},
                 {'structuredContent': {'results': [row(3)]}}]
        a = rank(pages, '封面')
        self.assertEqual(ids(a['style']), [3, 2])
        self.assertEqual(ids(a['negative']), [1])

if __name__ == '__main__':
    unittest.main(verbosity=2)
