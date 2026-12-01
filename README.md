# Harness Model Router

> 一句话：让一台机器上**多个 AI 协作而不烧钱**——探测本机真实可用的模型，按能力与成本分层，
> 让一个"总导演"把复杂任务拆给多个子 Agent 并行执行，同时用四道机制挡住 Token 爆炸。

本文给两种读者：想**装到新机器**的人看「快速开始」和「安装」；想让 Agent**接管复杂任务**的人看「多 Agent 调度架构」。

---

## 这个仓库解决什么

一台机器上往往同时挂着好几个模型入口：公司网关、OpenRouter、豆包、CodeBuddy、本地 Ollama……

于是有三个问题：

1. **不知道有什么**。目录里有 30 个模型 ID，但哪些真能用、哪些要付费、上下文多大，没人清楚。
2. **乱用贵的**。一个改 3 个文件的小任务，可能被派给了顶级模型。
3. **越派越贵**。让 AI 把任务派给另一个 AI，子 Agent 又把结果全量回传，Token 直接爆炸——这是多 Agent 最容易踩的坑。

本仓库提供三层答案：

| 层 | 解决什么 | 在哪 |
|---|---|---|
| **探测** | 本机到底有什么模型 | `scripts/probe-harness.py` → `registry.json` |
| **路由** | 什么任务该给谁 | [references/routing-rules.md](references/routing-rules.md)、[references/personal/模型角色.md](references/personal/模型角色.md) |
| **防护** | 多 Agent 协作时怎么不炸预算 | [references/personal/工具链与Token防护.md](references/personal/工具链与Token防护.md) |

---

## 快速开始

```bash
python3 scripts/probe-harness.py --write
```

输出到用户目录（**机器级，不跟着项目走**）：

```
~/.harness-agents/
  registry.json    机器指纹、Harness 探测结果、去重模型目录、角色路由
  registry.md      人类可读的模型说明
  cache/           按模型 ID 保存的最新探测元数据
```

> **只探测，不推理。** 读取 `/models` 目录和登录状态不等于调用模型，不消耗任何配额。
> 只有用户明确要求时才会发起真实推理。

---

## 多 Agent 调度架构

这是本仓库的核心，也是它区别于普通"模型清单"的地方。

### 分工

```
        用户
          │  复杂任务（"把这三个模块重构并跑通测试"）
          ▼
      ┌─────────┐
      │ 总导演   │  只有它做全局判断：拆解、分配、汇总、取舍
      └────┬────┘
           │  派发子任务（各自独立上下文）
     ┌─────┼─────┬─────────┐
     ▼     ▼     ▼         ▼
   子A   子B   子C   ...  子N    ← 并行执行，能力按任务匹配
     │     │     │         │
     └─────┴──┬──┴─────────┘
              │  只回传 RESULT 区块（不是全部过程）
              ▼
          总导演汇总 → 用户
```

**总导演不做具体活。** 它只负责判断：这个任务拆成几块、每块给哪个模型、结果怎么合并。
一旦总导演开始自己写代码，它就失去了全局视野——这是最常见的失败模式。

### 角色分层

具体层级以 [references/personal/模型角色.md](references/personal/模型角色.md) 为准，这里是判断口径：

| 角色 | 什么时候用 | 典型任务 |
|---|---|---|
| **终审 / 高端** | 不可逆决策、重大合规 | 架构选型、对外承诺 |
| **总导演** | 多步骤、≥2 个子任务、需要串并行编排 | 跨模块重构、多源调研 |
| **主实施** | 单模块但需要完整推理 | 实现一个完整功能 |
| **low（默认）** | 变更 ≤3 文件、只需派发或汇总 | 改配置、跑测试、格式转换 |

> **默认往低走。** 拿不准时选低一档——贵模型的高质量回答，抵不过十次低效调用的成本。

### 并行与串行

```
能并行 → 必须并行          子任务之间无依赖（改 3 个独立文件）
必须串行 → 只有依赖时      子任务的输入来自另一个的输出
批处理 → 合并同构子任务    10 个文件同样的改动，一次调用比 10 次便宜
```

### 防 Token 爆炸：四道机制

多 Agent 协作最危险的不是模型贵，而是**上下文层层放大**：子 Agent 的完整过程被灌回总导演，
总导演再传给下一层，Token 指数级增长。本仓库用四道机制挡住：

#### 1. AGENT_DEPTH 递归上限（最关键）

