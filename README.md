# 职业经历证据库 Skill

`build-career-evidence-library` 通过自适应访谈和材料梳理，把零散职业经历整理成可追溯、可检索、可持续更新的事实库。它保存的是职业事实资产，不负责把事实润色成最终简历语言。

## 安装

将 Skill 目录复制到个人 Codex Skills 目录：

```bash
cp -R skills/build-career-evidence-library ~/.codex/skills/
```

也可以直接在当前仓库中调用其绝对路径。Skill 不需要第三方 Python 包。

## 使用

典型请求：

- “从空白开始访谈我，建立经历证据库。”
- “读取这些简历和项目材料，补充到已有经历库。”
- “继续上次未完成的访谈。”
- “找出能证明评价体系设计和跨团队推进的贡献事件。”
- “更正这条经历，但保留旧版本和变更记录。”

初始化一个私有经历库：

```bash
python3 skills/build-career-evidence-library/scripts/career_library.py init ~/career-library --locale zh-CN
```

运行完整校验：

```bash
python3 skills/build-career-evidence-library/scripts/career_library.py validate ~/career-library
```

查看全部命令：

```bash
python3 skills/build-career-evidence-library/scripts/career_library.py --help
```

## 数据安全

- 经历库默认是私有本地数据，不会自动上传、初始化 Git 或复制原始材料。
- 新事实的公开状态默认为 `unknown`；只有用户已确认且明确标记为 `public` 的事实能进入公开导出。
- 原始文件只记录路径、摘要、定位信息和可选 SHA-256；完整聊天记录默认不保存。
- JSON Resume 是有损兼容投影，不是事实库的主数据，也不是可直接投递的最终简历。

## 开发验证

```bash
python3 -m unittest discover -s skills/build-career-evidence-library/evals -p 'test_*.py'
python3 /path/to/skill-creator/scripts/quick_validate.py skills/build-career-evidence-library
```
