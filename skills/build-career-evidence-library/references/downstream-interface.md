# 下游接口

## CLI

```text
career_library.py init <library> [--locale zh-CN] [--display-name NAME]
career_library.py validate <library>
career_library.py upsert <library> <entity> <input.json> --reason TEXT [--session-id ID]
career_library.py query <library> [filters] [--format json|markdown]
career_library.py gaps <library> [--format json|markdown]
career_library.py duplicates <library> [--threshold 0.65]
career_library.py merge <library> --keep ID --merge ID --confirmed-by-user --reason TEXT
career_library.py export-jsonresume <library> [--output FILE]
```

`entity` 为 `profile`、`experience`、`contribution`、`source` 或 `interview-state`。输入缺少实体 ID 时 CLI 自动生成并在结果中返回。所有写入采用原子替换；更新前生成快照。

## Query 过滤器

- `--capability KEY_OR_ALIAS`：可重复；默认任一匹配。
- `--match any|all`：多个能力条件的组合方式。
- `--category CATEGORY`
- `--ownership OWNERSHIP`
- `--status STATUS`
- `--confirmed-only`
- `--public-only`
- `--include-suggested`：默认只检索已确认能力映射。

JSON 查询结果遵守 `query-result.schema.json`：

```json
{
  "schema_version": "1.0.0",
  "query": {"capabilities": ["evaluation-system-design"]},
  "matches": [
    {
      "contribution_id": "contrib_...",
      "experience_id": "exp_...",
      "title": "建立产品验证体系",
      "matched_capabilities": ["evaluation-system-design"],
      "match_basis_fact_ids": ["fact_..."],
      "facts": [],
      "source_refs": [],
      "warnings": []
    }
  ],
  "warnings": []
}
```

下游简历 Skill 应从 `facts` 组织表达，并在内部保留 `contribution_id` 与 `fact_id`。不得只读取 `title` 后自行补齐行动或结果。

## JSON Resume Crosswalk

JSON Resume 是兼容投影：

| 经历库 | JSON Resume |
|---|---|
| profile display/contact | `basics` |
| employment/internship experience | `work[]` |
| confirmed public action/result facts | `work[].highlights[]` |
| education experience | `education[]` |
| capability tool/knowledge | `skills[]`，仅在有公开事实支撑时 |
| trace IDs | `meta.careerEvidenceTrace` |

导出规则：

1. 只导出 `confirmation_status=confirmed`、`disclosure=public`、责任归属不为 `unknown` 的事实。
2. 不重新措辞，只投影已确认事实原文。
3. 不把 `team_shared` 或 `organization_outcome` 改写成个人成果。
4. 在 `meta` 中声明导出有损，并为每条 highlight 保存 contribution/fact/source ID。
5. 没有合格事实的经历可以保留基本任职信息，但不得生成 highlight。
