# codebase-memory-mcp 退役评估记录

评估日期：2026-06-20  
退役日期：2026-06-21  
评估版本：`v0.8.1`  
上游发布：[DeusData/codebase-memory-mcp v0.8.1](https://github.com/DeusData/codebase-memory-mcp/releases/tag/v0.8.1)

## 结论

该候选已从本机退役。评估二进制、软链接、独立缓存和临时仓库副本均已移除；未注册工作区
全局 MCP，也从未安装 Agent Hooks 或自动修改 Codex / Claude 配置。Radar 已对
`DeusData/codebase-memory-mcp` 设置 90 天拒绝冷却，截至 2026-09-19。

保留本文和可重复基准脚本，作为以后评估源码图谱工具的证据模板。该工具能快速生成代码结构图、
符号信息和部分调用关系，但在 `sample-project` 上系统性漏掉 Python 跨文件调用者，且十项查询的总耗时
和输出量都高于直接 `rg`。当前工作区已有 `PROJECT_CONTEXT + rg + 精确打开文件`，继续维护这个
候选的收益不足以覆盖复杂度。

## 隔离边界

- 下载发布包及官方 `checksums.txt` 后先校验 SHA-256。
- Linux amd64 二进制 SHA-256：
  `58a0e1a968dacd324cde582a1f40fd9ea07b9f98e5529ab571757136563504db`
- 未运行上游 `install.sh` 或 `codebase-memory-mcp install`。上游安装脚本默认会继续执行自动配置，
  因而本次只手工复制二进制。
- 评估期间使用的二进制软链接、版本目录和独立缓存已于 2026-06-21 删除。
- 被索引对象是 `/tmp/eval-cbm-sample-project` 临时副本，不是实际 `sample-project` 工作树。
- 临时副本也已随退役删除。
- 评估前后 Codex 配置文件哈希不变，实际项目内也未生成 `.codebase-memory`。

## 索引结果

临时副本共复制 454 个文件，工具索引其中 255 个相关文件：

- 索引耗时：约 0.52 秒
- 峰值内存：约 296 MB
- 节点：2,909
- 边：9,952
- 主要语言：Python 193 个文件、YAML 12 个、Bash 6 个
- 主要关系：`CALLS` 2,427、`USAGE` 2,505、`IMPORTS` 539、`TESTS` 59

它能较好地给出入口、热点、生产与测试同名符号、函数源码和出站调用概览。

## 十项查询基准

同一临时副本上，以结构化查询对比直接 `rg`。`rg` 基线使用脚本中逐项声明的精确符号或文本
模式，不做 AST 解析；因此它衡量的是本工作区常用的“快速定位事实”路径，并非与图谱工具
完全等价的能力测试。

| 指标 | codebase-memory-mcp | rg |
|---|---:|---:|
| 正确项 | 9 / 10 | 10 / 10 |
| 总耗时 | 143.763 ms | 58.888 ms |
| 总输出 | 49,315 bytes | 27,677 bytes |

唯一失败项是“谁调用 `analyze_maintenance_capex`”：工具的入站 `trace_path` 返回空列表，
但 `rg` 正确定位到 `MarketScanRunner.run` 和单元测试中的调用。出站辅助函数、源码片段、
`total_mv_cny` 影响范围、CLI 入口和测试覆盖均能找到。

随后又专项检查了五个有真实调用点的符号：
`analyze_maintenance_capex`、`fetch_balancesheet_history`、`fetch_income_history`、
`fetch_cashflow_history` 和 `discounted_cash_flow`。前四项的入站调用均返回空；最后一项只找到
同文件内的 `evaluate_company`，仍漏掉维护 CAPEX 模块中的跨文件调用。这说明缺陷不是单个偶发
样本，而是当前版本对 Python 跨文件调用解析的系统性限制。

原始结果位于不入库的
`data/evaluations/codebase-memory-mcp-v0.8.1-sample-project.json`，复测脚本为
`tools/evaluate_codebase_memory.py`。

## 重新考虑条件

默认不再投入改造。只有同时满足以下条件才重新评估：

1. 上游版本明确修复 Python 导入函数的跨文件 caller resolution。
2. 提供紧凑输出模式，避免结构查询输出大量低相关上下文。
3. 工作区出现仅靠 `rg` 明显难以理解、规模至少达到 5 万节点的大型或多语言仓库。

若未来复测，仍须使用临时仓库副本和独立缓存。只有正确性、输出密度和真实工作流收益都通过，
才考虑注册只读 MCP；Hooks 和自动配置继续单独审批。
