# 数据模型

## 目录

- [设计目标](#设计目标)
- [实体关系](#实体关系)
- [目录结构](#目录结构)
- [记录生命周期](#记录生命周期)
- [ID 与版本](#id-与版本)
- [关键不变量](#关键不变量)

## 设计目标

经历库保存高分辨率职业事实，不保存某个 JD 专用的最终措辞。最小可复用单位是 `contribution`，即能够独立证明用户做过某件事的贡献事件。

## 实体关系

```text
profile
  └── experience (任职、项目、研究、教育、志愿等容器)
        └── contribution (可独立检索的贡献事件)
              ├── fact[] (背景、行动、结果等原子事实)
              │     └── source_ref[]
              └── capability[]
                    └── basis_fact_ids[]

interview-state ── 指向当前 experience/contribution、矛盾和下一问题
history         ── 保存审计事件和更新前快照
```

### Profile

只保存跨经历共用的身份、联系方式和基本定位。联系方式是可选敏感数据；每个字段单独带确认与公开状态。

### Experience

表示公司任职、独立项目、研究、教育、实习、志愿、自由职业或创业等容器。它负责时间、组织、正式职位、实际职责和团队背景，不应代替贡献事件。

### Contribution

表示一个可被不同岗位重复调用的贡献事件。一个复杂项目通常拆成多个贡献事件，例如配方筛选、异常定位、验证体系建立。

### Fact

事实是最小可追溯主张。`kind` 包括：

```text
context, problem, goal, constraint, responsibility,
collaboration_boundary, action, method, tool, result,
failure, learning
```

每个事实独立保存来源、数值状态、确认状态、责任归属、可信度和公开状态。下游主张必须引用一个或多个 `fact_id`。

### Source

来源可以是用户陈述、文件、数据、证书、作品、公开 URL 或第三方陈述。默认不复制原文件；记录摘要、定位信息和可选 SHA-256。

### Capability

能力映射是从事实得到的索引，不是新的事实。每条映射必须引用支撑它的 `basis_fact_ids`，并拥有独立确认状态。

## 目录结构

```text
career-library/
├── manifest.json
├── profile.json
├── experiences/<experience-id>.json
├── contributions/<contribution-id>.json
├── sources/<source-id>.json
├── state/interview.json
└── history/
    ├── events.jsonl
    ├── records/<record-id>/<record-version>.json
    ├── transactions/<transaction-id>/
    └── migration-backups/
```

生成报告或 JSON Resume 时写入用户指定路径，不把生成物视为主数据。

## 记录生命周期

Contribution 状态：

- `discovered`：已发现，信息仍很少。
- `in_progress`：正在访谈或核实。
- `review_ready`：足以让用户逐事实确认。
- `confirmed`：核心事实已由用户确认。
- `archived`：准确但不再主动使用。
- `tombstone`：已合并到另一个 ID；原文件和历史保留。

Interview 状态：`not_started`、`active`、`paused`、`review`、`complete`。

## ID 与版本

- 使用前缀加 UUID4：`lib_`、`profile_`、`exp_`、`contrib_`、`src_`、`state_`、`fact_`、`cap_`、`event_`。
- ID 一经创建不得修改或复用。
- `record_version` 从 1 开始，每次成功 `mutate` 自增；写入必须携带 expected version。
- 更新前记录写入 `history/records/<id>/<version>.json`；审计摘要追加到 `history/events.jsonl`。
- 时间戳使用 UTC ISO 8601；职业日期另保存 `precision`，允许月、季度、年、估计或未知。

## 关键不变量

1. 每个贡献必须属于一个存在的 experience。
2. 每个事实必须至少引用一个存在的 source。
3. `estimated` 或 `range` 数值必须记录用户给出的估算依据。
4. `public` 事实必须为 `confirmed`；公开导出还要求责任归属不是 `unknown`。
5. 每条能力映射的全部 `basis_fact_ids` 必须存在于同一贡献。
6. tombstone 必须填写 `merged_into`，且目标贡献必须存在。
7. 修正、合并和状态变更必须进入审计日志。
8. Schema 版本使用语义化版本；不兼容变更必须提升主版本。
9. `review_ready` 至少包含 action 和 result/failure/learning，且 action ownership 已知；`confirmed` 的有效 facts 与 capabilities 均须确认。
10. 普通写入在存在 `recovery_required` 事务时一律阻断。

## Schema 2.0 状态结构

`next_questions` 是最多三项的对象数组，保存 question ID、文本、阶段、目标、优先级、原因和创建时间。`contradictions` 保存稳定 ID、相关 fact IDs、状态与解决记录。`coverage_scope` 明确区分未知、选定经历和完整时间线，禁止把局部盘点误报为完整职业覆盖。
