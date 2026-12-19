# 从反馈里学到哪一步

默认只在当次对话里用。先弄清对方在说哪一张、哪个版本、哪一处。只做评价时不用再出图。定稿时可以留一小段方便下次复制的审美笔记。对方不想记录就不整理。

| 这次听到的话 | 这次怎么用 |
| --- | --- |
| 我喜欢这束光，整张图不行 | 局部喜欢和整图不喜欢分开，其他元素未知 |
| 在第二版上改，背景调暗 | 二稿是备选，背景是本轮改动。不能推成长期偏爱暗色 |
| 以后做封面都不要这么粗的描边 | 限封面用途，明确长期避开这个局部 |
| 客户想要暖色 | 本次交付要求，不记成用户的爱好 |

没有评价、工具执行成功、使用了某一版、助手自己的判断都不能算作用户主动认可。只记本人明确且能定位的反馈，转述、演示、待确认的内容不要落盘。笔记示例可写成「本次选二稿作底，保留左侧逆光。下次做封面可以试试类似的光线，颜色未定。」下次仍以新的要求为准。

## 可选的离线核对

有明确授权才读取、保存个人笔记。不同用户或客户分开存储，禁止将私人反馈、文件路径、照片、链接、凭据提交到代码仓库。以下是合成演示，在技能目录运行，用临时目录存放输入。

```sh
D=$(mktemp -d)
printf '%s\n' '{"text":"## 反馈记录"}' > "$D/page.json"
printf '%s\n' '[{"day":"2026-01-01","use":"封面","project":"展览","version":"二稿","scope":"局部","feature":"左侧逆光","signal":"喜欢","evidence":"只喜欢左侧的逆光","source":"示例"}]' > "$D/events.json"
python3 -B scripts/taste.py "$D/page.json" --events "$D/events.json" --project 展览 > "$D/preview.json"
cat "$D/preview.json"
```

脚本只打印结果，不联网、不写回。append.content 是核验后的新增行。先检查证据，确认后才能把它追加到 text 中。以下命令只对以上临时示例创建另一份文件。

```sh
python3 - "$D" <<'PY'
from pathlib import Path
import sys, json
d = Path(sys.argv[1])
data = json.loads((d/'page.json').read_text(encoding='utf-8'))
addition = json.loads((d/'preview.json').read_text(encoding='utf-8'))['append']
if addition:
    data['text'] += '\n' + addition['content']
(d/'next.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
PY
python3 -B scripts/taste.py "$D/next.json" --project 展览 --use 封面 --events "$D/events.json"
```

同一反馈重复提交时 append 为空。past 只读输入中已有的记录。整图和行为的 feature 固定为「整张」。整图可用喜欢、不喜欢、改动。行为可用备选、采用。局部可用喜欢、不喜欢、改动、长期偏好、长期避开。只有用户明示跨用途的长期偏好才可用「通用」。相反证据按具体场景分开，不能合并成通用偏好。

用户更正时，沿用原项目、版本和用途，将 scope 设为「更正」、signal 设为「撤销」、feature 填原记录编号，另写新的证据。撤销仅让旧意见失效。若用户要删除原文，需在获准的存储中处理并核对结果。

默认只返回当前项目。跨项目需用户明确授权，逐个指定额外的 `--source-project`。只传入获准使用的资料。筛选功能不能代替文件权限或隐私审查。
