"""Render one or more direct.py outputs as a self-contained design contact sheet."""
import argparse
import json
import re
from html import escape
from pathlib import Path


def words(x):
    if isinstance(x, dict):
        return ' · '.join(words(v) for v in x.values() if v is not None)
    if isinstance(x, list):
        return ' / '.join(words(i) for i in x)
    return str(x) if x is not None else ''


def esc(x):
    return escape(words(x), quote=True)


def color(s, default):
    return s if isinstance(s, str) and re.fullmatch('#[a-fA-F0-9]{6}', s) else default


def coords(a, fallback):
    try:
        if not isinstance(a, list) or len(a) != 2:
            return fallback
        return [min(1, max(0, float(t))) for t in a]
    except (ValueError, TypeError):
        return fallback


def artwork(d, n):
    if d.get('route') == 'preserve':
        return '<div class="preserve">保留原图构图<br><small>按底图确定主体和留白位置</small></div>'
    inks = d.get('inks') or []
    colors = [color(i.get('hex'), '') for i in inks if isinstance(i, dict)]
    if not colors:
        colors = re.findall(r'#[0-9A-Fa-f]{6}\b', words(d.get('palette')))
    ink = colors[0] if colors and colors[0] else '#223F50'
    accent = colors[1] if len(colors)>1 and colors[1] else ink if colors else '#C76539'
    sub = d.get('substrate')
    paper = color(sub.get('hex') if isinstance(sub, dict) else sub, '#F7F3EB')
    try:
        a, b = map(float, str(d.get('ratio')).split(':'))
        r = min(4, max(.25, a/b))
    except (ValueError, ZeroDivisionError):
        r = .75
    w, h = round(540*r), 540
    m = min(w, h)
    def anchor(k, fallback):
        x,y = coords(d.get(k+'_xy'), fallback)
        return round(x*w), round(y*h)
    x,y = anchor('focus', [.62, .47])
    qx,qy = anchor('quiet', [.19,.22])
    tx,ty = anchor('title', [.09,.79])
    layout = words(d.get('layout'))
    title = words(d.get('text')).splitlines()
    topic = words(d.get('subject')) + words(d.get('theme'))
    def circle(cx,cy,r,c,props=''):
        return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}" {props}/>'
    pic = [f'<svg viewBox="0 0 {w} {h}" style="aspect-ratio:{w}/{h};--ratio:{w/h}" role="img" aria-label="构图示意"><rect width="100%" height="100%" fill="{paper}"/>',
           f'<defs><pattern id="p{n}" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.6" fill="{ink}"/></pattern></defs>']
    dot = f'url(#p{n})'
    pic += [f'<g transform="translate({x} {y}) scale({m/400})">']
    if 'object_field' in layout or 'specimen' in layout:
        for i,(cx,cy,radius) in enumerate([(0,0,92),(-135,58,48),(75,147,36),(-99,-120,30),(137,-86,61)]):
            if i>2 and 'specimen' in layout: break
            pic += [circle(cx,cy,radius,accent if not i else ink), circle(cx,cy,radius*.55,paper)]
    elif 'archival' in layout or re.search('蕨|植物|枝叶',topic):
        pic += [f'<rect x="-117" y="-146" width="234" height="292" fill="none" stroke="{ink}"/>',
                f'<g transform="rotate(17)" fill="{ink}"><path d="M 0 145 Q -14 30 0 -146" fill="none" stroke="{ink}" stroke-width="3"/>']
        for k in range(9):
            for sign in (-1,1):
                pic += [f'<path transform="translate(-6 {116-k*26}) scale({sign*(1.04-k*.075)} .85)" d="M0 0Q10 -42 92 -54Q70 -2 0 0"/>']
        pic += ['</g>']
    elif 'overprint' in layout or re.search('车轮|骑行|单车|自行车|唱片',topic):
        pic += [circle(28,39,137,'none',f'stroke="{ink}" stroke-width="34"'),
                f'<path d="M-90 97 L47 -95 L187 91 Z" fill="none" stroke="{ink}" stroke-width="9"/>',
                f'<path d="M-142 114L181 -150" stroke="{accent}" stroke-width="44" opacity=".87" style="mix-blend-mode:multiply"/>']
    elif 'type_declaration' in layout:
        pic += [f'<rect x="-85" y="8" width="155" height="165" fill="{dot}" transform="rotate(-16)"/>',circle(82,83,48,accent)]
    elif 'journal' in layout:
        pic += [f'<rect x="-126" y="-116" width="260" height="225" fill="{dot}"/>',circle(39,9,77,ink)]
    elif d.get('subject_kind') in ('landmark','product','scene','art'):
        pic += [f'<path fill="{dot}" d="M-400 220L-4 23L400 160V400H-400Z"/>',
                f'<rect x="-76" y="-80" width="152" height="165" fill="{ink}"/>',
                f'<path d="M-104 86L42 -94L109 -94L-32 86Z" fill="{accent}"/>']
    elif d.get('medium')=='photo' or d.get('identity') or re.search('肖像|人物|写真|自拍|女孩|男孩|青年',topic):
        pic += [f'<path fill="{dot}" d="M-400 148L410 -95V360H-400Z"/>',
                f'<path d="M-55 73 Q-160 86 -172 323L202 323Q150 95 49 77L31 15L-37 13Z" fill="{ink}"/>',
                f'<ellipse rx="70" ry="88" fill="{ink}"/>',
                f'<path d="M-28 -80Q-89 -24 -34 36L-56 49Q-96 -42 -28 -80Z" fill="{accent}"/>']
    else:
        pic += [circle(28,40,159,dot),f'<path fill="{ink}" d="M-132 78L24 -145L87 167L-95 144Z"/>',circle(82,-32,56,accent)]
    pic += ['</g>']
    if 'ruled' in layout:
        pic += [f'<path d="M{tx} {ty+13}H{w*.9}" stroke="{ink}" stroke-width="2"/>']
    if title and (d.get('vertical_text') or (d.get('typography') or {}).get('id')=='type_rotated_display'):
        chars=''.join(title)
        size=min(.094*m, (h*.86-ty)/(max(len(chars),1)*1.1))
        for j, char in enumerate(chars):
            pic.append(f'<text x="{tx}" y="{ty+(j+1)*size*1.1}" font-weight="800" font-size="{size}" fill="{ink}" stroke="{paper}" stroke-width="{max(1,size*.06)}" paint-order="stroke">{esc(char)}</text>')
    elif title:
        for j, line in enumerate(title[:3]):
            width = sum(1 if ord(c)>127 else .57 for c in line) or 1
            size = min(.19*m if 'type_declaration' in layout else .095*m, (w-tx-.04*w)/width)
            size = max(4, size*.90)
            pic += [f'<text x="{tx}" y="{ty+j*size*1.12}" font-weight="850" font-size="{size}" fill="{ink}" stroke="{paper}" stroke-width="{max(1,size*.045)}" paint-order="stroke">{esc(line)}</text>']
    pic += [f'<path d="M{w/3} 0V{h}M{w*2/3} 0V{h}M0 {h/3}H{w}M0 {h*2/3}H{w}" opacity=".15" stroke="{ink}" stroke-dasharray="3 5"/>',
            circle(qx,qy,m*.094,paper,f'fill-opacity=".65" stroke="{ink}" stroke-dasharray="4 4"'),
            circle(x,y,12,paper,f'stroke="{ink}" stroke-width="2"'),circle(x,y,6,ink),'</svg>']
    return ''.join(pic)


