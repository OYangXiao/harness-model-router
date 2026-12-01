# Harness Model Router

为 Harness 管理本机模型能力：探测渠道、去重、按任务分配模型、记录费用与配额，供产品/研究/编码 Agent 使用。

## 快速开始

```bash
python3 scripts/probe-harness.py --write
```

机器级档案写入 `~/.harness-agents/registry.json` 和 `registry.md`，**不发起模型推理**。

## 文档

- [SKILL.md](SKILL.md)：完整使用规则
- [references/routing-rules.md](references/routing-rules.md)：去重、按需选择与证据等级

## 版本与同步

本仓库以 `version.json` 为版本与内容指纹的**唯一事实来源**。Git/ZIP 不保证保留文件修改时间，不能靠 mtime 判断升级。

每个正式改动都应递增语义化版本，并重新生成 `contentSha256`。两台机器比较版本号和哈希即可判断是否需要更新。

使用共享同步器：

```bash
python3 sync-agents.py check-github OYangXiao/harness-model-router \
  --target ~/.harness-agents/skills/harness-model-router
python3 sync-agents.py install-github OYangXiao/harness-model-router \
  --target ~/.harness-agents/skills/harness-model-router
```