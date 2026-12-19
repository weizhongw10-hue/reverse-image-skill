"""Synthetic observations only. Run with python3 -B scripts/test_review.py."""
import json
import unittest

from direct import ROOT, build
from review import assess


def recipe(name, **options):
    brief = json.loads((ROOT / 'examples' / name).read_text(encoding='utf-8'))
    return build({**brief, **options})


class Review(unittest.TestCase):
    def setUp(self):
        self.cover = recipe('07-chongqing.json')
        self.base = dict(locks=True, focus=True, quiet=True, style=True, text='重庆')
        self.seen = dict(thumbnail='两枚红字和黄车厢并列', material='吊架底面映出红光',
                         place='索道横跨山城江湾', lettering='两字挂在同一根钢缆上')

    def test_placeholders(self):
        for value in ('好', '好！ 好！', '符合要求。', 'PASS', '未核验', True, None):
            with self.subTest(value=value):
                obs = dict(self.base, evidence=dict(self.seen, place=value))
                result = assess(self.cover, obs)
                self.assertEqual(result['state'], 'unverified')
                self.assertEqual(result['unknown'], ['place'])
                self.assertNotIn('prompt', result)
        for notes in (dict.fromkeys(self.seen, '好'), self.cover['checks']):
            self.assertCountEqual(assess(self.cover, dict(self.base, evidence=notes))['unknown'],
                                  self.seen)

    def test_repetition(self):
        notes = dict(self.seen, material=self.seen['place'] + '。 ')
        result = assess(self.cover, dict(self.base, evidence=notes))
        self.assertCountEqual(result['unknown'], ['place', 'material'])

    def test_corrected_design_needs_before_and_after(self):
        obs = dict(self.base, evidence=self.seen)
        self.assertEqual(assess(self.cover, obs)['state'], 'pass')
        self.assertEqual(assess(self.cover, obs, 1)['unknown'], ['preserved'])
        self.assertNotIn('preserved', self.cover['checks'])
        self.seen['preserved'] = '改字后两侧挂钩和车厢位置不变'
        self.assertEqual(assess(self.cover, obs, 1)['state'], 'pass')
        self.seen.update(preserved=False, place='看不清')
        result = assess(self.cover, obs, 1)
        self.assertEqual((result['state'], result['failed'], result['unknown']),
                         ('report', ['preserved'], ['place']))
        self.assertNotIn('prompt', result)

    def test_contact_required_by_subject_or_explicit_request(self):
        for r in (recipe('03-night.json'), build(dict(subject='青年', intent='portrait')),
                  build(dict(subject='跑鞋', subject_kind='product')),
                  recipe('07-chongqing.json', contact_required=True),
                  build(dict(subject='船与水', source_image='两张图分别提供船与水',
                             fusion=dict(join='船头破开水面', proof='水纹绕过船舷')))):
            with self.subTest(subject=r['subject']):
                self.assertIn('contact', assess(r, {})['unknown'])
                self.assertIn('contact', assess(r, dict(contact=False))['failed'])
        with self.assertRaises(ValueError):
            recipe('07-chongqing.json', contact_required='false')
        self.assertIn('contact', assess(self.cover, dict(contact=False))['failed'])

    def test_identity_swap(self):
        r = recipe('05-edit.json')
        obs = dict(locks=True, focus=True, identity=True, contact=True)
        self.assertCountEqual(assess(r, obs)['unknown'], ['edit', 'preserved'])
        obs['evidence'] = dict(edit='脸型与图二的窄下巴一致', preserved='衣袖轮廓与海平线位置未动')
        self.assertEqual(assess(r, obs)['state'], 'pass')
        obs['evidence']['preserved'] = False
        result = assess(r, obs)
        self.assertEqual(result['failed'], ['preserved'])
        self.assertIn('恢复误改区域', result['prompt'])
        self.assertNotIn(r['prompt'], result['prompt'])

    def test_preserve_source_text_or_require_exact_text(self):
        brief = dict(subject='店面', level='L2', ratio='4:5', source_image='门店原图',
                     edit='只把门框改成浅蓝色')
        obs = dict(locks=True, focus=True, evidence=dict(edit='门框已由黑转浅蓝', preserved='门头的字和两侧招贴原样保留'))
        r = build(brief)
        self.assertNotIn('text', assess(r, obs)['expected'])
        self.assertEqual(assess(r, obs)['state'], 'pass')
        for target in ('', '春分'):
            r = build(dict(brief, text=target))
            self.assertEqual(assess(r, obs)['unknown'], ['text'])
            self.assertEqual(assess(r, dict(obs, text='冬至'))['failed'], ['text'])
            self.assertEqual(assess(r, dict(obs, text=target))['state'], 'pass')
        r = build(dict(brief, product=dict(model='招牌样品')))
        self.assertIn('contact', assess(r, obs)['unknown'])
        obs['evidence']['edit'] = False
        self.assertIn(brief['edit'], assess(r, obs)['prompt'])

    def test_series_per_frame(self):
        r = recipe('03-night.json', intent='series', shot=2)
        obs = dict(self.base, identity=True, contact=True, text='')
        self.assertCountEqual(assess(r, obs)['unknown'], ['continuity', 'variation'])
        obs['evidence'] = dict(continuity='与第一张同为短发、圆框眼镜', variation='由第一张远景切至摘眼镜的手部近景')
        self.assertEqual(assess(r, obs)['state'], 'pass')
        obs['evidence']['continuity'] = False
        self.assertEqual(assess(r, obs)['failed'], ['continuity'])
        self.assertIn('只恢复本张', assess(r, obs)['prompt'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