def panel(d,n):
    med = {'print':'印刷','illustration':'插画','photo':'摄影'}.get(words(d.get('medium')), '画面')
    theme = words(d.get('theme'))
    layout = words(d.get('layout'))
    name = {'image_field':'图像满版','specimen_annotation':'标本标注','type_declaration':'文字主导','ruled_information':'信息海报','archival_plate':'档案图版','editorial_cover':'编辑封面','object_field':'物件阵列','overprint_collage':'叠印拼贴','editorial_journal':'观察日志'}.get(layout.replace('composition_',''), '')
    name = name or d.get("layout_name", "")
    header = '　/　'.join(esc(v) for v in [d.get('level'), med, d.get('ratio'), name, {'relaxed':'松弛','balanced':'平衡','assertive':'强烈'}.get(words(d.get('mood')))] if v)
    details = []
    for key, label in [('focus','视觉焦点'),('quiet','安静区域'),('scene','场景'),('action','动作'),('camera','镜头'),('light','光线'),('anchors','识别特征'),('locks','固定元素'),('changes','重构方式'),('avoid','排除项')]:
        if d.get(key): details.append(f'<dt>{label}</dt><dd>{esc(d[key])}</dd>')
    for key,label in [('fusion','融合与依据'),('product','商品依据')]:
        if d.get(key):
            details.append(f'<dt>{label}</dt><dd>{esc(d[key])}</dd>')
    typo = d.get('typography')
    if isinstance(typo,dict) and typo.get('name'):
        details.append(f'<dt>标题字形</dt><dd>{esc(typo.get("name"))}　{esc(d.get("title_relation"))}</dd>')
    if d.get('process'):
        details.append('<dt>印刷工艺</dt><dd>'+esc(d['process'])+'</dd>')
    if d.get('effects'):
        details.append('<dt>可控变化</dt><dd>'+esc('、'.join(e['application']+str(e['value'])+e['unit'] for e in d['effects']))+'</dd>')
    if d.get('empty_percent') is not None:
        details.insert(0, f'<dt>面积分配</dt><dd>主体 {esc(d.get("dominant_percent"))}%　·　留白 {esc(d["empty_percent"])}%</dd>')
    mats=[]
    for i, item in enumerate([d.get('substrate')]+(d.get('inks') if isinstance(d.get('inks'),list) else [])):
        if not isinstance(item,dict): continue
        c=color(item.get('hex'),'')
        if c:
            label=(str(item.get('percent',''))+'% · ' if item.get('percent') else '')+words(item.get('role')) if i else '纸色'
            mats.append(f'<div class="ink"><i style="background:{c}"></i><div><b>{c}</b><small>{esc(label)}</small></div></div>')
    pal = d.get('palette')
    if not mats and isinstance(pal,dict) and pal.get('roles'):
        for key,label in [('base','环境基调'),('accent','强调色')]:
            c=color(pal.get(key),'')
            if c:
                mats.append(f'<div class="ink"><i style="background:{c}"></i><div><b>{c}</b><small>{label}</small></div></div>')
        if mats:
            details.append(f'<dt>配色分工</dt><dd>{esc(pal["roles"])}</dd>')
    palette = '<div class="palette">'+''.join(mats)+'</div>' if mats else ''
    if not mats and d.get('palette'):
        details.append(f'<dt>配色分工</dt><dd>{esc(pal.get("roles",pal) if isinstance(pal,dict) else pal)}</dd>')
    prompt=esc(d.get('prompt'))
    title=esc(d.get('subject') or theme or '设计方案')
    extra='<p>'+esc(theme)+'</p>' if theme and esc(theme)!=title else ''
    legend='实心点为焦点，虚线圈为安静区' if d.get('route')!='preserve' else '沿用原图'
    return f'''<article id="case{n}" {"hidden" if n else ""}>
    <div class="grid"><section class="paper"><div class="stage">{artwork(d,n)}</div>
    <footer><strong>构图示意 · 非成图</strong><small>{legend}</small></footer></section>
    <section class="sheet"><div class="tag">{header}</div><h1>{title}</h1>{extra}{palette}
    <dl>{"".join(details)}</dl></section></div>
    <section class="prompt"><header><h2>完整生图提示词</h2><button class="copy" type="button">复制提示词</button></header><pre>{prompt}</pre></section>
    </article>'''


