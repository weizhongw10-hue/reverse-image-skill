"""Choose a reproducible scene, visual hierarchy and palette for non-print work."""
import json
import art_direction
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'design-system'


def resolve(b):
    d = json.loads((ROOT/'portrait.json').read_text(encoding='utf-8'))
    level = b.get('level', 'L4')
    w, h = map(float, b.get('ratio', '3:4').split(':'))
    frame = 'wide' if w > h else 'vertical'
    intent = b.get('intent', 'portrait')
    mood = b.get('mood', 'relaxed')
    shot = b.get('shot', 1)
    if isinstance(shot, bool) or not isinstance(shot, int) or shot < 1:
        raise ValueError('shot 应是从 1 开始的整数')
    index = shot - 1
    avoid = [re.sub(r'^(?:避免|不要|不出现|排除|不加|禁止|无)', '', v.strip()) for v in b.get('avoid', [])]
    def blocked(value):
        return any(v and v.casefold() in value.casefold() for v in avoid)
    topic = ' '.join([b.get('theme',''), b.get('subject',''), b.get('scene','')])
    special = {'avatar': 'headshot', 'object':'product'}.get(intent)
    scene_led = art_direction.is_scene(b)
    stories = [(0,art_direction.scene_story(b))] if scene_led else []
    for s in (() if scene_led else d['stories']):
        hits = [k for k in s['keys'] if k in topic]
        if special and s['id'] != special:
            continue
        if not special and (s['id']=='product' or (not hits and s['id']!='open')):
            continue
        score = sum(len(k) for k in hits)
        if b.get('scene') and not any(k in b['scene'] for k in hits) and not special and s['id'] != 'open':
            continue
        if blocked(' '.join([b.get('scene') or s['scene'], b.get('action') or s['beats'][index % len(s['beats'])], b.get('light') or s['light']])):
            continue
        stories.append((score, s))
    if not stories:
        raise ValueError('未找到满足排除项的场景，请改用具体的 scene、action 或 light')
    story = max(stories, key=lambda e:e[0])[1]
    layouts = []
    for a in d['layouts']:
        if special and intent not in a['intents']:
            continue
        if not special and a['id'] in ('circle','object'):
            continue
        if scene_led and a['id'] in art_direction.SCENE_LAYOUTS:
            a = art_direction.scene_layout(a)
        if blocked(' '.join([b.get('focus') or a['focus'], b.get('quiet') or a['quiet']])):
            continue
        score = 5 * (intent in a['intents']) + (4 if a['frame']==frame else 1 if a['frame']=='any' else -4)
        score += 3 * (a['mood']==mood)
        if b.get('text') and 'cover' in a['intents']:
            score += 4
        if intent=='series' and index % 3 == 1 and a['id']=='gesture':
            score += 8
        if b.get('layout'):
            if b['layout'] != a['id']:
                continue
            score += 15
        layouts.append((score,a))
    if not layouts:
        raise ValueError('人像构图与排除项或用途冲突，请检查 layout 与 avoid')
    layouts.sort(key=lambda e:-e[0])
    a = layouts[0][1]
    weight = {'relaxed':0, 'balanced':0.5, 'assertive':1}[mood]
    percent = lambda pair, x: round(pair[0] + x*(pair[1]-pair[0]))
    dominant = percent(a['size'],weight)
    empty = min(100-dominant, percent(a['space'], 1-weight))
    focus,quiet,title = a['xy']
    focus = b.get('focus_xy',focus)
    quiet = b.get('quiet_xy',quiet)
    camera = d['cameras'][intent if special else frame]
    scene = b.get('scene') or story['scene']
    action = b.get('action') or story['beats'][index % len(story['beats'])]
    light = b.get('light') or story['light']
    camera = b.get('camera') or (art_direction.scene_camera(index) if scene_led else camera[index % len(camera)])
    color = b.get('palette') or story['color']
    if not isinstance(color, str):
        raise ValueError('人像 palette 使用色组名或自定义颜色分工字符串')
    if color in d['palettes']:
        base, accent, roles = d['palettes'][color]
        palette = dict(id=color,base=base,accent=accent,roles=roles)
        colors = '%s（基调 %s，强调色 %s）' % (roles,base,accent)
    else:
        palette = dict(id='custom',base=None,accent=None,roles=color)
        colors = color
    if level == 'L2':
        scene = b.get('scene') or '保留原场景'
        action = b.get('action') or '保留原动作'
        light = b.get('light') or '沿用原光向'
        camera = b.get('camera') or '沿原透视延展背景'
        if not b.get('palette'):
            palette = dict(id='preserve',base=None,accent=None,roles='保持原图色彩关系')
            colors = palette['roles']
    r = dict(story_id=story['id'], layout=a['id'],layout_name=a['name'], scene=scene,action=action,
             camera=camera,light=light,palette=palette,dominant_percent=dominant,empty_percent=empty,
             focus=b.get('focus') or a['focus'],quiet=b.get('quiet') or a['quiet'],focus_xy=focus,
             quiet_xy=quiet,title_xy=title,title_relation=a['title'],
             candidates=[{'layout':v['id'],'score':score} for score,v in layouts],
             scene_candidates=[{'story':v['id'],'score':score} for score,v in sorted(stories,key=lambda p:-p[0])])
    if b.get('medium')=='illustration':
        medium = '用线条疏密与色块层次拉开主次' if scene_led else '用清楚的外轮廓和疏密变化表达体积，远景减少笔触，保留动作的剪影'
    elif scene_led or intent=='object':
        medium = '让受光材质、接触阴影、遮挡与空间尺度彼此吻合'
    else:
        medium = '皮肤保留自然纹理，脸、颈与手的受光一致'
    if blocked(medium):
        medium = None
    parts = [scene,action,camera,'主体约占画面%d%%，焦点在从左%d%%、从上%d%%处，%s' %
             (dominant,round(focus[0]*100),round(focus[1]*100),r['focus']),
             '约%d%%区域保持低密度，%s' % (empty,r['quiet']),light,colors,medium,b.get('style')]
    r['prompt'] = '。'.join(v.rstrip('。') for v in dict.fromkeys(parts) if v)+'。'
    if blocked(r['prompt']):
        raise ValueError('自动选型与排除项冲突，请指定兼容的场景、光色或镜头后重试')
    return r
