# 脚手架工具链

> 所有可调用工具的入口、命令和防 token 爆炸机制。

## 一、调用工具清单

### 1. 模型调用（通过 MCP）

```bash
# 先启动 MCP 服务（供 agy 调用）
agy mcp add dsh_agent node ~/bin/dsh-agent-mcp

# 然后在 Gemini 会话中使用
delegate(task: "任务描述", model: "saas-kimi-k31-pro", effort: "low", cwd: "/path/to/project")
```

**可用模型**：

| model id | 用途 | 档位 |
|---|---|---|
| saas-kimi-k31-pro | 编码主力（默认）| low / medium / high |
| saas-glm-53 | 快速执行 / 备份 | low |
| saas-deepseek-v4-pro | 深度推理 | medium / high |
| saas-deepseek-v41-flash | 快速探索 / 多模态 | low |
| saas-deepseek-v4-flash | 批量常规 | low |
| saas-deepseek-flash-latest | 极速压缩 | low |
| saas-glm-52 | 备用编码 | low |

### 2. 直接命令调用

```bash
# DSH headless（单次任务）
dsh --profile headless --permission-mode danger-full-access --approval-policy never "任务"

# A/B 对比（两模型各跑一次）
ab-run "任务描述" [标记名]

# 豆包 / CodeBuddy（限额，先探针）
直接访问目标模型；失败时记录当前会话

# 调用 agy（仅人类手动）
ask-agy "任务"
```

### 3. 演示服务

```bash
pnpm demo:hub      # Signal Hub（18788）
pnpm demo:broker   # 假券商 MCP
pnpm demo:dsh      # DSH Web（宿主，3080）

# 演练专用（隔离端口，采完即关）
dsh web --patch ./dsh-ashare.patch.yml --port 3090 --no-open
```

## 二、防 Token 爆炸机制

### 1. AGENT_DEPTH 递归上限（最关键）

```bash
# ask-agy / dsh-work 脚本内置
MAX_DEPTH=1    # 只允许人类手动触发付费模型
DEPTH=${AGENT_DEPTH:-0}
[ ${DEPTH} -ge ${MAX_DEPTH} ] && exit 2   # 直接拒绝
export AGENT_DEPTH=$((DEPTH + 1))
```

**效果**：子代理无法反向调用付费模型，防止无限套娃。

### 2. MCP 结构化往返

```javascript
// dsh-agent-mcp 只回传 RESULT 区块
const marker = /-{2,}\s*RESULT\s*-{2,}/i
// 过程文本落盘 /tmp/agent-runs/，不进上层上下文
```

**效果**：子进程的 stdout 不会灌进上层模型上下文。

### 3. 输出截断 + 落盘

```javascript
const MAX_OUTPUT_CHARS = 6000  // 约 2k tokens
finalText.length > MAX_OUTPUT_CHARS
  ? payload.slice(0, MAX_OUTPUT_CHARS) + "[...截断...]"
  : payload
```

### 4. sessionId 续接

多步任务复用会话，避免重复交代背景（实测缓存命中率 93%）。

### 5. 余额熔断

```bash
# 豆包 / CodeBuddy 探针
直接访问目标模型；失败时记录当前会话

# 状态三态：
available    → 正常使用
exhausted    → 熔断 24h，0 token
degraded     → 冷却 5 分钟
```

## 三、关键教训

1. **配置变更必须同步到文档 + MCP enum + 调用方**，不能只改一边
2. **演练实例用完立刻关**，否则抢飞书连接
3. **绝不杀 3080**，那是会话宿主
4. **UI 截图必须真实渲染**，不能用 JSON 或示意图冒充
5. **问题先汇总再修**，不要边发现边改