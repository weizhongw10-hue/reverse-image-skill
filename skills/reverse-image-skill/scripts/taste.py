"""Check local visual feedback and propose new lines. No storage or network calls."""
import argparse
from collections import defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata

FIELDS = ('day', 'use', 'project', 'version', 'scope', 'feature', 'signal', 'evidence', 'source')
SIGNALS = {'喜欢','不喜欢','改动','备选','采用','长期偏好','长期避开','撤销'}
SCOPES = {'整图','局部','行为','更正'}
HEAD = '## 反馈记录'
SEP = '｜'


def clean(s):
    if not isinstance(s, str) or not s.strip() or len(s)>180:
        raise ValueError('每项只保留直接相关的简短记录')
    s = ' '.join(s.split())
    if re.search(r'(?i)https?://|www\.|[\\<>@#\x00-\x1f\x7f]|sk-[a-z0-9]{10,}|token=|file:|://|[|｜\x60*~\[\]_$]', s):
        raise ValueError('省略链接、私密信息与格式标记，来源只用作品编号或反馈出处')
    return s


def check(x):
    if not isinstance(x, dict) or not set(FIELDS).issubset(x):
        raise ValueError('缺少反馈字段')
    r = {k: clean(x[k]) for k in FIELDS}
    if r['project'] != x['project']:
        raise ValueError('项目名需去除多余空格')
    date.fromisoformat(r['day'])
    sig, scope = r['signal'], r['scope']
    if sig not in SIGNALS or scope not in SCOPES:
        raise ValueError('未知、沉默、系统评价和推测不能存成偏好')
    if (sig in ('备选','采用')) != (scope=='行为'):
        raise ValueError('使用、选择和继续修改只存行为')
    if (sig=='撤销') != (scope=='更正'):
        raise ValueError('显式纠正需指向原记录编号')
    if scope=='整图' and sig not in ('喜欢','不喜欢','改动'):
        raise ValueError('整图仅记录直接意见')
    if scope=='更正' and not re.fullmatch('P[0-9a-f]{12}',r['feature']):
        raise ValueError('更正需要有效编号')
    if (scope in ('整图','行为')) != (r['feature']=='整张'):
        raise ValueError('整图与行为只对应整张，局部必须给出具体特征')
    if (sig in ('长期偏好','长期避开') and scope!='局部') or (
            r['use']=='通用' and sig not in ('长期偏好','长期避开','撤销')):
        raise ValueError('跨用途须有用户明确的长期局部要求')
    if any(r[k] in ('未知','未确定','待评审','无') for k in FIELDS):
        raise ValueError('定位或证据不明时不要持久化')
    return r


def norm(s):
    return re.sub(r'[\s。！!，,？?]+','',unicodedata.normalize('NFKC',s).casefold())


def identify(r):
    # Stable across repeated messages / re-reads, independent of ingestion date.
    parts=[r[k] if k=='project' else norm(r[k]) for k in FIELDS if k not in ('source','day')]
    return 'P'+hashlib.sha256(json.dumps(parts,ensure_ascii=False).encode()).hexdigest()[:12]


def encode(r):
    r = check(r)
    return SEP.join([identify(r)]+[r[k] for k in FIELDS])


def parse(body):
    if not isinstance(body, str) or body.splitlines().count(HEAD) != 1:
        raise ValueError('未取得指定页面完整正文')
    out = {}
    for line in body.split(HEAD,1)[1].splitlines():
        line=line.strip()
        if not line:
            continue
        bits=line.split(SEP)
        if len(bits)!=len(FIELDS)+1:
            raise ValueError('反馈行不完整，停止自动追加')
        r=check(dict(zip(FIELDS,bits[1:])))
        if bits[0]!=identify(r):
            raise ValueError('记录可能被手动更正，先核对原文，不覆盖')
        if r['signal']=='撤销':
            validate_correction(out, r)
        out[bits[0]]=r
    return out


