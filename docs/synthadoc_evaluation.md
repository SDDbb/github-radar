# Synthadoc 隔离评估

评估日期：2026-06-21  
仓库：[axoviq-ai/synthadoc](https://github.com/axoviq-ai/synthadoc)  
评估版本：`0.9.0` / `f05c0dee35c4526023b0fe83f258f4f59c292489`

## 结论

**不接入 WeyRAG、Obsidian 或 Codex MCP，移除临时安装，并在 GitHub Radar 中拒绝冷却 90 天。**

Synthadoc 的“摄取时把资料编译成可浏览 Wiki”思路值得参考，但当前实测产物会漏掉关键数值契约，
甚至把早期草案概念覆盖到已经落地的最终实现上。它还需要 LLM、常驻 FastAPI 服务、SQLite、
Wiki 生命周期和可选 Obsidian/MCP，明显重叠于工作区已有的
`PROJECT_CONTEXT + README + rg + WeyRAG + Obsidian`。

## 评估边界

- 源码只克隆到 `/tmp`，依赖只安装在临时 `uv` 虚拟环境。
- 使用独立 HOME、缓存和 Wiki 目录，没有执行项目提供的安装脚本、Hooks 或 Claude Code provider。
- 只输入 `sample-project/docs/plan_maintenance_vs_growth_capex.md` 一份非敏感文档。
- 为兼容 OpenAI 接口，临时用本机 `cheap-llm-router --tier flash` 做了一次隔离生成；未上传整个仓库。
- 评估结束后停止服务并清理所有临时源码、虚拟环境、Wiki 和接口适配脚本。

## 实测结果

| 项目 | 结果 |
|---|---|
| 离线测试 | `1610 passed, 1 skipped, 4 deselected`，46.47 秒 |
| 临时安装体积 | 约 267 MB |
| 服务常驻内存 | 约 126 MB RSS |
| 最小 MCP 描述 | 12 个工具，约 1,695 tokens，尚未包含 server instructions |
| CAPEX 源文档 | 10,592 bytes |
| 生成 Wiki 页面 | 2,211 bytes，英文，4 个 Wiki 链接，0 条行级引用 |
| Synthadoc 检索 | 约 0.12 秒 / 39 MB RSS |
| `rg` 精确检索 | 小于 0.01 秒 / 7 MB RSS |

### 生成质量

CAPEX 页面漏掉了会直接影响实现和判断的事实：

- `11% / 10% / 9%` 三档折现率；
- `total_mv_cny = total_mv × 10,000` 的单位修复；
- 固定资产/营收取前三个有效年度中位数；
- `CFO - 维护 CAPEX` 现金桥；
- 已完成的测试和代表样本 smoke 结果。

更严重的是，生成页写成 “sales-to-capital ratio，通常取 5 年”，而源文档的最终实现已经明确为
“前三个有效年度的固定资产/营收中位数”。这不是单纯压缩，而是把旧草案覆盖到了最终事实。

查询“现金桥 中位数”没有结果；查询 `total_mv_cny` 却返回了不包含该词的页面。对于当前以
精确字段、公式和状态契约为主的工作区，这种模糊命中不如直接读取 README 和 `rg` 可靠。

### 溯源与审计

README 主张重要陈述带 `^[filename:L-L]` 行级来源，但：

- 内置示例 Wiki 有 11 个正文页、63 个 Wiki 链接、0 条行级引用；
- 示例 source hash 是 placeholder，source size 为 0；
- 本次实际生成页同样只有文件级 source 记录，没有行级引用；
- `lint` 与 `audit citations` 仍报告 0 个引用问题。

因此当前审计工具无法验证它最重要的“claim-level provenance”承诺。

## 成本与安全

Radar 原先把它判断成“无需 API Key、接入成本低”，与 README 完整先决条件不符。实际至少需要
一种 LLM API Key，或自行运行 Ollama/Claude Code/Opencode；完整体验还引入常驻服务、SQLite、
Wiki 注册表、Obsidian 插件和 MCP。

项目默认不启用 Hooks，这一点设计较稳妥；但启用后可通过 `shell=True` 执行命令。Claude Code
provider 还会使用 `--dangerously-skip-permissions`。本次评估没有启用这些路径。

## 可借鉴但不接入的设计

- 把“候选资料 → 草稿 → 审阅 → 发布/归档”做成显式生命周期；
- 在摄取时记录模型、token、耗时和来源，避免把生成成本藏在查询阶段；
- 生成式知识页必须通过精确事实基准：数值、单位、状态和最终决策不可丢失；
- 如果产品宣称行级溯源，lint 必须把“零引用”视为失败，而不是通过。

这些模式可以按需本地化到现有 WeyRAG/Obsidian 流程，不值得为此保留 Synthadoc 服务。

## 重新评估条件

只有同时满足以下条件才值得提前解除冷却：

1. 实际生成页稳定提供可验证的行级引用；
2. 对数值、公式、单位和最终实现状态的回归基准通过；
3. 静态编译模式无需常驻服务或全量 MCP；
4. 相比 `PROJECT_CONTEXT + README + rg` 有可测量的净检索收益。

独立的 DeepSeek Flash 计划审阅也建议不接入、不保留服务；最终退役决定由本次本地实测作出。
