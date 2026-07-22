# 迁移、合并与恢复

## Schema 1.0 → 2.0

迁移永不自动执行：

```bash
career-library migrate <library> --to 2.0.0 --preview
career-library migrate <library> --to 2.0.0 --apply
```

preview 不写文件。apply 先在 `history/migration-backups/` 创建完整备份，再用多文件事务转换：字符串 next questions、旧 contradictions、未知 coverage scope、manifest 版本与日期默认字段。事实 ID、陈述、确认和 disclosure 保持不变；完成后严格验证并记录审计事件。未来 Schema 版本会被拒绝。

## 合并

1. `duplicates` 只找候选。
2. `merge-preview` 检查 experience、ID、相似事实、ownership、disclosure 和 source 冲突。
3. 相似事实使用 resolution 中的 `fact_id_map` 人工确定保留项。
4. 跨 experience 合并需要额外的 allow flag、目标 experience 和用户确认。
5. 目标贡献保持 active；旧贡献成为 tombstone，`merged_into` 指向最终目标，旧 ID 可 show 并返回 redirect。

状态里的当前贡献、完成项、pending facts 与 contradictions 会同步迁移。alias cycle、tombstone 链和不存在目标均会被严格校验拒绝。

## 可恢复事务

事务状态为 `prepared / committed / recovery_required / rolled_back`。事务目录保存目标相对路径、prepared 内容和操作前 backup。遇到中断后普通写入被退出码 4 阻断：

```bash
career-library recovery-status <library>
career-library recover <library> --transaction tx_... --rollback
```

默认建议 rollback。只有在确认所有 prepared 内容正确且必须完成操作时才使用 `--complete`。
