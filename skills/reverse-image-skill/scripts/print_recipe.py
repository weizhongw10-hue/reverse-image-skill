"""Reproducible print separation from the mono-color ink and imperfection catalogs."""
import hashlib
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "design-system"
COLORS = json.loads((DATA / "colors.json").read_text(encoding="utf-8"))
MARKS = json.loads((DATA / "imperfections.json").read_text(encoding="utf-8"))
INK = {x["id"]: x for x in COLORS["inks"]}
PAPER = {x["id"]: x for x in COLORS["substrates"]}
PALETTE = {x["id"]: x for x in COLORS["palettes"]}
NAMES = dict(zip(
    "钴蓝 皇家蓝 植物绿 薄荷绿 陶土橙 信号红 茄紫 炭黑 粉蓝 牛血红 电光蓝 碳黑 暖炭黑 群青 安全橙 青蓝 砖红 橘橙 石板蓝".split(),
    ("ink_" + n for n in ("cobalt royal_blue botanical_green mint_green terracotta signal_red aubergine charcoal "
                           "powder_blue oxblood electric_blue carbon mint_charcoal ultramarine safety_orange cyan brick_red tangerine slate_blue").split())))
ALIASES = {**NAMES, **{x["name"].lower(): i for i, x in INK.items()},
           **{c:"ink_"+i for c,i in zip("蓝绿橙红紫黑", "cobalt botanical_green terracotta signal_red aubergine charcoal".split())}}
ALIASES.update({k:ALIASES[v] for k,v in zip("blue green orange red purple black".split(),"蓝绿橙红紫黑")})
PAPER_NAMES = {"substrate_neutral_white": "中性白", "substrate_cool_gray": "冷灰", "substrate_pale_beige": "浅米色"}
BLACK = {"ink_charcoal", "ink_carbon", "ink_mint_charcoal"}


def _infer_inks(b, topic, style, layout):
    # Read explicit color phrases from the style field. A red umbrella is not a red printing plate.
    explicit = b.get("inks")
    if explicit is not None:
        if not isinstance(explicit, list) or not 1 <= len(explicit) <= 2:
            raise ValueError("印刷 inks 须有一到两种不同油墨")
        if not all(isinstance(i, str) and i in INK for i in explicit) or len(set(explicit)) != len(explicit):
            raise ValueError("未知或重复的油墨 ID，请查 colors.json")
        return explicit
    if b.get("palette"):
        return PALETTE[b["palette"]]["ink_ids"]
    if re.search(r'三种油墨|三色印刷|四色印刷', style+topic):
        raise ValueError("本印刷分支最多两种油墨，请指定一到两色或改用插画分支")
    rx = '|'.join(map(re.escape, sorted(ALIASES, key=len, reverse=True)))
    # A free-form subject only contributes color in a print instruction, not by mere proximity.
    phrases = re.findall('('+rx+')(?:色)?(?=单色|孔版|印刷|油墨|墨水|版画|网点|照片和黑色正文)', topic)
    pairs = re.findall('('+rx+')(?:色)?(?:和|与|配|及|＋|\\+|照片和)('+rx+')(?:色)?(?=印刷|叠印|油墨|双色|正文|做|[,，。]|$)',topic)
    found = re.findall(rx, re.sub(r'白纸|白底|灰纸|冷灰|米色纸|米白纸', '', style))
    if not found:
        joined=re.search(r'(蓝橙|橙蓝|绿黑|蓝黑|红黑|红蓝|蓝红)(?:双色|印刷|油墨|叠印|孔版)',topic)
        if joined:
            found=list(joined.group(1))
    if not found:
        found = list(pairs[0]) if pairs else phrases
    ids = list(dict.fromkeys(ALIASES[k] for k in found))
    if len(ids)>2:
        raise ValueError("印刷颜色不明确，请用 inks 指定一到两种墨色")
    if ids == ['ink_terracotta','ink_cobalt'] and '陶土橙' not in found:
        ids.reverse()
    if ids == ["ink_botanical_green", "ink_charcoal"] and not any(k in found for k in ["植物绿","炭黑"]):
        ids = ["ink_mint_green", "ink_mint_charcoal"]
    if ids:
        return ids
    if re.search(r'单色|单墨|一色印刷|monochrome|one.ink',style+' '+topic):
        return ["ink_cobalt"]
    for pattern,key in [('滑板|城市骑行|运动会|轮滑|叠印拼贴|overprint_collage','ultramarine_safety_orange'),
                        ('植物|蕨类|书店|档案|archival_plate','botanical_oxblood'),
                        ('建筑|设计展|展览|研究报告','charcoal_signal_red'),
                        ('观察日志|长文|editorial_journal','mint_charcoal'),
                        ('重复物件|阵列|object_field','cyan_brick_red')]:
        if re.search(pattern,topic+' '+layout):
            return PALETTE['palette_'+key]['ink_ids']
    return PALETTE[COLORS['defaults']['palette_id']]['ink_ids']


def _paper(b, topic, style, avoid):
    key = b.get('substrate')
    if key is not None and (not isinstance(key,str) or key not in PAPER):
        raise ValueError("未知纸色 ID，请查 colors.json")
    choices = [key] if key else []
    if not key:
        for pat,ident in [('米色纸|米白纸|米色底','pale_beige'),('冷灰|灰底','cool_gray'),('白纸|白底','neutral_white')]:
            if re.search(pat,style):
                choices.append('substrate_'+ident)
        if re.search('建筑|科技|技术|高楼',topic):
            choices.append('substrate_cool_gray')
        elif re.search('旅行|食物|餐饮|档案|旧纸|复古|亲密',topic+' '+style):
            choices.append('substrate_pale_beige')
        choices += [COLORS['defaults']['substrate_id'], *PAPER]
    for ident in choices:
        if not re.search({'substrate_neutral_white':'白纸|白底|中性白','substrate_pale_beige':'米色|米白|泛黄|黄纸','substrate_cool_gray':'冷灰|灰底|灰纸'}[ident],avoid):
            return dict(PAPER[ident])
    raise ValueError("纸色与排除项冲突")