```bash
MAX_DEPTH=1    # 只允许人类手动触发付费模型
DEPTH=${AGENT_DEPTH:-0}
[ ${DEPTH} -ge ${MAX_DEPTH} ] && exit 2
export AGENT_DEPTH=$((DEPTH + 1))
```

**效果**：子 Agent 无法反向调用付费模型，从根上杜绝"无限套娃"。

#### 2. MCP 结构化往返

```javascript
// 子 Agent 的 stdout 不直接进入上层上下文
const marker = /-{2,}\s*RESULT\s*-{2,}/i
// 过程文本落盘 /tmp/agent-runs/，只有 RESULT 区块回传
```

**效果**：子进程输出不会灌进上层模型上下文。总导演看到的是一行结论，不是 500 行日志。

#### 3. 输出截断 + 落盘

```javascript
const MAX_OUTPUT_CHARS = 6000  // 约 2k tokens
finalText.length > MAX_OUTPUT_CHARS
  ? payload.slice(0, MAX_OUTPUT_CHARS) + "[...截断...]"
  : payload
```

**效果**：单次回传有硬上限。超出的部分进文件，需要时再按需读取。

#### 4. sessionId 续接

多步任务复用同一个会话，避免每步重新交代背景——实测缓存命中率 **93%**。

**效果**：同样的上下文只付一次钱。

> 完整的调用命令、探针脚本与余额熔断见
> [references/personal/工具链与Token防护.md](references/personal/工具链与Token防护.md)。

---

## 安装

### 推荐：共享同步器（带完整性校验）

```bash
# 先装同步器本身（只需要一次）
gh repo clone OYangXiao/agent-skills ~/.harness-agents/agent-skills
chmod +x ~/.harness-agents/agent-skills/*.sh

# 再装各 Skill
~/.harness-agents/agent-skills/sync-agents.sh install OYangXiao/harness-model-router
~/.harness-agents/agent-skills/sync-agents.sh install OYangXiao/product-discovery
```

安装位置固定为 `~/.harness-agents/skills/<name>/`。

**为什么不用 git clone 了事**：同步器会用 `version.json` 的 `contentSha256` 校验内容完整性。
哈希不符就拒绝安装，避免拿到半截或被人改过的规则。

### 检查升级

```bash
~/.harness-agents/agent-skills/sync-agents.sh check OYangXiao/harness-model-router
```

版本号和内容哈希都相同 → 无需更新。**不要用文件修改时间判断**——Git 不保留源文件 mtime。

---

## 文档地图

| 文档 | 内容 |
|---|---|
| [SKILL.md](SKILL.md) | Agent 读取的完整使用规则（Skill 入口） |
| [references/routing-rules.md](references/routing-rules.md) | 去重键、按需选择顺序、证据等级 |
| [references/personal/模型角色.md](references/personal/模型角色.md) | **个人确认的模型层级与调用规则** |
| [references/personal/外部模型目录.md](references/personal/外部模型目录.md) | 已去重的外部模型与评价 |
| [references/personal/工具链与Token防护.md](references/personal/工具链与Token防护.md) | **调用命令 + 四道防护机制** |
| [proofs/](proofs/) | 方案演进存档、A/B 实测、80 角色 × 28 模型评审 |

---

## 版本与同步约定

`version.json` 是版本与内容指纹的**唯一事实来源**：

```json
{
  "id": "harness-model-router",
  "version": "0.4.6",
  "contentSha256": "75945f83...",
  "releasedAt": "2026-12-01T16:20:00Z"
}
```

**每次正式修改都必须重跑发布脚本**，否则同步器会因哈希不符拒绝安装：

```bash
~/.harness-agents/agent-skills/release-agent.sh . 0.4.7
```

> 这不是形式主义。曾经因为发布后改内容没重算哈希，导致新机器装不上——校验拦住了，
> 但也说明流程必须守。

---

## 依赖

只需要 **gh（已登录）+ git + Bash**。探测脚本用 Python 3。

## 相关仓库

| 仓库 | 职责 |
|---|---|
| [product-discovery](https://github.com/OYangXiao/product-discovery) | 产品调研方法论（本仓库的常见调用方） |
| [agent-skills](https://github.com/OYangXiao/agent-skills) | 同步、版本与发布工具（本仓库的安装器） |
| [ashare-agent-kit](https://github.com/OYangXiao/ashare-agent-kit) | A 股投顾 Agent 工程（消费本仓库规则） |
| [dsh-im-per-chat](https://github.com/OYangXiao/dsh-im-per-chat) | DSH 飞书 IM 每群独立会话插件 |
