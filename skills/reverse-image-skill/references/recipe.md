# 使用配方

## 从实际案例开始

在技能根目录执行。输入是看图后整理的结构化信息。程序只计算构图与提示词，不上传图像、不调用收费模型。

```bash
python3 -B scripts/direct.py examples/01-fern.json -o fern.json
python3 -B scripts/direct.py examples/02-ride.json -o ride.json
python3 -B scripts/direct.py examples/03-night.json -o night.json
python3 -B scripts/preview.py fern.json ride.json night.json -o preview.html
python3 -B scripts/direct.py examples/06-transfer.json --prompt
```

## 输入约定

| 字段 | 用法 |
|---|---|
| subject、theme | 主体必填。主题写表达意图。保留事实，删掉无关聊天内容。 |
| medium、level | photo、illustration、print。L1 换人、L2 适配、L3 迁移、L4 原创。默认 photo 和 L4。 |
| source_image、identity | 字符串，按实际顺序写图号与分工，不能替代真正的图片附件。需要本人时设置 needs_identity 为 true。 |
| anchors、locks、avoid | 字符串数组，分别保存风格或辨识锚点、锁定项和排除项。 |
| edit、changes | 还原或局部改动用 edit 字符串。普通 L3 用 changes 数组记录不同结构的具体变化，逐项对照原图，不能仅把同一改动改写四次。 |
| local_only | L2 默认只改指定局部，不挪动标题、人物或构图。明确要求重新适配封面或头像画幅时，可设为 false 以启用取景建议。 |
| ip_cases | 可选，使用 identity、style 分别指定本地身份或样式案例的匿名编号，例如 `{"style":"case_007"}`。仅在已核对相应参考图后填入。编号以英文字母或数字开头，可含下划线和连字符，最多 64 位。不要放链接或真实姓名。 |
| ratio、text、aside | 比例用 16:9 等字符串。L1、L2 先读取有效画幅。在保留分支省略 text 表示保留原文字，空字符串表示无字。原创默认无字。附注可单独用 aside，不自动编写事实。 |
| intent、mood | 人像常用 portrait、avatar、cover、series。印刷可用 poster、archive、repeat、overprint、event、specimen、declaration、journal、cover。节奏为 relaxed、balanced 或 assertive。 |
| scene、action、camera、light、palette、style | 摄影和插画可显式指定这些中文描述，用户要求优先于默认选择。系列用 shot 指定从 1 开始的镜头序号。 |
| carrier、type | 对应 carriers.json 与 typography.json 的 ID。竖排可设 vertical_text。只在确需实物载体时传 carrier。 |
| layout、empty_percent、focus、quiet | 印刷可指定 compositions.json 的版式 ID、留白整数、视觉中心和低密度区。文字为辅的海报将 type_led 设为 false。 |
| inks、palette、substrate、process | 印刷优先使用 colors.json 的 ink_ ID 数组或 palette_ ID，纸张用 substrate_ ID，工艺用自然语言。指定单墨即给一个 ID。三色请求不能默默删色，用户坚持全彩则改用插画分支。 |
| abstract、tactile | 抽象转译开启 abstract 并填写 2–4 个 anchors。强调真实印刷触感时开启 tactile。 |
| output | prompt 表示只交付提示词，默认 image。程序本身只写配方。 |

## 样图融合、商品与有字设计

按需要选字段，保留分支 L1、L2 不重新设计。下方填写画面决定，不用把分析记录和来源网址塞进生图提示词。

- subject_kind 指定视觉主体。portrait 用于人物写真，scene 用于场景主导的商业画面，landmark 用于地标，art 用于艺术创作，product 用于实物主导。用作封面的人像可指定 portrait，避免把“有一个人”误解为以脸为主。真实品牌商品另填 product。新写的设计用确切的摄影视角、场景、动作、明暗、焦点与留白覆盖默认建议。
- 摄影和插画可用 layout 指定 vertical（沿轮廓上升）、gesture（动作斜线）、horizon（纵深延展）、margin（侧缘留白）或 close（近景）。指定位置时由设计者同时写 focus_xy、quiet_xy 和有字时的 title_xy，左上角为原点，按宽高归一化。例如左下方题字填 [0.12, 0.78]。文字描述不会自动解析为坐标，核对示意与提示是否相符。示意图只表示位置，不能模拟真实透视、字体或笔画材质。
- 做跨图融合，逐图看过后在 source_image 中按顺序简述各张的角色，分开保存完整反推词。给 fusion 的 join 填写两种来源相接的具体部位或动作，proof 写出近看能验证的物理效果或绘画特征。有新关系时可不凑 changes 的数量。常规 L3 迁移仍用四项不同的变化。
- product 有 model、reference 和 features 三项，分别写真实型号、已查看的原型图分工和能检查的部件特征。脚本不能核实来源或代替提供实物图片。涉及真实商品与有字需求时，区分实物标识与广告标题。禁止捏造商品、标志或卖点。
- 准确文案填 text。自定义排版使用 lettering，form 说明笔画、粗细或字距，relation 指明支撑、前后、位置、分组与阅读顺序。它优先于自动字形和标题位置，避免再叠加冲突的 type 或方向。只指定位置可用 title_relation。无标题时省略 lettering。参考 [重庆封面示例](../examples/07-chongqing.json)。

