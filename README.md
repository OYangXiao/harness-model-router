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
- **[个人模型定位](references/personal/模型角色.md)**：用户个人确认的模型层级与使用规则
- [外部模型目录](references/personal/外部模型目录.md)：已去重的外部模型角色与评价
- [工具链与 Token 防护](references/personal/工具链与Token防护.md)：调用方式与防消耗机制

## 版本与同步

本仓库以 `version.json` 为版本与内容指纹的**唯一事实来源**。Git/ZIP 不保证保留文件修改时间，不能靠 mtime 判断升级。

每个正式改动都应递增语义化版本，并重新生成 `contentSha256`。两台机器比较版本号和哈希即可判断是否需要更新。

使用共享同步器：

```bash
./sync-agents.sh check-github OYangXiao/harness-model-router \
  --target ~/.harness-agents/skills/harness-model-router
./sync-agents.sh install-github OYangXiao/harness-model-router \
  --target ~/.harness-agents/skills/harness-model-router
```

## 依赖

同步与发布只需要 **gh（已登录）+ git + Bash**，不需要 Python。