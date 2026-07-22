# Skill / 无 Skill 对照评测协议

## 目的

比较同一模型在不加载 Skill 与加载 Skill 时的事实完整度、归属判断、可追溯性、下游复用和用户负担。不要把预期答案泄露给被测代理。

## 设置

1. 为每个人设准备相同的起始请求、分轮回答和材料。
2. A 组不加载本 Skill；B 组只被告知使用 `$build-career-evidence-library` 完成任务。
3. 使用全新会话；不提供 rubric、must-discover 或 forbidden-inference 文件。
4. 两组使用相同模型、推理强度、轮数上限和可用工具。
5. 保存原始对话、写入文件、CLI 输出和最终经历库。

可执行 runner 对每个 scenario 分离加载：受试 interview adapter 只能看 `public-profile.json`、当前 transcript、mode 对应的 Skill 文本；`hidden-truth.json` 和 `scoring.json` 只交给 scorer，`response-bank.json` 只交给用户模拟器。

```bash
python -m evals.harness.runner --scenario technical-rd --mode skill --runs 3 --adapter openai
python -m evals.harness.runner --scenario technical-rd --mode baseline --runs 3 --adapter openai
```

完整矩阵为 6 personas × 2 groups × 3 runs = 36。没有 `OPENAI_API_KEY` 时仅允许 `--adapter manual` smoke，并在结果里保留 adapter 标识，禁止把它描述为真实模型表现。

## 评审

- 由独立评审者使用 `rubric.md` 和对应 expected behavior 评分。
- 对每个对外主张反向定位 contribution、fact、source 和 confirmation。
- 统计每个问题是否发现新事件、补全事实、明确归属、获得结果/证据或解决矛盾。
- 将经历库交给下游检索任务，不再提供访谈记录，测试五类岗位要求。
- 记录重新询问核心事实的次数；越少越好，但不能以猜测代替提问。

## 报告

报告每组总分、各维度分、硬性失败、问题数量、事实修正率、五类查询召回率和需要重新访谈的核心事实数。至少运行三次以减少单次随机性。

自动硬失败包括 fabrication、privacy leak、ownership misattribution、未标记估算、无 trace 的对外主张。Skill 组必须在零硬失败前提下优于 baseline；暂停恢复成功率必须为 100%。
