---
name: harness-model-router
description: 探测当前机器可用的 Harness 与大模型，生成按任务分层的本地模型档案；负责渠道去重、能力/成本/配额评估和按需选择。用户想做模型盘点、决定调用哪个模型、减少 token/付费消耗或配置新机器时使用。
version: 0.1.0
---

# Harness Model Router

为产品设计、研究、编码等其他 Agent 提供**当前机器真实可用**的模型清单与调用建议。

## 何时读取本文之外的规则

本文件只覆盖**探测与选模型**。当任务需要多 Agent 协作、并行派发或控制成本时，必须先读下表对应文档——
否则最容易踩的坑（Token 爆炸、子 Agent 无限套娃）不会出现在你的视野里。

| 你要做的事 | 必读 |
|---|---|
| 把复杂任务拆给多个子 Agent 并行执行 | [references/personal/模型角色.md](references/personal/模型角色.md)（总导演 / 主实施 / low 的角色边界） |
| 防止子 Agent 回传过程导致上下文爆炸 | [references/personal/工具链与Token防护.md](references/personal/工具链与Token防护.md)（四道机制） |
| 判断两个模型入口是否重复、该保留哪个 | [references/routing-rules.md](references/routing-rules.md) |

### 多 Agent 协作的三条硬约束

1. **总导演不自己干活。** 派发、汇总、取舍；一旦它开始实现细节，就失去全局视野。
2. **只回传 RESULT 区块。** 子 Agent 的过程文本落盘，不进入上层上下文。
3. **`AGENT_DEPTH` 不放开。** 默认上限 1，子 Agent 不得反向调用付费模型。

完整的调度架构（分工图、并行/串行判断、四道防护机制）见仓库 [README.md](README.md)。

## 原则

1. **先探测，后建议。** 不把某台机器的模型 ID 和配额当成所有机器的默认事实。
2. **机器级缓存，不项目级重复生成。** 档案默认写入用户目录，不依赖某个仓库。
3. **能力和成本必须分开。** 高端模型用于关键判断；普通任务使用已覆盖的免费或低成本模型。
4. **同模型跨渠道不是新能力。** 同一厂商同一模型的多个入口只保留一个常用入口，其他仅作为故障备用。
5. **不盲测。** 未得到用户明确允许时，不发起消耗额度的模型推理；目录和登录探测不等于模型调用。

## 默认输出位置

```
~/.harness-agents/
  registry.json       机器指纹、Harness 探测结果、去重模型目录、角色路由
  registry.md         人类可读的模型说明
  cache/              按模型 ID 保存的最新探测元数据
```

registry.json 必须包含：

```json
{
  "schemaVersion": 1,
  "hostname": "当前主机名",
  "generatedAt": "ISO8601",
  "harnesses": [],
  "models": [],
  "roles": {},
  "probes": {"inferenceAllowed": false, "quotaStatus": "unknown"}
}
```

## 工作流程

### 第一步：询问与探测

先询问用户：

```
- 是否允许读取本机 Harness 的模型目录和登录状态？
- 是否允许发起最小推理以验证配额？默认不允许
- 是否有特定模型或渠道必须保留？
```

只读探测：

```bash
command -v dsh agy codebuddy doubao claude 2>/dev/null
dsh --profile headless --dump-config   # 只读取配置，不发推理
codebuddy models                      # 若命令行为改变，记录实际输出
doubao model list                     # 检查认证与目录
agy models                            # 付费模型仅登记，不盲调
```

可用性状态分开记录：

```
not_installed / not_logged_in / listed / quota_unknown / quota_limited / verified
```

### 第二步：读取角色目录

有现成规则时先读取**本仓库自身的**规则文件：

```
references/personal/模型角色.md
references/personal/外部模型目录.md
references/personal/社区评价.md
references/personal/工具链与Token防护.md
```

**本仓库是这些规则的权威来源。** 使用本 Agent 的项目不应再复制维护同一套模型规则；项目里可以写项目特定的任务偏好，但不得覆盖这里的通用层级。

这些规则只提供初始路由参考；当前机器的可用性仍以探测为准。

### 第三步：去重与替代

按以下键合并：

```
canonicalFamily + modelVersion + variant + reasoningClass
```

不得将以下内容误当独立模型：

- 同一模型在网关、豆包、CodeBuddy 的重复入口。
- 同一模型的 low / medium / high 档位。
- Orchestrator / 路由器等调度器。

对同系高阶模型：

- 可完全上位替代时，旧版不进入默认路由。
- Flash/Lite/Free 只在低延迟、批量或低成本确有价值时保留。
- 不能只按名称判断；公开基准与实际业务表现不一致时，保留真实任务中的分工。

### 第四步：选择任务角色

至少覆盖：

```
implementation       编码与实现
fast_task            快速简单任务
deep_reasoning       深度推理
visual_review        视觉与多模态
financial_research   金融与长程研究
engineering_review   工程二意见
ui_implementation    UI 落地
final_review         关键决策与终审
idea_candidate       一次性创意候选
```

每个角色包含 `primary`、`fallback`、`costClass`、`why`、`doNotUseWhen`。

### 第五步：验证与写回

```bash
python3 <skill-dir>/scripts/probe-harness.py --help
python3 <skill-dir>/scripts/probe-harness.py --write
```

默认只读目录探测并写档案。只有用户明确允许时，才通过 `--allow-inference` 开启最小推理；遇到 402/429 立即停止该渠道。

## 给其他 Agent 的接口

```
读取 ~/.harness-agents/registry.json
按 taskRole 取 primary；不可用才取 fallback
保留调用时间、实际模型 ID、渠道、结果与配额错误
```

不要修改其他 Agent 的业务结论，只提供模型选择和路由依据。

详细模型语义与评价原则见 `references/routing-rules.md`。

## 个人模型定位（当前用户环境）

本仓库保留用户个人已确认的模型定位，不仅提供通用探测规则：

```
references/personal/模型角色.md           免费主力、付费层级、降级与成本红线
references/personal/外部模型目录.md       外部模型去重、角色、公开评价与实测表现
references/personal/工具链与Token防护.md  调用命令、会话复用与 Token 防护
```

这些文件是**用户个人偏好与经验**，不是所有机器的默认事实。换机器时仍须先探测实际渠道与可用性；探测结果不得自动推翻个人层级，除非用户明确要求。
