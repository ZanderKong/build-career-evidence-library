# 设计来源与采用边界

本 Skill 为原创实现。下列项目用于比较数据模型与工作流；未复制其代码或长段提示文本。

| 来源 | 许可证状态 | 采用的抽象思路 | 明确不采用 |
|---|---|---|---|
| [pgrav001/career-database](https://github.com/pgrav001/career-database) | MIT | 跨会话状态、来源库存、开放问题、Claim→Proof | Markdown 作为唯一主数据；把最终求职叙事混入事实层 |
| [jsonresume/resume-schema](https://github.com/jsonresume/resume-schema) | MIT | 可移植 JSON 接口、下游兼容投影 | 用 `work.highlights` 代替高分辨率证据库 |
| [Paramchoudhary/ResumeSkills](https://github.com/Paramchoudhary/ResumeSkills) | MIT | 转行能力映射、量化追问、版本管理 | 未经确认的数字估算和过早润色 |
| [varunr89/resume-tailoring-skill](https://github.com/varunr89/resume-tailoring-skill) | MIT | 分支式追问、停止规则、暂停恢复 | 让当前 JD 决定完整经历库的事实结构 |
| [wyl000bdml-sys/CareerProof](https://github.com/wyl000bdml-sys/CareerProof) | MIT | 证据标签、ownership boundary、confidentiality | 把事实库与简历生成合并为同一交付 |
| [Career Knowledge Base Schema gist](https://gist.github.com/jchoi2x/5d2d53d49ffc708fd95871ff2bed0bc8) | 未确认 | 高分辨率事实库与有损投影分离 | 复制其 Schema、字段文本或实现 |

方法参考还包括用户提供的[宾夕法尼亚大学简历指导](https://careerservices.upenn.edu/channels/resume/)、[Harvard FAS AI 简历指导](https://careerservices.fas.harvard.edu/ai-resumes-and-cover-letters/)和 [O*NET 工作活动映射](https://www.onetcenter.org/dictionary/26.3/excel/skills_to_work_activities.html)。外部职业分类只做可选 ID 映射，不捆绑数据集；使用时记录来源版本和许可。
