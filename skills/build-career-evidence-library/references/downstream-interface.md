# 下游接口

## 稳定 CLI

```text
init, validate, create, show, mutate, upsert (deprecated), query,
gaps, plan-next-questions, checkpoint, duplicates, merge-preview, merge,
recovery-status, recover, migrate, export-jsonresume
```

所有写入命令均接受 reason；已有记录写入还要求 expected version。退出码：结构/语义验证 1、一般调用错误 2、版本冲突 3、待恢复事务 4。

## Query

能力条件可重复，`--match all` 要求每个请求能力分别存在支撑。`--support complete|partial|any` 控制支撑完整度；本地默认 any，公开查询默认且强制 complete。

每个 match 返回 contribution/experience ID、标题、逐能力支撑状态、可见支撑 fact IDs、缺失 ID（仅本地）、隐藏支撑数量、可见事实、来源定位、`usable_for_resume` 与 `blocking_reasons`。

公开结果绝不返回隐藏 fact ID，只返回 `hidden_basis_count`；rejected facts 不参与支撑。仅有 `organization_outcome` 或 ownership unknown 的映射不能成为个人简历主张。

下游 JD Skill 只读取 manifest、experience、contribution、fact、capability 与 query 结果，不读取聊天记录、response bank 或 hidden truth。生成的每个主张必须保留 contribution ID、fact IDs、source refs 和确认状态。

## JSON Resume Crosswalk

JSON Resume 是有损兼容投影：profile → basics，employment/internship → work，education → education，能力 → skills，trace → `meta.careerEvidenceTrace`。

导出必须同时满足：

1. 事实 confirmed 且 disclosure 明确为 public；`public_after_redaction` 不等于 public。
2. capability confirmed，全部 basis facts 存在、可见且未 rejected。
3. 至少一个支撑事实具有个人或明确协作 ownership。
4. 不改写事实原文，不把团队或组织成果改写成个人成果。
5. 每个投影主张保留 contribution/capability/fact/source 定位和确认状态。