PAGE = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI 视觉导演 · 设计配方</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f8f8f5;color:#202823;font:15px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
main{width:min(1180px,92%);margin:28px auto 56px}header,footer,.ink,nav,.palette{display:flex;align-items:center;gap:12px}header,footer{justify-content:space-between}
main>header{padding:8px 0 18px;border-bottom:1px solid #cfd3cd;font-weight:650;font-size:18px}header span,.tag,b{font:600 12px/1.5 ui-monospace,monospace;letter-spacing:.05em}header span,.tag{color:#55645c}
nav{margin:20px 0;flex-wrap:wrap;gap:8px}button{font:inherit;font-weight:550;font-size:14px;background:transparent;border:1px solid #c7ccc6;color:inherit;padding:8px 14px;border-radius:9px;cursor:pointer;max-width:100%;overflow-wrap:anywhere;text-align:left}button:hover{border-color:#223e35}button[aria-pressed=true],.copy{background:#1e4439;color:white;border-color:#1e4439}
.grid{display:grid;grid-template-columns:1.08fr 1fr;gap:4%;align-items:start}.paper{background:#eaece8;border-radius:14px;padding:22px}.stage{--board-height:clamp(350px,38vw,475px);height:var(--board-height);display:grid;place-items:center;grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr)}svg{display:block;max-width:100%;max-height:100%;width:min(100%, calc(var(--board-height) * var(--ratio)));height:auto;box-shadow:0 8px 22px #14241a18}footer{font-size:13px;padding-top:20px;flex-wrap:wrap;gap:3px}small{display:block;color:#616b64;font-size:12px}
.sheet{padding:10px 0;min-width:0;overflow-wrap:anywhere}h1{font-size:clamp(26px,3vw,40px);line-height:1.26;letter-spacing:-.025em;margin:13px 0 10px}p{margin:0 0 16px;color:#546059}dl{margin:20px 0 0;display:grid;grid-template-columns:5em 1fr;gap:11px 16px}dt,dd{margin:0}dt{color:#637369;font-size:14px}dd{min-width:0}.palette{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));align-items:start;gap:14px;margin:22px 0;padding-block:17px;border-block:1px solid #d5d8d3}.ink{align-items:start;gap:8px}.ink i{flex:0 0 28px;height:34px;border-radius:4px;box-shadow:inset 0 0 0 1px #0001}
.prompt{margin:28px 0 0;background:white;border:1px solid #e0e4dd;border-radius:14px;padding:20px 24px}h2{font-size:18px;margin:0}.copy{font-size:13px;padding:7px 13px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;line-height:1.85;margin:16px 0 2px;color:#34463d}.preserve{text-align:center;font-size:20px}.preserve small{margin-top:10px}
@media(max-width:760px){main{margin-top:10px}.grid{display:block}.sheet{margin-top:16px}.paper{padding:16px}.stage{--board-height:350px}.prompt{padding:16px}nav{gap:6px}button{padding:7px 10px;font-size:13px}header span{font-size:10px}.tag{letter-spacing:0}dl{gap:10px 8px}h2{font-size:16px}}
</style><main><header>AI 视觉导演 · 设计配方<span>VISUAL DIRECTOR</span></header>
<nav aria-label="切换案例">__NAV__</nav>__BODY__</main>
<script>
const tabs=[...document.querySelectorAll('nav button')], pages=[...document.querySelectorAll('article')];
tabs.forEach((t,i)=>t.onclick=()=>{tabs.forEach((v,j)=>v.setAttribute('aria-pressed',i===j));pages.forEach((v,j)=>v.hidden=i!==j)});
for(const btn of document.querySelectorAll('.copy'))btn.onclick=async()=>{
const box=btn.closest('section').querySelector('pre');
try{await navigator.clipboard.writeText(box.textContent);btn.textContent='已复制'}catch(e){
const sel=getSelection(),r=document.createRange();r.selectNodeContents(box);sel.removeAllRanges();sel.addRange(r);
let ok=false;try{ok=document.execCommand('copy')}catch(e){}btn.textContent=ok?'已复制':'已选中，请手动复制'}
setTimeout(()=>btn.textContent='复制提示词',2500)};
</script></html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+', type=Path)
    parser.add_argument('-o','--out', required=True, type=Path)
    args = parser.parse_args()
    tabs, panels = [], []
    for n, f in enumerate(args.files):
        d = json.loads(f.read_text(encoding='utf-8'))
        if not isinstance(d,dict) or not d.get('prompt'):
            parser.error(f'{f} 缺少 prompt，请使用 direct.py 输出的完整 JSON 文件')
        name = words(d.get('subject') or d.get('theme') or f.stem)
        if len(name)>17: name=name[:16]+'…'
        tabs.append(f'<button type="button" aria-controls="case{n}" aria-pressed="{str(n==0).lower()}">{n+1:02}　{esc(name)}</button>')
        panels.append(panel(d,n))
    head, body = PAGE.split('__BODY__')
    args.out.write_text(head.replace('__NAV__',''.join(tabs))+''.join(panels)+body, encoding='utf-8')


if __name__ == '__main__':
    main()
