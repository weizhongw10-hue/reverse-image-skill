"""Behavioral tests of computed recipes. Run from any directory with Python 3.9+."""
import json, unittest
from direct import ROOT,build,load
from review import assess

def ex(n):
    return json.loads(next((ROOT/'examples').glob('%02d-*.json'%n)).read_text(encoding='utf-8'))
def plan(n,**attrs):
    return build({**ex(n),**attrs})

class Recipes(unittest.TestCase):
    def test_all_layouts(self):
        for c in load('compositions')['compositions']:
            for mood in ('relaxed','balanced','assertive'):
                r=plan(2,layout=c['id'],mood=mood)
                self.assertLessEqual(r['dominant_percent']+r['empty_percent'],100)
                for bounds in [c['empty_paper_percent'],r['rhythm']['empty_paper_percent'],[25,55]]:
                    self.assertTrue(bounds[0]<=r['empty_percent']<=bounds[1])
                self.assertNotEqual(r['focus_xy'],r['quiet_xy'])
    def test_palette_coverage(self):
        for p in load('colors')['palettes']:
            r=build(dict(subject='图版',medium='print',palette=p['id']))
            self.assertEqual([i['id'] for i in r['inks']],p['ink_ids'])
            self.assertEqual(sum(i['percent'] for i in r['inks']),100)
            for i in r['inks']: self.assertIn(i['hex'],r['prompt'])
    def test_independent_inks(self):
        for ink in load('colors')['inks']:
            r=plan(1,inks=[ink['id']])
            self.assertEqual([i['hex'] for i in r['inks']],[ink['hex']])
    def test_stability(self):
        r=plan(2)
        self.assertEqual(r,plan(2))
        self.assertNotEqual(r['seed'],plan(2,text='新的标题')['seed'])
        self.assertIn(len(r['effects']),(2,3))
        self.assertTrue(15<=r['inks'][1]['percent']<=30)
    def test_carriers(self):
        for c in load('carriers')['carriers']:
            self.assertEqual(plan(4,carrier=c['id'])['ratio'],c['ratios'][0])
        self.assertEqual(plan(4,ratio='4:5')['ratio'],'4:5')
    def test_output_text(self):
        self.assertIsNone(plan(3)['typography'])
        self.assertEqual(plan(4)['typography']['id'],'type_cultural_grotesk')
        self.assertIn('穿过晚风',plan(2)['prompt'])
        self.assertEqual(plan(6)['typography']['id'],'type_rotated_display')
    def test_one_ink(self):
        r=plan(1)
        self.assertEqual(r['layout'],'composition_archival_plate')
        self.assertEqual(r['inks'][0]['hex'],'#008A4B')
        self.assertEqual(len(r['inks']),1)
    def test_photo(self):
        r=plan(3)
        self.assertNotIn('inks',r)
        self.assertNotIn('油墨',r['prompt'])
        self.assertGreater(len(r['candidates']),1)
        self.assertNotEqual(r['scene'],plan(3,avoid=['面馆'])['scene'])
    def test_photo_overrides(self):
        r=plan(3,scene='山脊',action='整理帽檐',camera='低机位',light='阴天',palette='仅灰色')
        for s in ['山脊','整理帽檐','低机位','阴天','仅灰色']: self.assertIn(s,r['prompt'])
    def test_series(self):
        shots=[plan(3,intent='series',shot=i) for i in (1,2,3)]
        self.assertEqual(len({r['camera'] for r in shots}),3)
        self.assertEqual(len({r['action'] for r in shots}),3)
        self.assertEqual(len({r['palette']['id'] for r in shots}),1)
    def test_preserve(self):
        self.assertEqual(plan(5)['route'],'preserve')
        self.assertNotIn('layout',plan(5))
        self.assertIn('图二',plan(5)['prompt'])
        r=plan(5,level='L2',intent='cover',edit='改成横版封面',ratio='16:9',local_only=False)
        self.assertIn('framing_hint',r)
        self.assertNotIn('scene',r)
    def test_refuse_invalid_plan(self):
        for n,kw in [(1,{'inks':['ink_cobalt']*3}),(2,{'empty_percent':80}),(1,{'abstract':True}),(6,{'changes':['换色']*4}),(3,{'identity':'','needs_identity':True}),(4,{'type':'type_unknown'}),(3,{'ratio':'0:1'})]:
            with self.assertRaises(ValueError):plan(n,**kw)
    def test_review(self):
        r=plan(1)
        obs=dict(locks=True,style=True,focus=True,quiet=True,text='field note 07',ink_count=1,empty_percent=43)
        self.assertEqual(assess(r,obs)['state'],'pass')
        self.assertEqual(assess(r,{})['state'],'unverified')
        obs.update(ink_count=2)
        revised=assess(r,obs)
        self.assertEqual(revised['failed'],['ink_count'])
        self.assertTrue(revised['prompt'].startswith(r['prompt']))
        self.assertEqual(assess(r,obs,1)['state'],'report')
        self.assertNotIn('prompt',assess(r,obs,1))
    def test_source_subset(self):
        # Structured inputs drawn from upstream prompts. Compare only observable pre-render fields.
        cases=json.loads((ROOT/'evals/mono-color.json').read_text(encoding='utf-8'))['evals']
        for num,fields in [(1,{}),(2,dict(source_image='图一人像',intent='portrait')),(3,{}),(4,{}),(5,{}),(6,dict(intent='journal')),(7,{}),(9,{}),(11,{}),(12,{}),(13,dict(abstract=True,anchors=['方帆','船身'])),(14,{}),(15,{}),(16,dict(intent='cover'))]:
            with self.subTest(source=num):
                case=cases[num-1];expected=case['assertions']
                r=build(dict(subject=case['prompt'],medium='print',text=expected['exact_text'] or '',**fields))
                self.assertEqual(r['ratio'],expected['ratio'])
                self.assertEqual(r['layout_name'],expected['layout'])
                self.assertEqual([i['hex'] for i in r['inks']],expected['ink_hexes'])
if __name__=='__main__':unittest.main(verbosity=2)
