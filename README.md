# Career Evidence Library Skill

[![CI](https://github.com/ZanderKong/build-career-evidence-library/actions/workflows/ci.yml/badge.svg)](https://github.com/ZanderKong/build-career-evidence-library/actions/workflows/ci.yml)
[![Eval smoke](https://github.com/ZanderKong/build-career-evidence-library/actions/workflows/eval-smoke.yml/badge.svg)](https://github.com/ZanderKong/build-career-evidence-library/actions/workflows/eval-smoke.yml)

`build-career-evidence-library` 用中文自适应访谈把零散职业经历整理为真实、可追溯、可检索、可持续更新的事实库。它不生成或润色最终简历正文；JSON Resume 只是严格的公开下游投影。

## 安装与验证

需要 Python 3.10–3.13：

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
career-library --help
```

将 Skill 安装到 Codex：

```bash
cp -R skills/build-career-evidence-library ~/.codex/skills/
```

## 快速开始

```bash
career-library init ~/career-library --locale zh-CN
career-library validate ~/career-library
career-library plan-next-questions ~/career-library --limit 3
```

### 示例一：安全修正

```bash
career-library show ~/career-library contribution contrib_ID
career-library mutate ~/career-library contribution contrib_ID mutation.json \
  --expected-version 3 --reason "用户确认责任边界"
career-library validate ~/career-library
```

### 示例二：公开下游查询

```bash
career-library query ~/career-library \
  --capability evaluation-framework-design --public-only --support complete
```

### 示例三：合并预览与恢复

```bash
career-library merge-preview ~/career-library contrib_KEEP contrib_DUPLICATE
career-library recovery-status ~/career-library
career-library recover ~/career-library --transaction tx_ID --rollback
```

## 数据安全

- 数据库默认创建在用户指定的本地目录；程序不上传材料、不初始化 Git、不复制原始私密文件。
- 新事实的 disclosure 默认为 `unknown`。公开查询与导出必须同时满足用户确认、明确 `public`、完整能力支撑。
- 数字不得自动估算；估算和范围必须保留用户给出的依据。
- 普通修改使用乐观锁、更新前快照、原子替换和仅记录路径的审计事件；多文件操作另有可回滚事务。
- `upsert` 会整条替换，仅为 v0.1 兼容保留；新流程必须使用 `create` 和 `mutate`。

## 开发与评测

```bash
./scripts/run_tests.sh
coverage run -m unittest discover -s skills/build-career-evidence-library/evals -p 'test_*.py'
coverage report
./scripts/validate_skill.sh
./scripts/run_eval_smoke.sh
```

模型评测可使用 Responses API：

```bash
OPENAI_API_KEY=... python -m evals.harness.runner \
  --scenario technical-rd --mode skill --runs 3 --adapter openai
```

没有 API key 时只运行 `manual` 确定性 smoke；其结果不得宣称为真实模型评测。详见 [评测协议](skills/build-career-evidence-library/evals/paired-eval-protocol.md) 和 [变更记录](CHANGELOG.md)。

## 版本

- Skill release：0.2.0 beta
- Career Library Schema：2.0.0
- 许可证：MIT
