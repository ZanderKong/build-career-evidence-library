# 安全修改协议

## 新建

`create <library> <entity> <input> --reason` 的输入不得含实体 ID、`record_version`、`created_at` 或 `updated_at`。CLI 生成带实体前缀的 UUID4，版本从 1 开始；结构校验失败时不产生文件。

## 修改

修改前 `show` 并向用户回显事实、责任、数字和公开状态。mutation 文件只允许：

```json
{
  "set_fields": {"title": "用户确认的新标题"},
  "unset_fields": [],
  "upsert_facts": [{"fact_id": "fact_...", "ownership": "individual"}],
  "remove_fact_ids": [],
  "upsert_capabilities": [],
  "remove_capability_ids": []
}
```

必须传 `--expected-version`。陈旧版本返回退出码 3 和 expected/actual/record ID；写入前对完整候选记录运行 Schema 与语义校验，失败时不生成快照、不改主文件。

省略字段保持原值。ID、`created_at` 和版本不可由调用者修改；成功后版本自增。新增事实与能力不接收调用者指定 ID。更新已确认事实不能绕过用户回显。

## 删除与审计

- 已确认事实的“删除”需要 `--confirmed-by-user`，实际改为 `confirmation_status=rejected`。
- 未确认事实只有在没有能力、状态或下游引用时才可物理删除。
- 删除支撑事实时，必须在同一 mutation 中更新或删除相关 capability。
- 快照保留修改前完整记录；`events.jsonl` 只写 changed JSON paths、reason、record ID 和 transaction ID，不写敏感值。

## Checkpoint

先运行只读 `plan-next-questions`，再把用户确认的摘要和最多三个结构化问题写入 checkpoint。必须传状态版本、reason 和 `--confirmed-by-user`；coverage scope 只描述实际盘点范围。
