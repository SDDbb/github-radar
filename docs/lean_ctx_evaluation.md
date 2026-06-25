# lean-ctx 退役评估记录

评估与退役日期：2026-06-21  
评估版本：`v3.8.11`  
上游仓库：[yvgude/lean-ctx](https://github.com/yvgude/lean-ctx)  
上游发布：[v3.8.11](https://github.com/yvgude/lean-ctx/releases/tag/v3.8.11)

## 结论

不接入全局 MCP，也不保留独立 CLI。评估二进制、XDG 数据目录、daemon 状态和 `sample-project`
临时副本均已清理。Radar 已对 `yvgude/lean-ctx` 设置 90 天拒绝冷却，截至 2026-09-19。

它的文件结构压缩和大段测试输出压缩确实有效，但当前工作区已经使用
`PROJECT_CONTEXT → rg → 按行打开 → 最小测试输出`，通常不会把整份大文件或无差别命令输出交给
模型。为了获得偶发收益而给每轮请求增加 MCP 固定上下文，净 Token 收益不成立。

## 安全与隔离

- 下载官方 Linux x86_64 GNU 发布包和 `SHA256SUMS`，压缩包校验通过。
- 发布包 SHA-256：
  `fab37f84639b677deed6613c7c324e13c395adf4c28e6e0dc2ba27f58e5b417c`
- 未运行 `onboard`、`setup`、shell hook、Codex MCP 注册或 Agent 规则注入。
- 所有正式测试使用独立 XDG 目录和 `/tmp/lean-ctx-sample-project` 临时副本。
- 早期直接运行帮助命令仍自动启动 daemon 并创建用户数据目录；发现后已停止并清理。这说明即使
  不运行 setup，CLI 也不是完全无副作用。
- Codex 配置、shell 配置和真实 `sample-project` 工作树未修改。

## 实测结果

临时副本包含 335 个文件，约 4.9 MB。

### 文件读取

| 文件 | 原始 bytes | 模式 | 输出 bytes | 结果 |
|---|---:|---|---:|---|
| `market_scan.py` | 46,591 | `map` | 698 | 结构定位有效，保留顶层 API 和行号 |
| `market_scan.py` | 46,591 | `signatures` | 2,660 | 方法清单较完整 |
| `maintenance_capex.py` | 12,332 | `auto` | 12,333 | 自动模式基本原样返回 |
| `maintenance_capex.py` | 12,332 | `map` | 1,406 | 结构定位有效 |
| `README.md` | 11,840 | `auto` | 11,841 | 自动模式原样返回 |
| `README.md` | 11,840 | `map` | 190 | 只保留标题层级 |

官方 benchmark 在该副本上宣称 Python `map` 节约 95.3%，但该指标只衡量压缩后的结构保留，
不能证明修改代码时信息足够。真正编辑仍需展开目标函数正文。

文档给出的 CLI `lines:680-800` 在实测中被当作未知模式并回退为 46,592 bytes 全文；源码中的
MCP renderer 支持该模式，但 CLI 路径行为不一致。

### Shell 输出

必须通过管道捕获，才能触发真实压缩；重定向到普通文件会被工具有意原样透传。

| 命令类型 | 原始 bytes | 压缩 bytes | 判断 |
|---|---:|---:|---|
| `git status --short` | 13 | 13 | 无收益 |
| 小型 `git diff` | 414 | 384 | 收益很小 |
| `git log -p --all` | 2,333,466 | 2,327,273 | 几乎无收益 |
| 无差别百万字节 `rg` | 1,004,894 | 8,996 | 压缩明显，但命令本身不应这样写 |
| `pytest -vv` | 6,966 | 880 | 压缩有效，但 `pytest -q` 已能避免这些输出 |

### 固定上下文成本

默认 lean 工具面：

- 14 个工具
- schema 约 2,257 Token
- server instructions 约 360 Token

显式最小配置、关闭规则注入后：

- 7 个工具
- schema 约 999 Token
- server instructions 约 360 Token
- 合计约 1,359 Token/轮

即使只计算 10 轮会话，固定成本也约为 13,590 Token。只有频繁读取整份大型文件或产生大量可压缩
命令输出时才可能回本，而这并不是当前工作区的正常操作方式。

## 可借鉴而不接入的部分

1. 为工具统计“每轮固定 schema / instructions 成本”，而不只宣传被处理流量的压缩率。
2. 大文件先输出结构和准确行号，再按目标符号展开。
3. 命令输出只有在明显冗长时才压缩；短输出应原样保留。

这些原则可继续用于优化 Codex 的现有搜索习惯和 Radar 候选基准，无需维护 lean-ctx 本身。

## 重新考虑条件

只有同时满足以下条件才重新评估：

1. Codex 可按需加载 MCP 工具 schema，而不是每轮携带固定工具面。
2. CLI 与 MCP 的行段读取行为一致。
3. 工作区实际任务证明经常产生无法通过精确 `rg`、按行读取或安静测试参数避免的大输出。

