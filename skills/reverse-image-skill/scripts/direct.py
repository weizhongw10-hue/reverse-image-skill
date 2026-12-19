"""Convert an observed, structured brief into a repeatable design and a render prompt."""
import argparse, json, re, sys
import art_direction
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def load(key):
    return json.loads((ROOT/'design-system'/(key+'.json')).read_text(encoding='utf-8'))

def pick(name,key,ident):
    for item in load(name)[key]:
        if item['id']==ident:
            return item
    raise ValueError('未知 %s ID %s' % (name,ident))

def layout_for(b):
    if b.get('layout'):
        return b['layout']
    topic=b['subject']+' '+b['theme']
    intent=b['intent']
    rules=[
      (intent=='event' or re.search('日程|聚会|公告|会议|活动通知|派对|(?i:party)|日期保持',topic),'ruled_information'),
      (intent=='archive' or re.search('植物|蕨类|标本图谱|档案图版',topic),'archival_plate'),
      (intent=='repeat' or re.search('阵列|重复排|反复排列',topic),'object_field'),
      (intent=='overprint' or re.search('交叉|相交|叠印拼贴',topic),'overprint_collage'),
      (b.get('source_image') and not b.get('abstract') and intent in ('portrait','cover'),'image_field'),
      (intent=='specimen','specimen_annotation'),
      (intent=='journal','editorial_journal'),
      (b['text'] and (intent=='declaration' or (intent=='poster' and b.get('type_led',True))),'type_declaration')]
    return 'composition_'+next((value for flag,value in rules if flag),'editorial_cover')

def voice(b):
    if not b['text']:
        return None
    custom = art_direction.scene_type(b)
    if custom:
        return custom
    topic=b['theme']+' '+b['subject']
    roles=[(b['intent']=='event','condensed_civic'),(re.search('音乐|乐队|时尚|唱片|骑行|舞蹈|当代',topic),'cultural_grotesk'),
           (re.search('日历|研究|建筑|数据|时间表',topic),'programmatic'),(b['intent']=='declaration','typographic_object'),
           (b.get('vertical_text'),'rotated_display')]
    kind=b.get('type') or 'type_'+next((v for k,v in roles if k),'literary')
    if kind=='type_handwritten_interjection':
        raise ValueError('手写只用于附注，主标题请选其他字体角色')
    return pick('typography','roles',kind)

def typography(b,r):
    t=r['typography']
    if not t:
        if b.get('product') or b.get('subject_kind') == 'product':
            return '不另加标题、标签或水印，实物本身的标识依照商品参考与用户指定保留项处理。'
        return '无字。画面不加标题、标签、标志或水印。'
    if b.get('lettering'):
        r['title_relation'] = b['lettering']['relation'].rstrip('。')
    elif b.get('title_relation'):
        r['title_relation'] = b['title_relation'].rstrip('。')
    if b.get('vertical_text') or t['id']=='type_rotated_display':
        r['vertical_text']=True
        if not (b.get('lettering') or b.get('title_relation')):
            r['title_relation']='标题沿空白侧排布，避开主体的辨识特征'
        r['title_relation']+='，竖排，中文逐字直立'
        r['title_xy']=[0.10,0.11]
    prefix='实物标识按原型保留，额外的设计文字只排 ' if b.get('product') else '画面只排以下原文，逐字保留为 '
    s=prefix+json.dumps(b['text'],ensure_ascii=False)+'。'
    if 'title_xy' in b:
        r['title_xy']=b['title_xy']
        x,y=b['title_xy']
        s+='起笔位置约在距左 %.0f%%、距上 %.0f%% 处。'%(100*x,100*y)
    s+=r.get('title_relation','标题放在背景细节最少的一侧，避开眼睛和动作接触点')+'。'
    notes={'type_literary':'柔和的传统衬线字，中文取宋体骨架，按语义自然断行',
           'type_cultural_grotesk':'宽体几何无衬线字，收紧相邻字的空隙，保留完整字形',
           'type_condensed_civic':'粗窄黑体，分行对齐，日期小一级',
           'type_programmatic':'中等字重的模块化黑体，数字等宽，信息按列对齐',
           'type_rotated_display':'选择剪影清楚的字形，辅助信息保持水平',
           'type_typographic_object':'字形放大为画面中心，仅局部越出版边，原文仍清楚可读'}
    s+=(t['name'].rstrip('。') if t['id']=='type_scene' else notes[t['id']])+'。'
    if '\n' in b['text'] and t['id']=='type_scene':
        s+='沿用原文断行，辅助信息依附同一视觉轴。'
    elif '\n' in b['text']:
        s+='辅助字采用 '+t['support']+'，主次字号比 '+t['scale_ratio']+'。'
    if b.get('aside'):
        r['aside']=b['aside']
        r['secondary']=pick('typography','roles','type_handwritten_interjection')
        s+='另将附注 '+json.dumps(b['aside'],ensure_ascii=False)+' 以一处手写小字点出，不承载事实数据。'
    return s

