"""Rank authorized local case descriptions. No network, attachments or writes."""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

from taste import projects

ROLES = ('identity', 'style', 'partial', 'negative', 'revision')
KINDS = ('小红书', '封面', '竖版', '横版', '头像', '海报', '写真', '拼贴', '杂志', '教程', '短视频')
TOPICS = ('学习', '入门', '新手', '小白', '课堂', '阅读', '知识', '编程', '办公', '旅行', '运动', '电影', '摄影')
WORDS = re.compile('(' + '|'.join(KINDS + TOPICS) + ')')
URL = re.compile(r'(?i)[a-z][a-z0-9+.-]*://\S+')
LOCAL = re.compile(r'试字|控制变量|字体重排|(?:字体|字形|排版)(?:对比|测试|实验)|局部(?:认可|喜欢|测试)')
PAGE = re.compile(r'(?i)(?<![0-9a-f])([0-9a-f]{32}|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})(?![0-9a-f])')


def rows(data):
    """Flatten page arrays and Notion connector envelopes, including serialized text."""
    if isinstance(data, str):
        data = json.loads(data)
    if isinstance(data, list):
        for item in data:
            if isinstance(item, (list, dict, str)):
                yield from rows(item)
        return
    if isinstance(data, dict):
        if '案例' in data or 'properties' in data:
            yield data
            return
        if data.get('type') == 'text' and 'text' in data:
            yield from rows(data['text'])
            return
        for key in ('results', 'rows', 'pages', 'structuredContent', 'data', 'content'):
            if key in data and data[key] is not None:
                yield from rows(data[key])
                return
        # Skip malformed rows without metadata.
        if 'url' in data or 'id' in data or not data:
            return
    raise ValueError('请传入 Notion 查询结果的 JSON 对象、记录数组或分页结果数组')


def clean(value):
    """Read plain fields and Notion text/select properties without leaking URLs."""
    if isinstance(value, list):
        return ''.join(clean(v) for v in value)
    if isinstance(value, dict):
        for key in ('plain_text', 'title', 'rich_text', 'select', 'status', 'name', 'text', 'content', 'created_time'):
            if key in value:
                return clean(value[key])
        return ''
    return URL.sub('', str(value or '')).strip()


def files(value):
    if isinstance(value, dict):
        value = value.get('files', [])
    if isinstance(value, str):
        value = value.strip()
        if value.startswith('['):
            try:
                value = json.loads(value)
            except ValueError:
                return False
        elif value.casefold() in ('false', 'null', 'none', '0', '{}'):
            return False
    return bool(value)


