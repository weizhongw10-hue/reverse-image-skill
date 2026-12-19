"""Run offline with python3 -B scripts/test_art_direction.py."""
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from direct import ROOT, build
from preview import artwork
from reference_usage import count
from review import assess


def cover():
    return json.loads((ROOT/'examples/07-chongqing.json').read_text(encoding='utf-8'))


def shoe():
    return dict(subject='球场起跳', source_image='图一为商品，图二借低机位',
                fusion=dict(join='起跳的鞋底离开跑道', proof='落地影子和鞋之间透出一道光'),
                product=dict(model='样品 A 型跑鞋', reference='图一的实物',
                             features='红鞋侧面拼缝与气垫按实物保留'),
                lettering=dict(form='座位拼出的宽体字', relation='白色座椅沿看台透视排列'),
                text='RUN', camera='跑道上仰望', scene='蓝色看台', action='起跳')


class Design(unittest.TestCase):
    def test_cover(self):
        b = cover()
        r = build(b)
        self.assertEqual(r['typography']['name'], b['lettering']['form'])
        self.assertEqual(r['title_relation'], b['lettering']['relation'])
        self.assertNotIn('发顶', r['prompt'])
        self.assertIn('place', r['checks'])
        self.assertNotIn('product', r['checks'])

    def test_scene_without_people(self):
        r = build(dict(subject='海岸灯塔', subject_kind='landmark', medium='illustration',
                       palette='浅灰和雾蓝', avoid=['剪影', '人影'], text=''))
        self.assertEqual(r['palette']['roles'], '浅灰和雾蓝')
        self.assertIsNone(r['typography'])
        self.assertNotIn('lettering', r['checks'])
        self.assertNotIn('发梢', r['prompt'])
        self.assertNotIn('<ellipse', artwork(r,1))

    def test_position(self):
        b = cover()
        b.update(title_xy=[.1,.78], focus_xy=[.4,.2])
        r = build(b)
        self.assertEqual(r['title_xy'], b['title_xy'])
        self.assertEqual(r['focus_xy'], b['focus_xy'])
        self.assertIn('x="40" y="421', artwork(r, 1))
        self.assertIn('78%',r['prompt'])
        for bad in [[False,0], [3,.2], '左边', [0]]:
            with self.assertRaises(ValueError):
                build(dict(b, title_xy=bad))

    def test_explicit_vertical(self):
        r = build(dict(cover(), vertical_text=True, title_xy=[.75,.2],
                       lettering={'form':'窄体篆书','relation':'右侧石墙沿砖缝排字'}))
        self.assertTrue(r['vertical_text'])
        self.assertEqual(r['title_xy'], [.75,.2])
        self.assertIn('石墙',r['title_relation'])
        self.assertEqual(artwork(r,1).count('<text '),2)

    def test_transfer(self):
        b = shoe()
        r = build(b)
        self.assertEqual(r['level'], 'L3')
        self.assertEqual(r['subject_kind'], 'product')
        self.assertEqual(r['source_image'], b['source_image'])
        self.assertIn(b['fusion']['proof'], r['prompt'])
        self.assertIn(b['product']['features'], r['prompt'])
        self.assertIn('product', r['checks'])
        self.assertIn('junction', r['checks'])
        self.assertNotIn('发顶', r['prompt'])
        self.assertNotIn('宋体', r['prompt'])
        self.assertNotIn('皮肤保留自然纹理', r['prompt'])

    def test_incomplete(self):
        for kw in [dict(text=''), dict(source_image=''), dict(product={}),
                   dict(fusion={'join':'手部'}), dict(lettering={'form':'黑体'})]:
            with self.assertRaises(ValueError):
                build({**shoe(), **kw})

    def test_protected_edit(self):
        r = build(dict(shoe(), level='L2', ratio='3:4', edit='仅修正右侧鞋带'))
        self.assertEqual(r['route'], 'preserve')
        self.assertNotIn('checks', r)
        self.assertNotIn('座位拼出', r['prompt'])
        self.assertNotIn('落地影子', r['prompt'])

    def test_cover_edit_defaults_to_local(self):
        brief = dict(subject='帆船', intent='cover', source_image='图一作为底图',
                     edit='只改帆的颜色', level='L2', ratio='3:4')
        self.assertNotIn('framing_hint', build(brief))
        self.assertIn('framing_hint', build(dict(brief, local_only=False)))
        for bad in (dict(local_only='false'), dict(source_image=' '), dict(edit=' ')):
            with self.assertRaises(ValueError):
                build(dict(brief, **bad))

    def test_anonymous_case_ids_stay_out_of_prompts(self):
        brief = dict(subject='夜航', identity='图一作为身份图', ip_cases={'identity':'case_007'})
        result = build(brief)
        self.assertNotIn('case_007', result['prompt'])
        self.assertEqual(result['ip_cases'], brief['ip_cases'])
        for bad in ('', 'subdir/pic.png', 'image:1', 'A' * 65):
            with self.assertRaises(ValueError):
                build(dict(brief, ip_cases={'identity': bad}))

    def test_portrait_and_print(self):
        portrait = build(dict(subject='读者', intent='cover', identity='图一的五官'))
        self.assertEqual(portrait['subject_kind'], 'portrait')
        self.assertIn('皮肤保留自然纹理', portrait['prompt'])
        r = build(dict(subject='印刷海报',medium='print',text='海岸'))
        self.assertNotEqual(r['typography']['id'], 'type_scene')
        self.assertTrue(r['inks'])

    def test_no_shortcut(self):
        r = build(cover())
        obs = dict(locks=True, style=True, focus=True, quiet=True, text='重庆')
        self.assertEqual(assess(r,obs)['state'], 'unverified')
        obs['evidence'] = {k:True for k in r['checks']}
        self.assertEqual(assess(r,obs)['state'], 'unverified')
        obs['evidence'] = dict(thumbnail='红字与车厢并列', material='吊架有暖反光',
                               place='楼房间露出索道与江岸', lettering='两字吊在钢缆上')
        self.assertEqual(assess(r,obs)['state'], 'pass')
        obs.update(text='重床', correction='只改广字头下面的部分')
        result = assess(r,obs)
        self.assertEqual(result['failed'], ['text'])
        self.assertIn('重庆',result['prompt'])
        self.assertIn(obs['correction'],result['prompt'])
        self.assertNotIn(r['scene'],result['prompt'])
        obs['evidence']['place'] = False
        self.assertEqual(assess(r,obs,1)['state'],'report')
        self.assertNotIn('prompt',assess(r,obs,1))

    def test_reuse_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            first, other, duplicate = [p/i for i in ('a', 'b', 'copy')]
            first.write_bytes(b'one')
            other.write_bytes(b'two')
            duplicate.write_bytes(first.read_bytes())
            db = p/'uses.sqlite'
            self.assertEqual(len(count(db, [first,duplicate], '1')), 1)
            with self.assertRaises(ValueError):
                count(db, [other], '1')
            self.assertEqual(count(db,[duplicate],'2')[0]['remaining'], 0)
            with self.assertRaises(ValueError):
                count(db,[other,first],'3')
            self.assertEqual(count(db,[other])[0]['remaining'], 2)
            self.assertEqual(count(db,[first])[0]['submissions'], ['1','2'])

    def test_parallel_reservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            im = p/'sample'
            im.write_bytes(b'one')
            def reserve(i):
                try:
                    count(p/'log.sqlite', [im], str(i))
                    return True
                except ValueError:
                    return False
            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(sum(pool.map(reserve,range(6))), 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
