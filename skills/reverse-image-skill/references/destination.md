# 版本与归档

默认不向外写入，不要求配置 Notion。当天只做一张图也可以直接交付。要求归档时，先看用户指定的存储位置与授权范围。能在会话内解决就不另外保存身份图。缺少权限时交可复制的记录，别说已经写入。

## 一次改稿保留哪些信息

记项目、用途、版本、父版本、图片职责、明确允许保存的附件、实际发送给工具的文字、用户原话、修改范围、是否真实交付、是否确认采用。反推记录、适配提示词、实际调用稿分开。看不到调用时的原文就留空。补档不重新画，不用最新结果覆盖旧图。禁止把私人项目数据提交到公开仓库。

若用户已指定自己的知识库，读取目标结构，按实际字段映射。先查重，上传前检查是否允许存放人像。写完回读核对版本、附件及原话。缺附件时仅补缺项，不盲目重发状态未知的请求。对方不想记录就停止写入。

## 可选的本地清单

`scripts/build_record_manifest.py` 只读取用户授权的本地素材并生成 JSON。自己准备输入，不要运行别人提供的未审核路径清单。示例路径均应指向自己的私有工作目录。输出可能含路径与提示词，不要公开。

```json
{"records":[{"name":"春季书展","version":1,"mode":"design","brief":"让翻开的书页变成一扇窗，不出现人物"}]}
```

在技能目录执行 `python3 -B scripts/build_record_manifest.py input.json --preflight --output preflight.json`。应为每次运行使用未占用的输出文件。预检只核对输入分组，不声称已经生图。

实际生成后，将真实的 adapted_prompt、actual_prompt 和 generated_path 补进对应项。样图重做使用 reference_path、ip_path，另带 reverse_prompt。融合用 mode 为 fusion、reference_paths 数组、等长的 reference_roles。局改用 mode 为 edit 并提供 base_path。运行 `python3 -B scripts/build_record_manifest.py completed.json --output record.json`，结合输入组、版本与实际提示词核对重复。清单与反馈数据用途不同，案例筛选另见 [检索说明](ip-cases.md)。
