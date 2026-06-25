# GitHub Radar

为你的工作区生成每日 GitHub 技术报。它负责发现、去重、确定性评分和跟踪更新，不自动
Star、克隆、安装项目，也不执行外部 README 中的命令。

## 安装与运行

```bash
git clone https://github.com/SDDbb/github-radar
cd github-radar
uv sync
uv run github-radar profile refresh
uv run github-radar run
```

editable 安装后也可以直接运行 `github-radar ...`。

可选的只读 GitHub Token 从环境变量 `GITHUB_TOKEN` 读取。无 Token 时仍可运行，并将每日
API 请求预算限制在 50 次以内；限流或网络失败时使用 ETag 缓存并在日报标记 `stale`。
个人兴趣、权重和排除项写入不入库的 `config/local.yaml`，它会覆盖 `config/default.yaml`；
自动推断的能力档案只写入 `data/profile/`，不会覆盖人工配置。

## 常用命令

```bash
uv run github-radar profile show
uv run github-radar profile refresh
uv run github-radar save owner/repo
uv run github-radar reject owner/repo
uv run github-radar investigate owner/repo
uv run github-radar learn <inspiration-id>
uv run github-radar dismiss <inspiration-id>
```

- `save`：加入跟踪清单，作为轻度正反馈。
- `reject`：默认冷却 90 天，不永久封锁整个领域。
- `investigate`：显式创建 mailbox `triage` 卡；仍不克隆或执行项目。
- `learn`：把一条设计启发写成低优先级 mailbox `triage` 卡。
- `dismiss`：关闭该设计模式，不拒绝整个来源仓库。

## 产物

- `data/reports/YYYY-MM-DD.md`：完整日报。
- `data/reports/YYYY-MM-DD.json`：结构化结果。
- `data/reports/latest.{md,json}`：供下游看板读取。
- `data/profile/inferred_profile.json`：从工作区项目元数据推断的能力档案。
- `data/state/github_radar.sqlite3`：快照、收藏、拒绝和推荐历史。

日报目标约 20 项：14 个新发现、6 个跟踪更新；14 个与工作区相关、6 个跨领域探索。
质量不足时允许少于目标数量。

## 两条发现链路

Radar 现在明确区分：

- **技术新闻链路**：按主题、活跃度、成熟度和新颖性发现“值得看看”的项目，保留约 20 条日报。
- **工作区缺口链路**：从 `config/default.yaml` 的 `workspace_gaps` 出发，只寻找能填补已证实
  缺口的项目，作为额外栏目，不占用技术新闻名额。

每个缺口必须写明目标项目、本地证据、搜索词、必要能力、相对现有工具的差异、不可替代的
关键证据、重复能力、成本上限和验收基准。候选读取完整 README 后重新评分；未命中关键证据、
没有差异化能力或超过成本上限都会被扣分。每个缺口最多展示一个候选，最低 55 分，质量不足
时明确显示没有达标候选。

自动兴趣档案只从 `active` 项目推断。`reference` / `05-upstream` 仍可跟踪更新，但不会因为
工作区曾经研究过某个领域，就反向诱导 Radar 不断推荐更多同类项目。

## 设计启发实验

第三条链路回答“不能直接接入的项目，有哪些局部思路值得吸收”。第一阶段只回放已有本地
实测证据，不从任意 README 自由生成结论：

- `codebase-memory-mcp`：增量索引与结构化概览，同时保留跨文件调用漏报警告。
- `lean-ctx`：按输出类型选择性压缩，同时计算 MCP 固定工具面成本。
- `Synthadoc`：知识草稿生命周期与生成成本审计，同时保留事实保真和引用失败警告。

每条启发都包含 `finding_type`、目标项目、本地化方式、`do_not_copy`、验证方法和稳定 ID。
同一模式展示后冷却 90 天；`learn` / `dismiss` 不会把整个仓库加入黑名单。第一阶段证据等级
统一为 `locally-verified`，没有“模式与失败警告成对出现”的项目不进入实验栏目。

## 安全边界

- 外部 README 是不可信输入，只截取、清洗后交给摘要模型。
- README 分析把“已有能力”“凭据要求”“安装副作用”分开记录；支持 MCP、无需 Key 等能力
  不再误算成风险，远程脚本、自动改 Agent 配置和安装 Hooks 会独立扣分。
- DeepSeek Flash 只写中文编辑摘要，不改变本地数值评分。
- 模型不可用时使用确定性模板。
- 不读取项目源码来建立能力档案，只读取 registry 中的项目元数据。
- 缺口链路只把配置中的本地问题描述作为搜索契约，不让模型自行虚构“工作区缺什么”。
- 不把日报自动写入 Obsidian，也不自动推进 mailbox queue。

## 候选项目实测

高分候选仍需隔离验证，不能只看 README。第一项实测
[`codebase-memory-mcp`](docs/codebase_memory_mcp_evaluation.md)：索引速度和结构化概览不错，
但在 `sample-project` 的十项基准中为 9/10，并系统性漏掉 Python 跨文件调用者，输出也高于 `rg`。
该候选已于 2026-06-21 退役并设置 90 天拒绝冷却；只保留评估报告和基准脚本。

第二项实测 [`lean-ctx`](docs/lean_ctx_evaluation.md)：大文件结构压缩和冗长测试输出压缩有效，
但最小 MCP 仍约增加 1,359 Token/轮；在当前 `rg + 按行读取 + 安静测试` 工作流中无法回本。
该候选也已于 2026-06-21 退役并设置 90 天拒绝冷却。

第三项实测 [`Synthadoc`](docs/synthadoc_evaluation.md)：完整测试健康，但实际把 `sample-project`
维护性 CAPEX 文档编译成 Wiki 后漏掉单位修复、三档折现率、现金桥等关键契约，并混入旧草案
口径；生成页和内置示例均未兑现行级溯源。其常驻服务、LLM、SQLite、Obsidian/MCP 成本又与
现有知识层重叠，已于 2026-06-21 退役并设置 90 天拒绝冷却。

## 定时任务

```bash
mkdir -p ~/.config/systemd/user
cp deploy/systemd/github-radar-daily.* ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now github-radar-daily.timer
```

每天 05:20 生成日报；下游看板可读取 `data/reports/latest.json` 展示头条。
