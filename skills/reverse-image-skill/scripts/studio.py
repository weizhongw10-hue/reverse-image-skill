"""Offline routing and retrieval for one image request. Never generates or publishes."""
import argparse
import json
from pathlib import Path
import sys
from ip_cases import rank
import taste

ROUTES={'分析','提示词','选样','归档','反馈','复刻','局改','迁移','融合','原创','系列'}
CREATIVE={'原创','迁移','融合','系列'}
LEVEL={'复刻':'L1','局改':'L2','迁移':'L3','融合':'L3','原创':'L4','系列':'L4'}
AXES={
    '人物':'找一处自然发生的微动作或人物之间的视线关系，保住辨识度。',
    '空间':'为观看者找一个意外而合理的观察位置，让另一个尺度在远处出现。',
    '文字':'让一个关键字真的参与动作或空间。若文字只是装饰就回到清楚的层级。',
    '材料':'从题材固有的材质出发，让它的变化在相邻物件上留下可信痕迹。',
    '时间':'选择动作刚发生前后的一瞬，让前因和后果都能从画面读到。'
}


def prepare(job, page=None, records=None):
    route=job['route']
    if route not in ROUTES:
        raise ValueError('先按实际用户需求分流')
    for flag in ('ip','history','no_people','locked','explore','no_text'):
        if flag in job and type(job[flag]) is not bool:
            raise ValueError('开关必须是 JSON 布尔值')
    use=job['use']
    project=job['project']
    if not use.strip() or not project.strip():
        raise ValueError('补上用途和本轮项目简称')
    n=job.get('count',1)
    if type(n) is not int or n<1:
        raise ValueError('张数应为正整数')
    design=job.get('design',route) if route in {'选样','提示词','分析'} else route
    creative=design in CREATIVE
    generate=route in LEVEL
    lookup=job.get('history',creative or route=='选样') and route not in ('反馈','归档')
    result={'route':route,'level':LEVEL.get(design),'deliver':n if generate else 0,
            'read_history':bool(lookup),'explore':False,
            'base':job.get('base',''),'locks':job.get('locks',[])}
    if design=='局改' and not result['base']:
        result['need']='先定位指定或最接近满意的底图，找不到不能假装已修改'
    if lookup:
        others=job.get('source_projects',[])
        taste.projects(project,others)
        if page is not None:
            try:
                taste.plan(page,[])
                result['signals']=taste.recall(taste.parse(page['text']),use,project,job.get('features',[]),source_projects=others)
            except (ValueError,KeyError,TypeError) as exc:
                result['memory_error']=str(exc)
        else:
            result['memory_error']='未读取个人反馈，只能使用可见依据'
        if records is not None and job.get('query'):
            ip=job.get('ip') and not job.get('no_people') and job.get('identity_id')
            result['cases']=rank(records,job['query'],project=project,source_projects=others,
                                 identity_id=job.get('identity_id') if ip else None)
            if not ip:
                result['cases'].pop('identity',None)
    if creative and job.get('explore',True) and not job.get('locked'):
        axes=[s for s in AXES if s not in job.get('recent_axes',[])]
        no_text=job.get('no_text',False)
        if no_text and '文字' in axes:
            axes.remove('文字')
        if job.get('no_people',False) and '人物' in axes:
            axes.remove('人物')
        result['explore']=True
        result['directions']={'沿用':'只复用一条有依据的关系，换题材时重新安排画面。',
             '新意':[AXES[k] for k in axes] or ['另找一个能从题材本身生长出来的视觉关系。'],
             '判断':'比较主题是否一眼成立、约束是否守住、第二眼有什么发现。选更适用的一张，不增加次数。'}
    return result


def read(path):
    return json.loads(path.read_text(encoding='utf-8')) if path else None


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('job',type=Path)
    a.add_argument('--page',type=Path)
    a.add_argument('--rows',type=Path)
    opt=a.parse_args()
    try:
        j=read(opt.job)
        pre=prepare(j)
        result=prepare(j,read(opt.page),read(opt.rows)) if pre['read_history'] else pre
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (KeyError,TypeError,ValueError,OSError,AttributeError) as exc:
        sys.exit('检查输入。'+str(exc))
