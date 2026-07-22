---
name: build-career-evidence-library
description: 通过自适应访谈、材料梳理和事实核验，创建、继续、修正、合并或查询可追溯的职业经历证据库。用于从空白、已有简历、项目材料或既有经历库中发现贡献事件，区分个人与团队成果，记录证据、可信度、保密状态、能力映射和跨会话进度；也用于为下游简历或 JD Skill 检索可靠事实。不要用它直接润色或生成最终简历正文，除非当前任务先要建立或查询事实库。
---

# 构建职业经历证据库

把用户的职业事实保存为长期资产。保持底层事实与岗位定向表达分离；不要为了让故事完整而补写事实。

## 开始工作

1. 确认经历库目录。不要默认把真实数据写入 Skill 目录。
2. 若不存在 `manifest.json`，运行：

   ```bash
   python3 scripts/career_library.py init <library-path> --locale zh-CN
   ```

3. 若经历库已存在，依次读取 `manifest.json`、`state/interview.json`，再读取当前经历、贡献和待解决来源。
4. 首次处理 Schema、修正、合并或下游查询时，读取 [data-model.md](references/data-model.md) 与 [downstream-interface.md](references/downstream-interface.md)。
5. 开始访谈前读取 [interview-protocol.md](references/interview-protocol.md)；处理数字、来源、矛盾或公开内容前读取 [evidence-and-privacy.md](references/evidence-and-privacy.md)。
6. 需要映射能力时读取 [capability-taxonomy.md](references/capability-taxonomy.md)。

## 执行访谈

按以下顺序从宽到窄推进：

```text
职业时间线 → 项目或责任范围 → 可证明的贡献事件 → 责任边界
→ 具体行动 → 结果或状态变化 → 证据 → 能力映射
```

- 每轮优先问一个高价值问题，最多问三个紧密相关的问题。
- 根据回答分支，不重复询问用户已经给出的信息。
- 听到“我们完成了”时，必须澄清用户亲自完成、主导、参与、团队共同完成还是组织成果。
- 用户记不清数字时，询问前后状态、范围、采用情况或可查证材料；不得自行估算。
- 保存失败、未完成和没有量化结果的事件。定性状态变化也是有效结果。
- 连续两三次追问仍无信息时，记录未知或待补充并转向下一高价值缺口。

## 形成事实记录

- 先建立 `source`，再建立 `experience` 和 `contribution`。
- 把背景、问题、目标、约束、责任、行动和结果拆成独立 `fact`；不要把多项可争议主张塞进一句话。
- 为每个事实记录来源、数值状态、确认状态、责任归属、可信度、公开状态和更新时间。
- 把能力标签关联到明确的 `basis_fact_ids`。抽象标签不能脱离工作活动单独存在。
- 先向用户回显关键事实、责任边界、估计值和公开状态，再把用户确认结果写入库。
- 所有写入通过 `upsert` 完成，使旧版本进入快照并追加审计事件；不要直接覆盖已存在文件。

## 暂停、继续与修正

- 用户暂停或自然结束时，更新 `state/interview.json`：当前阶段、游标、已完成项、待确认事实、矛盾和下一问题。
- 用户更正事实时，只更正被授权的事实，不推导新的职业叙事。
- 来源冲突时，把事实标记为 `conflicted` 并请求澄清；不得选择看起来更合理的一方。
- 先运行 `duplicates` 查看重复候选。只有用户明确确认后才能运行 `merge --confirmed-by-user`；旧 ID 必须保留为 tombstone 和别名。

## 查询与下游交付

- 使用 `query` 按能力、责任归属、状态和公开条件检索贡献事件。
- 向下游返回贡献 ID、匹配能力、支撑事实 ID、事实状态、责任归属与来源引用；不要只返回润色后的句子。
- `export-jsonresume` 只能投影已确认且明确公开的事实，并必须携带 trace map 和有损导出警告。
- 如果用户只要求事实库，不生成定向简历、求职信或虚构的量化 bullet。

## 每次结束前

运行：

```bash
python3 scripts/career_library.py validate <library-path>
python3 scripts/career_library.py gaps <library-path> --format markdown
```

向用户说明已确认内容、仍未知内容、矛盾、保密风险和下次入口。不要把“数据缺失”描述成已经完成。

## 资源导航

- [interview-protocol.md](references/interview-protocol.md)：自适应问题、优先级、停止和续访规则。
- [data-model.md](references/data-model.md)：实体关系、ID、生命周期和目录约定。
- [evidence-and-privacy.md](references/evidence-and-privacy.md)：来源、数字、矛盾、版本和保密规则。
- [capability-taxonomy.md](references/capability-taxonomy.md)：能力维度与事实支撑要求。
- [downstream-interface.md](references/downstream-interface.md)：CLI、查询结果和 JSON Resume crosswalk。
- [design-sources.md](references/design-sources.md)：开源参考、采用边界和许可证记录。