def validate_correction(known, r):
    original = known.get(r['feature'])
    if (not original or original['signal']=='撤销' or
            any(original[k] != r[k] for k in ('project','version','use'))):
        raise ValueError('更正需指向本项目同用途、同版本的一条原始记录')


def plan(page, events):
    if not isinstance(page, dict) or any(page.get(k) for k in ('truncated','has_more','unknown_block_count')):
        raise ValueError('反馈读取不完整')
    known=parse(page.get('text'))
    lines=[]
    for item in events:
        r=check(item)
        if r['signal']=='撤销':
            validate_correction(known,r)
        key=identify(r)
        if key in known:
            continue
        known[key]=r
        lines.append(encode(r))
    if not lines:
        return None
    return dict(content='\n\n'.join(lines))


def projects(project, names=()):
    if not isinstance(project, str) or not project.strip() or project != ' '.join(project.split()):
        raise ValueError('读取反馈和历史案例需要明确的项目名')
    if not isinstance(names, (list, tuple)) or any(not isinstance(n, str) or not n.strip() for n in names):
        raise ValueError('额外授权的项目必须是项目名数组')
    return {project, *names}


def recall(records, use, project, features=(), *, source_projects=()):
    """Do not let whole artwork votes, edits or actions vote on isolated attributes."""
    allowed = projects(project, source_projects)
    removed={v['feature'] for v in records.values() if v['signal']=='撤销'}
    result={'本项目':[], '同类整图':[], '局部参考':[], '明确长期':[], '相反证据':[]}
    buckets=defaultdict(list)
    wanted={norm(t) for t in features}
    for key,r in reversed(list(records.items())):
        if key in removed or r['signal']=='撤销' or r['use'] not in (use,'通用'):
            continue
        sig=r['signal']
        if r['project'] not in allowed:
            continue
        same=r['project']==project
        item=dict(r,id=key)
        if same:
            result['本项目'].append(item)
        if r['scope']=='行为':
            continue
        if r['scope']=='整图':
            if not same and sig in ('喜欢','不喜欢'):
                result['同类整图'].append(item)
            continue
        feature=norm(r['feature'])
        if wanted and feature not in wanted:
            continue
        if sig in ('长期偏好','长期避开'):
            result['明确长期'].append(item)
        if sig in ('喜欢','不喜欢','长期偏好','长期避开'):
            buckets[feature].append(item)
    for items in buckets.values():
        pos={r['project'] for r in items if r['signal'] in ('喜欢','长期偏好')}
        neg={r['project'] for r in items if r['signal'] in ('不喜欢','长期避开')}
        conflict=bool(pos and neg)
        group='相反证据' if conflict else '局部参考'
        result[group].append(dict(feature=items[0]['feature'],项目数=len(pos|neg),
          范围='按场景拆开，核对当前要求' if conflict else (
            '跨项目重复，仍须核对情境' if len(pos|neg)>1 else '单项目线索'),
          记录=items))
    return result


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('page',type=Path,help='本地反馈对象 JSON，text 为完整记录正文')
    a.add_argument('--events',type=Path,help='已确认的反馈 JSON 数组，仅预览新增行')
    a.add_argument('--use',help='用途')
    a.add_argument('--project',required=True)
    a.add_argument('--source-project',action='append',default=[])
    a.add_argument('--feature',action='append',default=[])
    opt=a.parse_args()
    page=json.loads(opt.page.read_text(encoding='utf-8'))
    events=json.loads(opt.events.read_text(encoding='utf-8')) if opt.events else []
    if not isinstance(events,list):
        a.error('events 必须是数组')
    if any(check(x)['project']!=opt.project for x in events):
        a.error('反馈不属于指定项目')
    action=plan(page,events)
    result=dict(append=action,ids=[identify(check(x)) for x in events])
    if opt.use:
        result['past']=recall(parse(page['text']),opt.use,opt.project,opt.feature,source_projects=opt.source_project)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    try: main()
    except (KeyError,TypeError,ValueError,OSError) as exc:
        sys.exit('请核对反馈输入，未执行写入。'+str(exc))