def case_id(s):
    if isinstance(s,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',s) and not PAGE.fullmatch(s):
        return s
    match = PAGE.search(str(s).split('?')[0])
    return match.group().replace('-', '').lower() if match else ''


def normalize(value):
    return unicodedata.normalize('NFKC', clean(value)).casefold().strip()


def terms(query):
    # Keep adjacent Latin text together (Air, AirPods, A12), but split AI审美.
    result = set()
    for token in re.findall(r'[a-z0-9]+|[\u3400-\u9fff]+', normalize(query)):
        for word in WORDS.split(token):
            if len(word) >= 2:
                result.add(word)
    return result


def contains(term, target):
    # Chinese characters and punctuation can delimit a Latin word. Other Latin
    # letters and digits cannot. Python's Unicode \b misses AI审美.
    pattern = re.escape(term)
    if re.match('[a-z0-9]', term):
        pattern = '(?<![a-z0-9])' + pattern
    if re.search('[a-z0-9]$', term):
        pattern += '(?![a-z0-9])'
    return bool(re.search(pattern, target))


def classify(props, label, feedback, advice):
    """Yield (pool, evidence field, scope). Never infer approval from pending status."""
    out = files(props.get('成图'))
    # 认可范围 is optional, supplied locally only after reading explicit user feedback.
    scope = clean(props.get('认可范围'))
    local_scope = scope if scope not in ('整图', '整体', '整体喜欢') else ''
    partial = bool(LOCAL.search(label) or feedback in ('局部喜欢', '局部认可') or local_scope)
    extent = local_scope or ('局部' if partial else '整图')
    if feedback == '不喜欢':
        yield 'negative', '成图' if out else '审美反馈', extent
        if advice:
            yield 'revision', '修改建议', extent
        return
    if feedback == '需修改' or advice:
        yield 'revision', '修改建议' if advice else '审美反馈', extent
        return
    if files(props.get('IP图')):
        yield 'identity', 'IP图', '原始人物图待核实'
    if out:
        if partial and feedback in ('喜欢', '局部喜欢', '局部认可'):
            yield 'partial', '成图', extent
        elif feedback == '喜欢':
            yield 'style', '成图', '整图'
        elif feedback == '待评审':
            yield 'review', '成图', '待核实正文'


def rank(data, query='', limit=3, *, project, source_projects=(), identity_id=None,
         batch='', purpose='', usage='', min_score=3):
    allowed = projects(project, source_projects)
    if identity_id is not None and (not isinstance(identity_id,str) or not identity_id or identity_id != case_id(identity_id)):
        raise ValueError('identity_id 需要指定案例编号，不能使用链接')

    if limit < 1 or min_score < 1:
        raise ValueError('limit 和 min_score 必须为正数')
    if purpose and purpose not in (*ROLES, 'review'):
        raise ValueError('用途应为 ' + ', '.join((*ROLES, 'review')))
    keywords = terms(query)
    batch, usage = normalize(batch), normalize(usage)
    pools = {key: [] for key in ((purpose,) if purpose else ROLES)}
    if (query.strip() and not keywords) or not (keywords or batch or usage or purpose):
        return pools
    # If multiple pages overlap, the last observation of a page replaces it.
    records = {}
    for row in rows(data):
        props = row.get('properties', row)
        if not isinstance(props, dict):
            continue
        owner = props.get('项目', props.get('project'))
        if isinstance(owner, dict):
            owner=clean(owner)
        if not isinstance(owner, str) or owner not in allowed:
            continue
        ident = case_id(row.get('id')) or case_id(row.get('url')) or case_id(props.get('url'))
        if ident:
            records[owner, ident] = props
    for (owner, ident), props in records.items():
        name = clean(props.get('案例'))
        status = clean(props.get('处理状态'))
        if (not name or status == '生成失败' or owner == '虚构演示'
                or name.startswith('【虚构演示】') or ident in ('demo-rain-v1', 'demo-rain-v2')
                or status.startswith('虚构演示')):
            continue
        group = clean(props.get('批次'))
        label = name + ' ' + group
        target = normalize(label + ' ' + clean(props.get('用途')))
        if batch and not contains(batch, normalize(group)):
            continue
        if usage and not contains(usage, target):
            continue
        matched = sorted(k for k in keywords if contains(k, target))
        # No fallback to unrelated pictures. Two distinct terms for multi-term briefs.
        if len(matched) < min(2, len(keywords)):
            continue
        score = sum(3 if t in KINDS else 4 for t in matched)
        if keywords and score < min_score:
            continue
        feedback = clean(props.get('审美反馈'))
        advice = clean(props.get('修改建议'))
        if not advice and feedback == '需修改':
            advice = clean(props.get('用户反馈'))
        key = (score, sum(contains(t, normalize(name)) for t in matched), feedback == '喜欢',
               status == '已归档', clean(props.get('归档时间')), owner == project, owner, ident)
        for role, field, scope in classify(props, label, feedback, advice):
            if role == 'identity' and (owner != project or ident != identity_id):
                continue
            if role not in pools:
                continue
            result = dict(page_id=ident, project=owner, case=name[:120], batch=group[:120], feedback=feedback,
                          matched=matched, score=score, field=field, scope=scope[:120])
            if role == 'revision':
                result['suggestion'] = advice[:240]
            pools[role].append((key, result))
    return {k: [item for _, item in sorted(pool, reverse=True)[:limit]] for k, pool in pools.items()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input', nargs='?', default='-')
    p.add_argument('--query', default='')
    p.add_argument('--limit', type=int, default=3, help='每个用途最多列出的记录数')
    p.add_argument('--min-score', type=int, default=3, help='关键词匹配最低分，正整数')
    p.add_argument('--batch', default='', help='批次必须包含的连续文字')
    p.add_argument('--purpose', choices=(*ROLES, 'review'), default='', help='只列指定用途的记录')
    p.add_argument('--usage', default='', help='案例名、批次或用途必须包含的渠道或任务名称')
    p.add_argument('--project',required=True)
    p.add_argument('--source-project',action='append',default=[])
    p.add_argument('--identity-id',help='明确授权的本项目身份案例编号')
    a = p.parse_args()
    try:
        data = json.loads(sys.stdin.read() if a.input == '-' else Path(a.input).read_text(encoding='utf-8'))
        result = rank(data, a.query, a.limit, batch=a.batch, purpose=a.purpose, usage=a.usage,
                      project=a.project,source_projects=a.source_project,
                      identity_id=a.identity_id,min_score=a.min_score)
    except (OSError, TypeError, ValueError) as exc:
        p.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