例如，下面的字段可以并入一张以商品为主的摄影方案。只有确实看到相应输入时才采用其中的观察。

```json
{
  "subject": "跑鞋离地的一瞬",
  "source_image": "图一只提供鞋款和颜色，图二借运动者腾空时的低视角和下方留白",
  "product": {
    "model": "样品 A 型跑鞋",
    "reference": "图一的红色款实物照片",
    "features": "核对鞋侧曲线、鞋面拼接和气垫排列，不另加品牌标记"
  },
  "fusion": {
    "join": "把起跳的力量集中在刚离开跑道的鞋底",
    "proof": "脚仍穿着鞋，投影和鞋底之间露出一道空隙，跑道上有几颗被带起的胶粒"
  },
  "scene": "日光下的蓝色露天看台与红色跑道",
  "action": "起跳的前脚掌刚刚离地",
  "camera": "贴地仰拍，鞋占据画面下半部",
  "light": "侧后方阳光穿过看台",
  "palette": "群青、亮红，少量白色",
  "text": "RUN",
  "lettering": {
    "form": "远处白色座椅拼成粗而方的三枚大写字母",
    "relation": "字母服从看台座椅的透视和行距，鞋尖下方仍能看清起跳位置"
  }
}
```

## 样图计数

仅有调用额度约束时使用。台账放在本轮项目工作目录，每次续作仍指向同一文件。已有其他格式台账时先核对并沿用已有次数，避免从零另算。查看和反推不占次数。只传成图修正时单独记录，不再记原样。重传原样时照常计入。

```bash
python3 -B scripts/reference_usage.py "$WORK/uses.sqlite" "$REF_A" "$REF_B" --limit 2
python3 -B scripts/reference_usage.py "$WORK/uses.sqlite" "$REF_A" "$REF_B" --limit 2 --reserve 04-01
```

第一行查询，第二行在准备实际提交时登记唯一编号。仅在登记成功后提交一次，登记已经占用本次额度。失败或中断也按提交计，恢复时先找对应返回物。用尽上限就换新原图。如用户限定了唯一原图，说明情况后等待新决定。程序对相同文件按 SHA-256 去重，用事务避免并行超额。分辨率、格式、裁切不同的同一原作需人工归组，计数时统一传同一份代表文件。它不执行生图，也不能看到其他台账或外部调用。

## 无脚本时的人工执行

1. 还原、局部编辑只落指定改动。原创时先查用途。公告选 ruled information，植物选 archival plate，重复物选 object field，明确相交选 overprint collage，人像原图选 image field，标注物选 specimen，文字主导选 type declaration，阅读页选 journal，其余选 editorial cover。用 staging.json 对应条目定位焦点、留白和文字。
2. 取 compositions.json 与 rhythm.json 两个留白范围及 25%–55% 的交集。选择一个焦点和一片连续的安静区域。正文与事实不加手工干扰。根据载体取建议比例，明确比例优先，不虚构日期、地点或品牌。
3. 印刷按 colors.json 的纸色和墨色分工。双色时主墨占着墨区 70%–85%，强调墨集中在一处。露纸从主形内部穿过。按 typography.json 决定主字与辅助字，无字则跳过。按 imperfections.json 的范围记录效果值并在修正时复用。不要把摄影稿强制转成印刷稿。
4. 摄影按 portrait.json 中与主题相符的关系，比较动作和环境两种叙事，排除禁项。指定场景、服饰、身份和机位优先。明确接触点、主光、局部色彩、景深和背景简化区域。插画把光影和材质转成线条与块面。
5. 只将已选方案写入最终提示词。图像输入分工、主体与动作、空间布局、光色材质、文字及限制都要能在画面里核对。

## 由视觉观察触发修正

例如下列数据表示看过一张绿色单墨无人物图版，标题正确，但画面多了一种墨色。以下是模拟数据，实际使用必须按成图填写。

```json
{"locks":true,"style":true,"focus":true,"quiet":true,"text":"field note 07","ink_count":2,"empty_percent":43}
```

将观察另存为 seen.json，执行 `python3 -B scripts/review.py fern.json seen.json`。按 [审图规则](review.md) 处理。身份任务检查 identity，人像、商品、融合等补 contact，局改补 edit 与 preserved，系列补 continuity 与 variation，所有二审补 preserved。风格迁移增加 originality，双色增加 accent_percent。首次有明确偏差返回 revise。修正后再次检查加 `--attempt 1`，仍有偏差则返回 report，不再重试。缺失必查信息为 unverified，只有已填项目符合且无缺项才是 pass。

## 来源与范围

六份原始印刷目录与 16 条评测来自 [Yan Liu 的 mono-color](https://github.com/yanliudesign/mono-color-skill/tree/c8ff70597ddedcd65f21a0b528f6a70c35690b0a)。原版两个校验脚本适配了本包路径，并移除了对外部示例图片的依赖。授权见 [原作者的 MIT 许可](../licenses/mono-color-MIT.txt)。未打包上游受限图片。双图分工基于 reverse-image-skill，保留根目录 LICENSE。其余设计计算、场景选择和检查逻辑在本包运行。原始案例的文件结构检查与实际配方测试分开，不代表生图模型已通过视觉测试。