def _effects(seed, tactile, one, process, avoid):
    if re.search('瑕疵|所有纹理|印刷误差',avoid):
        return []
    options = {
        'ink_density': ('图像大色块墨量起伏', '墨量|墨色不均'),
        'dry_edge': ('外轮廓边缘干墨断续', '干墨|破边|破损'),
        'halftone_drift': ('图像网点疏密变化', '网点|半调'),
        'registration_drift': ('同色二次压印偏移' if one else '图像版套印偏移', '套印|错位|偏移|重影'),
        'broken_gesture': ('一条局部手绘线断开', '手绘|线条|划线|批注')}
    rules=MARKS["selection"]
    low,high=rules["material_effect_count" if tactile else "contemporary_effect_count"]
    target=low+int(seed[:6],16)%(high-low+1)
    result=[]
    rank=lambda e: hashlib.sha256((seed+e["id"]).encode()).hexdigest()
    for e in sorted(MARKS["effects"],key=rank):
        if len(result)>=target:
            break
        key=e["id"].removeprefix("imperfection_")
        label,ban=options[key]
        if re.search(ban,avoid) or (key=='halftone_drift' and not re.search('网点|半调|孔版|halftone',process)):
            continue
        field=next(k for k in e if k in ('gap_percent','range_percent','range_mm'))
        lo,hi=e[field]
        amount=lo+int(rank(e)[-6:],16)%(hi-lo+1)
        unit='mm' if field=='range_mm' else '%'
        result.append(dict(id=e['id'],value=amount,unit=unit,application=label))
    return result


def resolve(b, layout):
    topic=(b.get('subject','')+' '+b.get('theme','')).lower()
    style=(b.get('style','')+' '+b.get('process','')).lower()
    avoid=' '.join(b.get('avoid',[]))
    if 'palette' in b and (not isinstance(b['palette'],str) or b['palette'] not in PALETTE):
        raise ValueError('未知配色 ID，请查 colors.json')
    ids=_infer_inks(b,topic,style,layout)
    if b.get('palette') and PALETTE[b['palette']]['ink_ids']!=ids:
        raise ValueError('palette 与 inks 指定的版色不一致')
    single=len(ids)==1
    if not single and re.search('单墨|单色|monochrome|one.ink',style):
        raise ValueError('单色要求与两种油墨冲突')
    if single and re.search('双色|two.ink|duotone',style):
        raise ValueError('双色要求需提供两种油墨')
    pair=next((p for p in PALETTE.values() if ids==p['ink_ids']),None)
    pid=pair['id'] if pair else '+'.join(ids)
    mode=pair['mode'] if pair else ('pure one-ink' if single else 'chromatic + black' if BLACK.intersection(ids) else 'complementary duotone')
    if single and layout=='composition_overprint_collage':
        raise ValueError('单色不能使用两版交叠构图，请换版式或指定两种墨色')
    if not single and (layout=='composition_overprint_collage' or re.search('叠印|overprint',style)):
        mode='overprint duotone'
    if mode=='overprint duotone' and re.search('叠印|油墨交叠',avoid):
        mode='complementary duotone'
    paper=_paper(b,topic,style,avoid)
    seed=hashlib.sha256(json.dumps([b['subject'],b.get('text',''),pid,layout],ensure_ascii=False).encode()).hexdigest()[:16]
    tactile=b.get('tactile',bool(re.search('粗粝|粗糙|做旧|复古|触感|vintage',style)))
    if re.search('复古|做旧|粗糙|粗粝',avoid):
        tactile=False
    process=b.get('process') or ('平整实色分版，亮部露纸' if re.search('网点|半调',avoid) else
                                '孔版印刷，粗网点表现层次' if tactile else '干净分版，中等网点表现明暗')
    effects=_effects(seed,tactile,single,process,avoid)
    prompt=PAPER_NAMES[paper['id']]+'纸 '+paper['hex']+'，高光透出纸色。'
    inks=[]
    low,high=COLORS['defaults']['dominant_percent']
    primary=(low+high+1)//2
    for i,ident in enumerate(ids):
        name=next(k for k,v in NAMES.items() if v==ident)
        pct=100 if single else primary if i==0 else 100-primary
        if single:
            role='全图只用此墨，以疏密分出层次'
        elif i==0:
            role='承载主体大形与主要明暗'
        elif ident in BLACK:
            role='只印提供的文字与精细轮廓' if b.get('text') else '只印精细轮廓和最深阴影'
        else:
            role='只强调焦点处的一处形体，不在其他区域零散点缀'
        if name in avoid or name[-1]+'色' in avoid or INK[ident]['hex'].lower() in avoid.lower():
            raise ValueError('油墨与排除项冲突，请指定其他配色')
        ink=dict(INK[ident],role=role,percent=pct)
        inks.append(ink)
        prompt+=f"{name} {ink['hex']} 占着墨面积约 {pct}%，{role}。"
    if mode=='overprint duotone':
        prompt+='只在焦点处交叠两版，交界自然加深。'
    if not single:
        prompt+='禁止第三种墨色。'
    prompt+=process+'。'
    if effects:
        prompt+='、'.join(e["application"]+str(e['value'])+e['unit'] for e in effects)+'。不影响关键轮廓和文字清晰度。'
    else:
        prompt+='保持边界干净。'
    return dict(prompt=prompt,inks=inks,palette=pid,mode=mode,substrate=paper,process=process,effects=effects,seed=seed)