def print_plan(b,profile):
    import print_recipe
    c=pick('compositions','compositions',layout_for(b))
    key=c['id']
    if not b['text'] and key=='composition_type_declaration':
        raise ValueError('文字主导版式需要原文，无字时改用图像版式')
    stage,quiet,title,xy,qxy,txy=load('staging')[key]
    if not b['text']:
        stage=stage.replace('，细线把事实信息收在同一条带内','，沿主体外轮廓形成一条视觉轴').replace('下部保留可阅读的列宽','下部保持疏朗')
    lo,hi=c['empty_paper_percent']
    l,h=profile['empty_paper_percent']
    lower,upper=max(lo,l,25),min(hi,h,55)
    goal={'relaxed':40,'balanced':35,'assertive':27}[b['mood']]
    empty=b.get('empty_percent',max(lower,min(upper,goal)))
    if not lower<=empty<=upper:
        raise ValueError('所选版式与节奏允许留白 %s–%s%%，请改版式或比例'%(lower,upper))
    a,z=c['dominant_subject_percent']
    dominant=max(a,min(z,100-empty))
    if dominant+empty>100:
        raise ValueError('主体与留白面积冲突')
    xy=b.get('focus_xy',xy)
    qxy=b.get('quiet_xy',qxy)
    p=print_recipe.resolve(b,key)
    p['material']=p.pop('prompt')
    p.update(empty_bounds=[lower,upper],layout=key,layout_name=c['layout'],composition=c,empty_percent=empty,dominant_percent=dominant,
             focus=b.get('focus') or stage,quiet=b.get('quiet') or quiet,focus_xy=xy,quiet_xy=qxy,title_xy=txy,title_relation=title)
    if b.get('abstract'):
        if not 2<=len(b.get('anchors',[]))<=4:
            raise ValueError('抽象转译需要从参考图确认 2–4 个辨识锚点')
        p['focus']+='。用第一个锚点做主色块、第二个做结构轮廓，其余归为重复节奏。纸白从形体内部贯穿，删去背景细节'
    return p

