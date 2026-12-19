"""Assess supplied visual observations. No pixel analysis and no image generation."""
import argparse
import json
import unicodedata
from collections import Counter
from pathlib import Path

FIX={
 'thumbnail':'缩小后仍需读清主形。降低抢眼的次要元素反差，保留主体识别点。',
 'material':'修正可见的材质、受光、接触或笔触问题，避免统一磨皮和纹理覆盖。',
 'lineage':'恢复每张参考图已选的构图或材料关系，不复制主体与背景的整套表达。',
 'junction':'将两种来源接在同一处动作、结构或材料变化上，用接触和光线说明连接。',
 'product':'对照实物图定点修正比例、部件与标识，保留原有场景和构图。',
 'place':'恢复该地点的辨识轮廓、材质或当地空间特征。',
 'lettering':'按既定笔形与载体修正可读性、前后关系及断行。',
 'identity':'重新以身份图限定五官和脸部轮廓，保持已选光向和动作。',
 'focus':'降低竞争区域反差，最高反差只留在既定视觉中心。',
 'quiet':'清空既定安静区的装饰、碎字与高频纹理。',
 'text':'按指定原文逐字校正，不添加其他文字。',
 'contact':'按实物或动作修正接触、遮挡和投影，维持原机位。',
 'edit':'只落实指定改动，保持原图其余区域。',
 'preserved':'对照底图恢复误改区域，保留已完成的指定修改。',
 'continuity':'只恢复本张偏离系列基准的特征，保留既定动作与景别。',
 'variation':'在系列共同约束内恢复本张独有的动作、景别或叙事细节。',
 'style':'只调整媒介表现，保留原主题、姿态与场景。',
 'ink_count':'只使用原配方的专色及其网点浓淡，不加入其他油墨。',
 'accent_percent':'强调色收束到一个位置，占着墨区域的 15% 至 30%。',
 'empty_percent':'按原配方恢复连续露纸区域，不放入小字或装饰。',
 'locks':'恢复用户明确指定保留的内容。',
 'originality':'保留指定的风格锚点，落实已选结构变化，移除照搬的排版与标志。'
}

# These are weak signals of missing evidence. A substantive-looking string
# still needs to be checked against the actual images by the reviewer.
_PLACEHOLDERS = set("""
符合要求 符合预期 符合标准 基本符合 完全符合 没有问题 没问题 无问题 无异常
未核验 未确认 看不清 无法判断 无法确认 不适用 待确认 待检查 已检查 已通过 不通过 未通过
很不错 非常好 非常满意 效果很好 一切正常 通过检查 检查通过 观察正常 不符合要求
true false yes pass passed fail failed good great okay unknown unverified none null todo
""".split())


def _normalize(value):
    if not isinstance(value, str):
        return ''
    value = unicodedata.normalize('NFKC', value).casefold()
    return ''.join(c for c in value if c.isalnum())


def _requirements(r, attempt):
    tests = dict(locks=True, focus=True)
    checks = dict(r.get('checks', {}))
    if r.get('identity'):
        tests['identity'] = True
    design = r['route'] == 'design'
    if design:
        tests.update(quiet=True, style=True)
    else:
        checks['edit'] = '对照底图指出指定区域具体发生了什么变化'
    if not design or attempt:
        checks['preserved'] = '与修改前并排，指出改动边界和未改区域仍一致的细节'
    if r.get('intent') == 'series':
        checks['continuity'] = '与基准张或邻张比较，哪些约定特征保持一致'
        checks['variation'] = '与邻张比较，本张承担什么不同的动作、视角或叙事作用'
    if design or r.get('text_explicit') or r.get('text'):
        tests['text'] = r['text']
        if r.get('aside'):
            tests['text'] += '\n' + r['aside']
    if r.get('changes'):
        tests['originality'] = True
    if r.get('inks'):
        tests['ink_count'] = len(r['inks'])
        tests['empty_percent'] = r['empty_bounds']
        if len(r['inks']) == 2:
            tests['accent_percent'] = [15, 30]
    kind = r.get('subject_kind')
    if (r.get('contact_required') or r.get('identity') or r.get('product') or r.get('fusion')
            or kind in ('portrait', 'product') or r.get('intent') in ('object', 'avatar', 'product')
            or (design and not kind and r.get('intent') == 'portrait')):
        tests['contact'] = True
    return tests, checks


def assess(r, obs, attempt=0):
    """Check a review record for omissions and declared defects, without scoring art."""
    if type(attempt) is not int or attempt not in (0, 1):
        raise ValueError('attempt 应为 0 或 1')
    if not isinstance(r, dict) or r.get('route') not in ('design', 'preserve'):
        raise ValueError('请先用 direct.py 将原始需求转换为配方')
    if not isinstance(obs, dict) or not isinstance(obs.get('evidence', {}), dict):
        raise ValueError('观察记录和 evidence 需要按检查项填写')
    tests, checks = _requirements(r, attempt)
    if 'contact' in obs:
        tests['contact'] = True
    failed, unknown = [], []
    for key, expected in tests.items():
        value = obs.get(key)
        if value is None:
            unknown.append(key)
            continue
        if isinstance(expected, list):
            ok = type(value) in (float, int) and expected[0] <= value <= expected[1]
        else:
            ok = type(value) is type(expected) and value == expected
        if not ok:
            failed.append(key)

    evidence = obs.get('evidence', {})
    notes = {key: _normalize(evidence.get(key)) for key in checks}
    counts = Counter(notes.values())
    for key, note in notes.items():
        if evidence.get(key) is False:
            failed.append(key)
        elif (len(set(note)) < 3 or note in _PLACEHOLDERS or counts[note] > 1
              or note == _normalize(checks[key])):
            unknown.append(key)

    state = ('report' if attempt else 'revise') if failed else ('unverified' if unknown else 'pass')
    result = dict(state=state, failed=failed, unknown=unknown, expected=tests)
    if checks:
        result['checks'] = checks
    if state == 'revise':
        fixes = ''.join(FIX[k] for k in failed)
        if checks or 'contact' in failed or 'identity' in failed:
            detail = obs.get('correction', '')
            if not isinstance(detail, str):
                raise ValueError('correction 需要填入具体改动说明')
            if 'edit' in failed and r.get('edit'):
                fixes += '指定改动为' + r['edit'].rstrip('。') + '。'
            if 'text' in failed or 'lettering' in failed:
                if tests.get('text'):
                    fixes += '目标文字为' + json.dumps(tests['text'], ensure_ascii=False) + '。'
                else:
                    fixes += '移除额外文字。'
            result['prompt'] = '以这张成图为底，保留其余已通过的内容。' + fixes + detail
        else:
            result['prompt'] = r['prompt'] + '\n保持其余内容不变。' + fixes
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recipe', type=Path)
    parser.add_argument('observations', type=Path)
    parser.add_argument('--attempt', type=int, choices=[0, 1], default=0)
    args = parser.parse_args()
    try:
        recipe, observed = (json.loads(p.read_text(encoding='utf-8'))
                            for p in (args.recipe, args.observations))
        print(json.dumps(assess(recipe, observed, args.attempt), ensure_ascii=False, indent=2))
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.error(str(exc))
