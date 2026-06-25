# kreuzberg 隔离评估（计划 / 待执行）

评估状态：**pending — 尚未下载、尚未运行**
仓库：[kreuzberg-dev/kreuzberg](https://github.com/kreuzberg-dev/kreuzberg)
评估版本：待填（执行时锁定具体 release tag + 校验 SHA-256）
来源：GitHub Radar 2026-06-24 日报，78.8 分，目标 `weyrag / 知识检索`，接入成本 `medium`，支持 MCP。

## 为什么评估它

它是唯一一个映射到工作区**真实未解问题**的日报候选：异构 PDF/HTML 的**数字保真抽取**。
现有做法分散在多处且各自手写：

- `06-knowledge/value-investing/source/buffett-letters/build_letters.py`：`pdftotext -layout`（1998–2024 PDF）+ HTML 等宽块解析，靠版式保业绩对照表「年份与数字同行」。
- 半导体情报 / sample-project semi：巨潮中文披露 PDF 抽取。
- booklib：电子书 → 向量检索的正文抽取。

这些都吃同一个难点：**抽取时不能丢失或错位数字**（参见根记忆 `number-critical-extraction` 三关：版式保对齐 + 分段检测 + 抽样校验已知真值）。kreuzberg 自称多语言文档智能框架，值得看它的抽取技术能否**统一并超过**现有 `pdftotext -layout` 基线。

## 评估目标（明确"借鉴什么 / 不接入什么"）

- **借鉴方向**：抽取管线技术——版式还原、表格/数字对齐、多格式（PDF/HTML/OCR）统一接口。
- **明确不做**：不注册常驻 MCP；不接入 weyrag/Obsidian/Codex；不运行上游 `install.sh` / setup / hooks；不改 Codex/Claude 配置。沿用 codebase-memory / lean-ctx / synthadoc 三次退役评估确立的隔离纪律。

## 隔离边界（执行时必须遵守）

- 源码只 clone 到 `/tmp/kreuzberg-eval`，依赖只装在临时 `uv` 虚拟环境，独立 HOME / XDG / 缓存目录。
- 下载发布包后先校验官方 `SHA256SUMS`，把哈希记入本文（对齐前三份评估的做法）。
- 不执行任何上游安装脚本、shell hook、MCP 注册、Agent 规则注入；评估前后对比 Codex/Claude 配置文件哈希，必须不变。
- 输入只用**非敏感**样本副本，绝不指向真实工作树原件。
- 走 Clash 代理拉取（境外源）；境内巨潮样本若需联网另行剥代理直连。
- 评估结束删除临时源码、venv、缓存与所有产物。

## 数字保真基准（核心，pass/fail 由它决定）

固定 3 类异构样本，每类同时跑 **kreuzberg** 与**现有基线**，逐字段比对已知真值：

| 样本 | 现有基线 | 已知真值校验点 |
|---|---|---|
| 一篇含业绩对照表的巴菲特信 PDF（如 2008 或 2020） | `pdftotext -layout` → build_letters.py | 表内逐行「年份 ↔ 数字」是否同行对齐、数字零改写 |
| 一篇巨潮中文披露 PDF（华峰/长川半年报） | 当前 semi_filings 抽取 | 营收/净利/关键比率数字与单位（万元/亿元）保真 |
| 一篇 1977–1997 的 HTML 信（等宽 `<PRE>` 表） | build_letters.py HTML 路径 | ASCII 表对齐是否保住、实体解码无误 |

**判定标准（任一不过即整体判失败，对齐 synthadoc「零行级引用即审计失败」的硬线）：**

1. **数字保真**：抽出的每个校验点数字 ≡ 源件，零改写、零幻觉、零单位漂移。
2. **对齐**：业绩表「年份 ↔ 数字」同行关系保留，不串行。
3. **净收益**：抽取质量需**明显优于**现有 `pdftotext -layout`，否则不值得引入新依赖（成本/复杂度参照 lean-ctx 的「净收益」纪律：算上新依赖与维护面，而非只看单点更漂亮）。
4. **副作用**：全程无 install.sh、无 MCP 注册、无配置改动。

## 接入 / 退役决策

- **退役（默认倾向）**：若数字保真不优于现有基线，或收益不足以覆盖新依赖复杂度 → 写退役记录 + Radar 90 天拒绝冷却，沿用前三份评估格式。
- **部分借鉴**：若某一抽取技术（如表格还原）确实更强 → 只把**技术**移植进 build_letters.py / semi_filings，不引入 kreuzberg 本体，更不引入 MCP。届时可在 `github_radar/inspiration.py` 的 `REPLAY_SPECS` 增一条（pattern + warning 成对、本地可验证后才登记）。
- **完整接入**：仅当同时满足——数字保真严格更优、可纯 CLI 无副作用使用、覆盖现有三类样本——才考虑作为库引入；MCP 仍单独审批。

## 待办（执行清单）

- [ ] 锁定 release，校验并记录 SHA-256。
- [ ] /tmp 隔离环境 + 独立 venv 准备。
- [ ] 备齐 3 类样本副本（巴菲特 PDF / 巨潮 PDF / 早期 HTML）。
- [ ] 跑 kreuzberg vs 基线，逐字段比对，填真值表。
- [ ] 按判定标准下结论，写退役记录或借鉴登记。
- [ ] 清理隔离环境，确认配置哈希不变。
