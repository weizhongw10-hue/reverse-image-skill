# 王同学的生图 Skill 3.0

**给我十张图，我一眼就能挑中喜欢的。可让我从零写出它的提示词，我还真写不出来。**

所以我给你的 AI 写了[一封信](docs/letter.txt)。先一起做张图，再对着图聊，哪一处想留下，哪一处想换掉。

## 先做第一张图

**用普通聊天 AI**　复制[整封信](docs/letter.txt)到对话框，把你想做的图写在后面。也可以只发信，等它来问你。AI 打不开 GitHub 时，信里也写了简版做法。粘贴这封信只在当次对话中提供方法。

**用支持 Skill 的客户端**　[下载 3.0 安装包](dist/reverse-image-skill-3.0.0.zip?raw=true)。如果从仓库首页进入，打开 ZIP 后点下载原始文件。解压后将整个 `reverse-image-skill` 文件夹放进个人技能目录，例如 `~/.agents/skills/`，或项目的 `.agents/skills/`。如果已安装旧版，先备份自己的文件。重新打开会话，在技能列表中选择 `reverse-image-skill`，或直接点名。安装后应能看到 `reverse-image-skill/SKILL.md`，不要只复制这一个文件。

不想下载？支持读取 GitHub 的 AI 可以直接用下面这段。

> 请读 https://github.com/weizhongw10-hue/reverse-image-skill 里 skills/reverse-image-skill/SKILL.md 和 references/design-workflow.md，在这次对话里按这套方法帮我做图。能画就先给我一张，不能画就给我可直接用的提示词。定稿时，把我亲口说过的喜好整理成下次能带走的审美笔记。我想做一张杭州龙井新茶上市的竖版海报，标题只写「杭州龙井」。先让人看见春天，再让人看见茶。

### 还可以这么用

| 你发什么 | AI 应该怎么做 |
| --- | --- |
| 一张喜欢的人物海报，再发一张本人照片 | 第一张借画面，第二张认人。两张一起发，分工清楚就可以不写提示词 |
| “在第二版上改，只把背景换成浅灰色” | 先找到第二版，保住人物、字形和构图，检查有没有误改 |
| “这两张融合，第一张取构图，第二张只取光” | 各取所需，做一张完整的图 |
| “想给新开的书店做张海报，给我个惊喜” | 自动进入设计师模式，先想两种创意，再挑一种做。默认交付一张 |
| “这张只喜欢光，不用再画了” | 只记录本轮对光的反馈，不把整张图当成正例，也不继续画 |
| “把这次的审美笔记给我” | 按具体版本和用途区分本次要求与可复用偏好，下次对话可直接带上 |

**工具要求**　画图需要当前 AI 能生图。双图换人还需要能读图并把两张原图同时交给图像工具。局改需要图像编辑能力。没有这些能力时，仍可以生成或整理提示词。输出的人像、文字和未改区域需要对照原图检查。

## 3.0 改了什么

- 保留双图反推与指定版本精调。按主体、风格、镜头与构图、场景、光色这五个方面看样图。只分析时不画图。
- 对一句话的原创需求主动设计。做图时不必先说模式名。支持摄影、插画、印刷排版、商品、系列和多图融合。
- 让“喜欢一处”和“喜欢整张”分开。能处理旧版回退、反例和撤销。跨项目借鉴、身份参考和外部保存分别确认范围。
- 公开版从空白偏好开始。可用当前对话、自己带来的审美笔记或授权的本地案例。没有作者的私人图库、账号、Token 或默认云端写入。脚本不训练模型，跨对话不会凭空获得记忆。

## 给想看源码的朋友

[技能入口](skills/reverse-image-skill/SKILL.md) · [设计与改图](skills/reverse-image-skill/references/design-workflow.md) · [提示词模板](skills/reverse-image-skill/references/prompt-template.md) · [如何记反馈](skills/reverse-image-skill/references/learning.md) · [案例检索](skills/reverse-image-skill/references/ip-cases.md) · [验收方法](skills/reverse-image-skill/references/acceptance.md)

普通对话不需要 Python。下面是给开发者的离线示例，建议使用 Python 3.11 或更新版本，只依赖标准库。从仓库根目录进入技能目录后运行。

```bash
cd skills/reverse-image-skill
python3 -B scripts/direct.py examples/01-fern.json --prompt
python3 -B -m unittest discover -s scripts -p 'test_*.py'
python3 -B scripts/validate_design_system.py
python3 -B scripts/validate_evals.py
```

第一条 Python 命令会输出一份植物图谱海报的提示词。测试覆盖脚本逻辑和数据结构，成图质量仍需在你自己的图像工具中实测。运行时不要把自己的照片、档案、凭证或客户资料提交到公开仓库。

[MIT 许可](LICENSE) · 印刷设计数据和部分校验逻辑来自 Yan Liu 的 mono-color，保留[上游 MIT 许可](skills/reverse-image-skill/licenses/mono-color-MIT.txt)和[适配说明](skills/reverse-image-skill/references/recipe.md)。
