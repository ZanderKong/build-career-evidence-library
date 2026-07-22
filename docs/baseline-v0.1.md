# v0.1 行为基线

记录日期：2026-07-22。基线提交：`4d9a394`。

## 环境与结果

- 系统解释器：Python 3.9.6。
- 测试命令：`python3 -m unittest discover -s skills/build-career-evidence-library/evals -p 'test*.py' -v`。
- 结果：10 项测试全部通过。
- CLI 是单文件、无第三方依赖实现，Schema 文件仅被当作静态文档，没有参与运行时校验。

## 稳定命令与空库输出

`--help` 暴露 `init`、`validate`、`upsert`、`query`、`gaps`、`duplicates`、`merge`、`export-jsonresume`。

- `init` 返回 `status=initialized`、绝对库路径和随机 `library_id`。
- 空库 `query` 返回 Schema 1.0.0、空 matches 和空 warnings。
- 空库 `export-jsonresume` 返回空 basics/work/education/skills，并在 `meta` 标记 `lossyProjection=true`。

快照测试会归一化 UUID、UTC 时间戳和临时目录，避免把非确定值固化为接口。

## 已知缺陷

1. `upsert` 对已有记录采用整条替换，遗漏字段会被静默删除。
2. 结构规则在 Python 和 JSON Schema 中重复维护，且默认不检查 `format`。
3. 无乐观锁；并发或陈旧写入可能覆盖新版本。
4. public query 不能区分完整支持和部分支持，也可能泄露隐藏支撑事实 ID。
5. merge 缺少跨 experience 防护、预览、事务日志和可执行恢复。
6. 访谈状态的 next questions、contradictions、coverage scope 仍是弱结构字段。
7. 行为评测是静态案例，没有可执行 runner、受试者隔离和 JD 下游评分。

