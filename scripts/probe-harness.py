#!/usr/bin/env python3
"""Read-only Harness model inventory and machine-scoped registry.

No model inference is performed. Credentials are never written.
"""
import argparse, datetime, json, os, platform, re, subprocess, sys, time
from pathlib import Path

DEFAULT_DIR = Path.home() / ".harness-agents"
DEFAULT_ROLES = {
    "implementation": "编码与实现",
    "fast_task": "快速简单任务",
    "deep_reasoning": "深度推理与根因排查",
    "visual_review": "视觉与多模态评审",
    "financial_research": "金融与长程研究",
    "engineering_review": "工程二意见",
    "ui_implementation": "UI 与视觉落地",
    "final_review": "关键决策与最终审查",
    "idea_candidate": "一次性创意候选",
}

FAMILY_PATTERNS = [
    (re.compile(r"kimi.*k3[._-]?1", re.I), "kimi-k3.1"),
    (re.compile(r"deepseek.*v4[._-]?1", re.I), "deepseek-v4.1"),
    (re.compile(r"deepseek.*v4.*pro", re.I), "deepseek-v4-pro"),
    (re.compile(r"glm[._-]?5[._-]?4", re.I), "glm-5.4"),
    (re.compile(r"glm[._-]?5[._-]?3", re.I), "glm-5.3"),
    (re.compile(r"glm[._-]?5[._-]?2", re.I), "glm-5.2"),
    (re.compile(r"qwen.*4.*max", re.I), "qwen-4-max"),
    (re.compile(r"qwen.*3[._-]?8.*max", re.I), "qwen-3.8-max"),
    (re.compile(r"mimo.*v2[._-]?6", re.I), "mimo-v2.6"),
    (re.compile(r"claude.*opus.*5[._-]?5", re.I), "claude-opus-5.5"),
    (re.compile(r"claude.*sonnet.*5[._-]?5", re.I), "claude-sonnet-5.5"),
    (re.compile(r"claude.*haiku.*5[._-]?5", re.I), "claude-haiku-5.5"),
    (re.compile(r"hy4", re.I), "hy4"),
    (re.compile(r"step[._-]?5", re.I), "step-5"),
]

def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def run(cmd, timeout):
    start=time.monotonic()
    try:
        p=subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return {"command": cmd, "exitCode": p.returncode,
                "output": (p.stdout+"\n"+p.stderr)[:40000],
                "elapsedSeconds": round(time.monotonic()-start,2)}
    except subprocess.TimeoutExpired:
        return {"command":cmd,"exitCode":None,"error":"timeout",
                "elapsedSeconds":round(time.monotonic()-start,2)}
    except OSError as e:
        return {"command":cmd,"exitCode":None,"error":str(e)}

def model_lines(text):
    out=[]
    for line in text.splitlines():
        s=line.strip().strip("|")
        if not s or s.startswith("用法") or "Switch with" in s: continue
        ids=re.findall(r"`([^`]+)`",s)
        if not ids: ids=re.findall(r"(?:^|\s)(person-[\w.-]+|openrouter/[\w./:-]+|[a-zA-Z][\w.-]+/[\w./:-]+)(?:\s|$)",s)
        if ids: out.append(ids[0])
    return list(dict.fromkeys(out))

def canonical(mid):
    if any(x in mid.lower() for x in ["agents.md","opus 5.5"]): return mid.lower()
    for pattern,family in FAMILY_PATTERNS:
        if pattern.search(mid): return family
    return mid.lower()

def variant(mid):
    l=mid.lower()
    for v in ["highspeed","flash","lite","free","pro","max","preview","std"]:
        if v in l: return v
    return "standard"

def availability(text, code):
    t=text.lower()
    if "auth_unavailable" in t or "login" in t and "请" in t: return "not_logged_in"
    if "quota" in t or "429" in t or "402" in t: return "quota_limited"
    if code==0: return "listed"
    return "unknown"

def main():
    ap=argparse.ArgumentParser(description="Detect local Harness model catalogs without inference")
    ap.add_argument("--write", action="store_true", help="Write ~/.harness-agents/registry.json and registry.md")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_DIR)
    ap.add_argument("--allow-inference", action="store_true", help="Not implemented; refuse rather than silently infer")
    ap.add_argument("--timeout", type=int, default=60)
    args=ap.parse_args()
    if args.allow_inference:
        ap.error("inference is intentionally not implemented; explicitly test and audit it before use")
    harnesses=[("dsh",["dsh","--profile","headless","--dump-config"]),
               ("agy",["agy","models"]),
               ("codebuddy",["codebuddy","models"]),
               ("doubao",["doubao","model","list"]),
               ("claude",["claude","--version"])]
    results=[]; all_models=[]
    for name,cmd in harnesses:
        if not __import__("shutil").which(cmd[0]):
            results.append({"id":name,"status":"not_installed"}); continue
        r=run(cmd,args.timeout)
        ids=model_lines(r.get("output",""))
        status=availability(r.get("output",""),r.get("exitCode"))
        results.append({"id":name,"status":status,"modelCount":len(ids),
                        "elapsedSeconds":r.get("elapsedSeconds"),
                        "exitCode":r.get("exitCode"),"error":r.get("error")})
        for mid in ids:
            all_models.append({"id":mid,"channel":name,"canonicalFamily":canonical(mid),
                               "variant":variant(mid),"status":status,
                               "costClass":"unknown"})
    registry={"schemaVersion":1,"hostname":platform.node(),"generatedAt":now_iso(),
              "harnesses":results,"models":all_models,"roles":DEFAULT_ROLES,
              "probes":{"inferenceAllowed":False,"quotaStatus":"unknown"},
              "policy":{"dedupeCrossChannel":True,"preserveModelDifferences":True,
                        "randomRouterFallbackOnly":True,"noImplicitPaidInference":True}}
    if not args.write:
        print(json.dumps(registry,ensure_ascii=False,indent=2)); return
    args.out_dir.mkdir(parents=True,exist_ok=True)
    (args.out_dir/"cache").mkdir(exist_ok=True)
    (args.out_dir/"registry.json").write_text(json.dumps(registry,ensure_ascii=False,indent=2)+"\n")
    md=["# 本机 Harness 模型档案","",f"- 主机：{registry['hostname']}",f"- 生成：{registry['generatedAt']}",f"- 推理探测：未执行",f"- 配额：{registry['probes']['quotaStatus']}","", "## Harness","", "| Harness | 状态 | 模型条目 |","|---|---|---:|"]
    md += [f"| {h['id']} | {h['status']} | {h.get('modelCount',0)} |" for h in results]
    md += ["","## 模型入口（去重键见 JSON）","","| ID | 渠道 | 归一化系列 | 变体 |","|---|---|---|---|"]
    md += [f"| `{m['id']}` | {m['channel']} | {m['canonicalFamily']} | {m['variant']} |" for m in all_models]
    md += ["","**说明**：目录条目不保证可推理；费用与配额需单独验证。跨渠道相同模型仅作备用，不构成独立意见。","", "角色路由需结合当前项目规则和实际调用结果补充，不由此脚本猜测。"]
    (args.out_dir/"registry.md").write_text("\n".join(md)+"\n")
    print(f"Wrote {args.out_dir}/registry.json and registry.md")

if __name__=="__main__": main()