---
name: build-career-evidence-library
description: 通过中文自适应访谈、材料梳理和事实核验，创建、继续、修正、合并或查询可追溯的职业经历证据库。适用于从空白、已有简历、项目材料或既有经历库中发现贡献事件，区分个人与团队成果，记录证据、可信度、保密状态、能力映射和跨会话进度，也适用于为下游 JD 或简历 Skill 查询可靠事实。不要用它直接润色或生成最终简历正文。
---

# 构建职业经历证据库

目标是职业事实资产，不是当前 JD 的定向文案。不得为了故事完整而补写事实或数字。

## 读取与初始化

1. 确认用户指定的经历库目录；真实数据不得写入本 Skill。
2. 新库运行 `career-library init <library>`。旧库先读 `manifest.json`；Schema 1.0 只可显式 preview/apply 迁移。
3. 续访按顺序读取 `manifest.json`、`state/interview.json`、当前 experience/contribution 和相关 source。
4. 开始访谈前读 [interview-protocol.md](references/interview-protocol.md)。处理事实结构读 [data-model.md](references/data-model.md)；处理数字、证据或公开内容读 [evidence-and-privacy.md](references/evidence-and-privacy.md)。
5. 第一次写入或修正前读 [mutation-protocol.md](references/mutation-protocol.md)；合并或迁移前读 [migration-guide.md](references/migration-guide.md)。查询下游内容时读 [downstream-interface.md](references/downstream-interface.md)。

## 自适应访谈

按以下漏斗推进：

```text
职业时间线 → 项目 → 贡献事件 → 责任边界 → 行动 → 结果/失败/学习 → 证据与公开状态 → 能力映射
```

- 每轮优先一个、最多三个紧密相关的高价值问题；完整信息跳过，不重复固定 STAR。
- 听到“我们完成了”必须澄清 `individual / led_others / participated / team_shared / organization_outcome / unknown`。
- 用户记不清数字时询问范围、前后状态、采用情况或可查材料；只能保存用户明确给出的估算、范围和依据。
- 连续追问仍无法确认时保存 `unknown` 或缺口，转向下一高价值问题。
- 失败、未完成、定性状态变化也可成为事实；不得强迫量化。

## 确认与安全写入

每次写入遵循：

```text
show 当前版本 → 回显待确认事实/责任/数字/公开状态 → 用户确认
→ mutate --expected-version N → validate → gaps → checkpoint
```

- 新记录用 `create`；旧记录只用字段级 `mutate`。`upsert` 是整条替换兼容命令，仅用于旧自动化迁移并会警告。
- 先创建 source，再创建 experience/contribution；事实拆为稳定 `fact_id`，能力必须引用 `basis_fact_ids`。
- 删除已确认事实只可在用户明确确认后将其标为 `rejected`；不得物理删除或静默覆盖。
- 暂停时用 `plan-next-questions --limit 3` 预览，再用用户审阅过的 checkpoint 保存游标、矛盾、待确认事实和覆盖范围。
- 发现恢复状态时停止所有普通写入，先运行 `recovery-status`，默认建议 `recover --rollback`。

## 合并、查询与导出

- `duplicates` 只给候选；先 `merge-preview`。相似事实必须人工提供 resolution。
- 跨 experience 合并必须同时提供 `--allow-cross-experience`、目标 experience 和用户确认；旧 ID 保留 tombstone/redirect。
- 本地查询可显示 partial support 警告；公开查询默认只返回 complete support，且不得输出隐藏事实 ID。
- `organization_outcome` 不能自动当作个人能力证据。
- JSON Resume 是有损、逐字事实投影；只包含用户确认、明确公开且能力支撑完整的事实，并保留 trace map。

## 禁止事项

- 不用不完整 payload 替换整条记录，不绕过 `record_version`。
- 不自动删除事实、补数字、把 `public_after_redaction` 当成 public，或把团队/组织成果改写为个人成果。
- 不自动跨 experience 合并，不把“当前选择范围完成”说成“完整职业生涯已覆盖”。
- 不保存完整聊天记录、上传材料、初始化数据目录 Git，或生成最终简历语言。

结束前必须报告：已确认事实、未知项、矛盾、保密风险、覆盖范围和续访入口。