def build(data):
    if not isinstance(data, dict):
        raise ValueError('请提供 JSON 对象')
    for key in ('local_only', 'vertical_text', 'needs_identity', 'abstract', 'tactile', 'type_led'):
        if key in data and type(data[key]) is not bool:
            raise ValueError(key+' 应为布尔值')
    for key in ('subject','theme','text','identity','edit','source_image','scene','action','title_relation','aside','ratio'):
        if key in data and not isinstance(data[key], str):
            raise ValueError(key+' 应为字符串')
    b=art_direction.prepare(data)
    if not str(b.get('subject') or '').strip():
        raise ValueError('缺少主体 subject')
    for k,default in [('theme',''),('medium','photo'),('level','L4'),('text',''),('avoid',[]),('anchors',[]),('shot',1)]:
        b.setdefault(k,default)
    for k in ('anchors','avoid','changes','locks'):
        if not isinstance(b.get(k,[]),list) or not all(isinstance(t,str) for t in b.get(k,[])):
            raise ValueError(k+' 应为字符串数组')
    if b['medium'] not in ('print','photo','illustration') or b['level'] not in ('L1','L2','L3','L4'):
        raise ValueError('无效的媒介或模式')
    if b.get('needs_identity') and not b.get('identity', '').strip():
        raise ValueError('先取得可用的人物参考图并注明其身份分工')
    if b.get('aside') and not b['text']:
        raise ValueError('无字画面不能另加手写附注')
    isprint=b['medium']=='print'
    b.setdefault('intent','poster' if isprint else 'portrait')
    topic=b['subject']+' '+b['theme']
    b.setdefault('mood','assertive' if b['intent']=='declaration' else 'balanced' if b['intent'] in ('event','journal','object','archive') else 'relaxed')
    profile=pick('rhythm','profiles','tension_'+b['mood'])
    carrier=b.get('carrier')
    if not carrier and re.search('唱片|音乐封面|专辑封面',topic):
        carrier='carrier_record_sleeve'
    carrier=pick('carriers','carriers',carrier) if carrier else None
    if b['level'] in ('L1','L2') and not b.get('ratio'):
        raise ValueError('请先读取目标画幅或样图比例，避免默认裁切')
    b.setdefault('ratio',carrier['ratios'][0] if carrier else ('1:1' if b['intent']=='avatar' else '3:4'))
    if not re.fullmatch(r'[1-9]\d*(?:\.\d+)?:[1-9]\d*(?:\.\d+)?',b['ratio']):
        raise ValueError('比例应为宽:高')
    r={k:b[k] for k in ('subject','theme','text','level','ratio','intent','medium','mood','shot')}
    if 'ip_cases' in b:
        refs=b['ip_cases']
        if not isinstance(refs,dict) or not refs or set(refs)-{'identity','style'}:
            raise ValueError('ip_cases 只接受 identity 和 style 对应的案例编号')
        if 'identity' in refs and not b.get('identity'):
            raise ValueError('请先查看案例中的 IP 图并注明身份分工')
        if 'style' in refs and not (b.get('anchors') or b.get('source_image')):
            raise ValueError('请先查看已认可的成图并记录可迁移的设计关系')
        if any(not isinstance(v,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',v) for v in refs.values()):
            raise ValueError('ip_cases 使用 1 到 64 位匿名编号，以字母或数字开头，只允许英文字母、数字、下划线、连字符')
        r['ip_cases']=dict(refs)
    r['output']=b.get('output','image')
    r['carrier']=carrier
    r['anchors']=b['anchors']
    r['avoid']=b['avoid']
    r['identity']=b.get('identity','')
    r['locks']=b.get('locks',[])
    if 'contact_required' in b:
        if type(b['contact_required']) is not bool:
            raise ValueError('contact_required 应为布尔值')
        r['contact_required']=b['contact_required']
    parts=[b['ratio']+'，'+{'print':'正面印刷设计','photo':'摄影','illustration':'插画'}[b['medium']]+'。主体为'+b['subject']+'。'+('主题为'+b['theme']+'。' if b['theme'] else '')]
    if b.get('identity'):
        parts.append('身份只取自'+b['identity']+'。保持脸型和五官比例，勿混入其他人物的脸。')
    if b.get('source_image'):
        parts.append('样图用途：'+b['source_image']+'。')
    if b['anchors'] or r['locks']:
        parts.append('保留：'+'、'.join(dict.fromkeys(b['anchors']+r['locks']))+'。')
    if b['level']=='L3' and not b.get('source_image'):
        raise ValueError('L3 需注明风格来源，纯主题请用 L4')
    if b['level']=='L3' and b.get('source_image') and not b.get('edit'):
        changes=b.get('changes',[])
        if not b.get('fusion') and len({v.strip().rstrip('。') for v in changes if v.strip()})<4:
            raise ValueError('风格迁移需明确四项不同的结构变化；仅调画幅请用 L2')
        r['changes']=changes
        if changes:
            parts.append('重构时'+'，'.join(c.rstrip('。') for c in changes)+'。')
        parts.append('不照搬风格样图的签名、文案或标志。')
    if b['level']=='L1' or b.get('edit') or b['level']=='L2':
        if not b.get('source_image', '').strip() or not b.get('edit',b.get('identity','') if b['level']=='L1' else '').strip():
            raise ValueError('用 source_image 说明底图用途，用 edit 写明具体修改项。L1 换人可用 identity 指定身份')
        r['edit']=b.get('edit') or '替换目标人物身份'
        r['text_explicit']='text' in data
        if b.get('product'):
            r['subject_kind']='product'
        elif b.get('subject_kind'):
            r['subject_kind']=b['subject_kind']
        elif data.get('intent') in ('portrait','avatar'):
            r['subject_kind']='portrait'
        parts.append('仅做以下修改：'+r['edit']+'。其余构图、动作、服装、光色和场景照原图保留。涉及扩图时沿原透视延展，保持原有比例与受光。')
        if b['level']=='L2' and not isprint and b['intent'] in ('avatar','cover') and b.get('local_only', True) is False:
            import portrait
            guide=portrait.resolve(b)
            r['framing_hint']={k:guide[k] for k in ('layout','quiet','title_relation','focus','focus_xy')}
            parts.append('适配画幅时，'+guide['focus']+'，'+guide['quiet']+'。')
            if b['text']:parts.append(guide['title_relation']+'。')
        if r['text_explicit']:
            parts.append('文字逐字保留为 '+json.dumps(b['text'],ensure_ascii=False)+'。' if b['text'] else '无字。')
        r['route']='preserve'
    else:
        r['route']='design'
        art_direction.plan(b,r,parts)
        r['rhythm']=profile
        r['typography']=voice(b)
        if carrier:
            signals=[s for s in carrier['required_signals'] if not re.search('date|metadata|caption|information',s) and (b['text'] or 'headline' not in s)]
            parts.append('载体 '+carrier['name']+'，保留 '+', '.join(signals)+'。只使用提供的事实和文字，不补造信息。避免 '+', '.join(carrier['forbidden_signals'])+'。')
        if isprint:
            r.update(print_plan(b,profile))
            parts.append(r['material'])
            parts.append('用宽度约 7% 的外边距组织版面，允许主形出血。让纸白穿过图像内部的高光或空隙，避免平均铺满、装饰性碎字和全幅染色。')
            parts.append('主体占画面约%d%%，视觉重点在横向%d%%、纵向%d%%附近。%s。约%d%%纸面留空，%s。'%(r['dominant_percent'],round(100*r['focus_xy'][0]),round(100*r['focus_xy'][1]),r['focus'],r['empty_percent'],r['quiet']))
            for k in ('scene','action','style'):
                if b.get(k): parts.append(b[k]+'。')
        else:
            import portrait
            plan=portrait.resolve(b)
            parts.append(plan.pop('prompt'))
            r.update(plan)
        parts.append({'relaxed':'把力量集中在一个局部，其他区域放松，保持主体反差。','balanced':'动作和阅读顺序清楚，其余细节退后。','assertive':'用一个强烈动作或形体主导，压低所有次要元素。'}[b['mood']])
        parts.append(typography(b,r))
    if b['avoid']:
        parts.append('排除：'+'、'.join(b['avoid'])+'。')
    r['prompt']='\n'.join(parts)
    return r

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('brief',help='UTF-8 JSON file, or - for stdin')
    a.add_argument('-o','--out',type=Path)
    a.add_argument('--prompt',action='store_true')
    opts=a.parse_args()
    try:
        data=json.loads(sys.stdin.read() if opts.brief=='-' else Path(opts.brief).read_text(encoding='utf-8'))
        result=build(data)
        out=result['prompt'] if opts.prompt else json.dumps(result,ensure_ascii=False,indent=2)
        if opts.out: opts.out.write_text(out+'\n',encoding='utf-8')
        else: print(out)
    except (ValueError,TypeError,KeyError,OSError) as exc:
        a.error(str(exc))
if __name__=='__main__':
    main()
