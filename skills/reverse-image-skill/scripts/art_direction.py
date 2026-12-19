"""Design choices and manual checks for original images. No network or model calls."""


def _fields(item, name, keys):
    if not isinstance(item, dict) or set(item) != set(keys):
        raise ValueError(f"{name} 需要 {', '.join(keys)}")
    if not all(isinstance(x, str) and x.strip() for x in item.values()):
        raise ValueError(f"{name} 各项需要填入可见的画面细节")


def prepare(b):
    """Return a copy. The caller's brief and local-only edits stay intact."""
    b = dict(b)
    if b.get('level') in ('L1', 'L2') or b.get('edit'):
        if b.get('level') == 'L2' and b.get('intent') == 'cover' and not b.get('identity'):
            b.setdefault('subject_kind', 'scene')
        return b
    for key in ('focus_xy', 'quiet_xy', 'title_xy'):
        if key in b:
            xy = b[key]
            if (not isinstance(xy, list) or len(xy) != 2 or
                    not all(type(n) in (int, float) and 0 <= n <= 1 for n in xy)):
                raise ValueError(key + ' 需要两个 0 到 1 之间的数')
    if 'fusion' in b:
        _fields(b['fusion'], 'fusion', ('join', 'proof'))
        if not str(b.get('source_image') or '').strip():
            raise ValueError('先查看样图，按输入顺序在 source_image 交代各图的用途')
        b.setdefault('level', 'L3')
    if 'lettering' in b:
        _fields(b['lettering'], 'lettering', ('form', 'relation'))
        if not str(b.get('text') or '').strip():
            raise ValueError('lettering 需要标题原文，无字任务请去掉 lettering')
    if 'product' in b:
        _fields(b['product'], 'product', ('model', 'reference', 'features'))
    kind = b.get('subject_kind')
    if kind and kind not in ('portrait', 'scene', 'product', 'landmark', 'art'):
        raise ValueError('subject_kind 可选 portrait、scene、product、landmark、art')
    if b.get('product'):
        if kind and kind != 'product':
            raise ValueError('商品外观约束应配合 subject_kind=product')
        kind = 'product'
    if not kind and b.get('medium') != 'print':
        if b.get('identity') or b.get('intent') in ('avatar', 'portrait'):
            kind = 'portrait'
        elif b.get('intent') in ('landmark', 'art', 'product'):
            kind = b['intent']
        elif b.get('intent') in ('poster', 'cover', 'scene', 'object', 'event', 'journal') or (
                b.get('intent') == 'series' and b.get('scene')) or b.get('fusion'):
            kind = 'scene'
    if kind:
        b['subject_kind'] = kind
        if kind != 'portrait' and b.get('medium') != 'print':
            b.setdefault('intent', 'poster')
    return b


def is_scene(b):
    return b.get('subject_kind') in ('scene', 'landmark', 'product', 'art')


def plan(b, r, parts):
    if b.get('subject_kind'):
        r['subject_kind'] = b['subject_kind']
    if 'fusion' in b:
        fusion = r['fusion'] = dict(b['fusion'])
        parts.append('两种视觉语言在这里相接。' + fusion['join'].rstrip('。') + '。' +
                     fusion['proof'].rstrip('。') + '。')
    if 'product' in b:
        p = r['product'] = dict(b['product'])
        parts.append('商品为' + p['model'] + '。外观以' + p['reference'] + '为准。' +
                     p['features'].rstrip('。') + '。不要另造型号、字标或部件。')
    if 'lettering' in b:
        r['lettering'] = dict(b['lettering'])
    checks = {}
    if is_scene(b) or b.get('fusion') or b.get('lettering'):
        checks['thumbnail'] = '缩小后第一眼读到什么，画面还剩哪些能辨认的形状'
        checks['material'] = '指出一处能看清的表面、笔触或受光变化'
    if b.get('source_image'):
        r['source_image'] = b['source_image']
    if b.get('fusion') or b.get('level') == 'L3':
        checks['lineage'] = '逐张指出原样留下的可见关系'
    if b.get('fusion'):
        checks['junction'] = '说明相接处如何形成新的事件或空间，画面中能看到什么证据'
    if b.get('product') or b.get('subject_kind') == 'product':
        checks['product'] = '对照实物图检查型号、标记、部件、比例及与场景的接触'
    if b.get('subject_kind') == 'landmark':
        checks['place'] = '拿掉地名后还能凭什么辨认地点，哪些细节属于想象'
    if b.get('lettering') or (b.get('text') and is_scene(b)):
        checks['lettering'] = '说明字形、阅读顺序和现场的关系，检查缩略图、缺笔和遮挡'
    if checks:
        r['checks'] = checks


def scene_type(b):
    # Do not prescribe a print typeface over lettering already built into the scene.
    if b.get('lettering'):
        name = b['lettering']['form']
    elif (is_scene(b) and b.get('medium') != 'print' and not b.get('type')
          and not b.get('vertical_text')):
        name = '字形服从既定的环境结构和材质，保留关键笔画与清晰字距'
    else:
        return None
    return dict(id='type_scene', name=name)


# Geometry and area ranges still come from portrait.json. No invented person,
# hairstyle, mise-en-scène or incompatible title position in subject-led work.
SCENE_LAYOUTS = {
    'vertical': ('沿轮廓上升', '顺主体的上升轮廓建立前后层次', '在轮廓外侧留一段低反差背景'),
    'margin': ('侧缘取景', '以侧边框景衬出主体的轮廓', '让开口内的远景简洁连贯'),
    'close': ('侧缘近景', '让材质交界处成为近景重心，裁切保留辨识特征', '保留一块连续的底色'),
    'horizon': ('纵深延展', '让近景的边线引向远处的主体', '远景明暗归为大块'),
    'gesture': ('动作斜线', '动作起点和落点共用一条斜线', '在动作前方留出空间'),
    'object': ('单物轮廓', '让最有辨识度的结构转折清楚可见', '背景与轮廓留出明度差'),
}


def scene_layout(a):
    name, focus, quiet = SCENE_LAYOUTS[a['id']]
    return dict(a, name=name, focus=focus, quiet=quiet,
                title='按画面指定的结构安排文字，只出现一处主标题，主次依照阅读顺序组织')


def scene_story(b):
    kind = b['subject_kind']
    if kind == 'landmark':
        beat = '以当地特有的地貌或建筑轮廓组织前后景，保住辨识特征'
    elif kind == 'product':
        beat = '用真实的接触、使用动作或环境反光交代商品与场景的关系'
    else:
        beat = '让近处的形态和远处的空间发生清楚的呼应'
    return dict(id=kind, scene='围绕主体安排画面，保留有辨识度的环境关系',
                beats=[beat], light='光向统一，暗部留层次',
                color='从主题与参考图选主色，集中最强色彩反差，保留明暗细节')


def scene_camera(index):
    return ('近处取景，保留向远处延伸的线索', '斜向中景，保留主体完整的外轮廓',
            '拉远视点，用前后景的大小关系交代尺度')[index % 3]
