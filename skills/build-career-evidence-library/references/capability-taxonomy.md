# 能力映射体系

能力标签服务检索，不替代事实。标签应描述用户做过的活动或被事实证明的知识，不使用脱离证据的“优秀沟通”“学习能力强”。

## 八类标签

| category | 含义 | 示例 |
|---|---|---|
| `work_activity` | 可观察工作活动 | 建立测试方案、归因异常来源、定义需求 |
| `knowledge` | 被实际使用的知识 | 气敏材料、统计设计、供应链 |
| `method` | 方法和框架 | DOE、根因分析、用户研究 |
| `tool` | 实际使用的工具 | Python、GC-MS、Figma |
| `domain` | 行业或业务领域 | 材料研发、专业数据产品 |
| `problem_type` | 解决的问题类型 | 稳定性、成本、数据质量 |
| `project_stage` | 项目阶段 | 探索、验证、交付、规模化 |
| `collaboration_management` | 有事实支撑的协作活动 | 协调供应商验证、跨团队决策 |

## 字段规则

每条映射包含：

- `capability_id`：稳定 ID。
- `category`：上述八类之一。
- `label`：面向用户的标签，可使用中文。
- `normalized_key`：小写英文或拼音式 kebab-case 稳定检索键。
- `aliases`：同义词和岗位语言，不改变底层事实。
- `basis_fact_ids`：同一 contribution 中至少一个支撑事实。
- `confirmation_status`：`suggested` 或 `confirmed`。
- `external_mapping`：可选的 O*NET/ESCO 来源、版本和 ID。

## 映射流程

1. 从行动、方法和结果事实中提取候选活动。
2. 先建立 `work_activity`，再根据需要映射知识、领域和可迁移能力。
3. 向用户说明“该标签由哪些事实支持”，让用户确认。
4. 多个岗位语言指向同一活动时写入 `aliases`，不要创建多个重复事实。
5. 查询默认只使用 `confirmed` 映射；显式请求时才包含 `suggested`。

## 外部分类

O*NET 和 ESCO 只作为可选映射层。保存 `system`、`version`、`external_id` 和 `label`，不要把完整数据集复制进 Skill，也不要在无法确认版本时虚构 ID。

外部分类无法精确覆盖用户工作时，使用 `custom` 标签并保留具体活动。具体、可追溯的自定义活动优于不准确的标准标签。
