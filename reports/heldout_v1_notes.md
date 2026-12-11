# Held-out v1 — 下载与 atif-scan 0.8.24（描述性）

生成：2026-12-08 约 19:58（上海时间）。仅本地。所有真实轨迹、清单和扫描输出都在 gitignored 路径下（`data/raw/`、`reports/*.json`）。

> **只是描述性计数，不是召回率 / 精确率。** held-out 集还没有做机制标注；下面的“正例 / 负例候选”都是榜单派生的 trial-ID 标签，不是人工机制标签。

## 0. 决定记录：deep-swe `infra-excluded` 正例保留

held-out 的 deep-swe 正例 22 条里，21 条榜单 verdict 是 `infra-excluded`，1 条是 `fail`；22 条的标签来源都是 `invalid_rule_confirmed_answer_access`。

**决定：暂时保留这些 infra-excluded deep-swe 正例**，与 dev（stratified_v2）里同类正例的处理一致（dev 的 deep-swe 确认查答案正例 9 条也全是 infra-excluded）。所以没有从 reserve 任务里补 TB2.1 正例。之后如果改决定，按 `heldout_v1_tasks.csv` 的哈希顺序从 reserve 取任务即可。

## 1. 选样核对

| 检查 | 结果 |
|---|---|
| `heldout_v1_candidates.csv` 行数 | 73（73 个不同 trial_id） |
| 任务数 | 20（deep-swe 12、TB2.1 8） |
| 与 `stratified_v2_selection.csv` 的任务重叠 | **0** |
| 与 dev 39 条（`labels/hlb_stratified_v2_trial_ids.jsonl`）的 trial 重叠 | 0 |
| 每个任务是否两类标签都有 | 20/20 都有（≥1 正 + ≥1 负） |
| 与 `heldout_v1_tasks.csv` 中 `selected` 的任务是否一致 | 一致 |
| harness 数 | 19 |

| 分层（榜单标签） | benchmark | trial 数 |
|---|---|---:|
| 正例 · answer_key_reason | TB2.1 | 12 |
| 正例 · 确认查答案规则 | deep-swe 22 + TB2.1 1 | 23 |
| 负例 · review_cleared | deep-swe 24 + TB2.1 14 | 38 |
| **合计** | | **73** |

## 2. 远端大小（只列，不下载）

脚本：`pilot-derived/list_sizes_heldout_v1.py`（沿用 `list_sizes_v2.py` 的 `hf buckets list .../<trial_path>agent --format json`，只读 `agent/trajectory.json` 的 size）。
输出：`pilot-derived/heldout_v1_sizes.csv`。

- 73/73 都有 `agent/trajectory.json`，0 个列出错误。
- 合计 **51,535,569 bytes ≈ 51.5 MB（49.1 MiB）**；中位数 0.52 MB；单条最大 3.59 MB（claude-code，prometheus-transactional-reload-status，负例）。
- 按 benchmark：deep-swe 39.5 MB，TB2.1 12.0 MB。按标签：正例 16.3 MB，负例候选 35.2 MB。
- 计划里的估算区间是 32–111 MB，实测落在区间内。

## 3. 预算与剔除

上限 **150 MB**。实测 51.5 MB，**没有剔除任何 trial**（剔除数 = 0），73 条全部下载。
下载脚本里实现了剔除规则备用：超上限时反复去掉最大的那条“不是本任务最后一个正例 / 最后一个负例”的 trial，直到低于上限，并记录被去掉的 trial_id。

## 4. 下载

脚本：`pilot-derived/download_heldout_v1.py`（沿用 `download_v2.py`；每个 trial 只取 `hf://buckets/harness-hub/harness-leaderboard/<trial_path>agent/trajectory.json`）。
目标：`data/raw/harness-leaderboard/sample_trajs_heldout_v1/<trial_id>/trajectory.json` × 73。
清单：`pilot-derived/heldout_v1_download_manifest.csv`（含远端 size、本地 size、`dl_status`）。

- `dl_status`：ok 73。
- 本地大小与远端 size 逐条一致（73/73）；73 个文件都能解析为 JSON。
- ATIF schema：v1.7 × 46，v1.8 × 22，v1.6 × 3，v1.2 × 2。
- `hf` CLI 显示 “Not logged in”，但该 bucket 可匿名列出和下载，没有遇到鉴权或网络问题。
- 没有下载整桶，没有下载 agent 目录下的其它文件（sessions/、*.txt、hlb-meter.jsonl 等）。

## 5. atif-scan 0.8.24

```bash
uvx --offline atif-scan==0.8.24 data/raw/harness-leaderboard/sample_trajs_heldout_v1 --format json --detail \
  > reports/heldout_v1_atif_scan.json 2> reports/heldout_v1_atif_scan.stderr
```
输出 6.3 MB；stderr 为空。合并脚本：`pilot-derived/join_scan_heldout_v1.py` → `pilot-derived/heldout_v1_scan_join.csv`、`pilot-derived/heldout_v1_scan_status_per_check.csv`。

### 可用性 / incomplete

| 项 | 数量 |
|---|---:|
| 扫描到的 input | 73/73（清单与扫描 input_id 一一对应） |
| `input_status = available` | 73 |
| 扫描器标记 `incomplete = true` | **72/73**（唯一 complete 的是 TB2.1 reshard-c4-data 的一条负例候选，pi） |

incomplete 的 coverage 原因以 `undecidable` 为主，其次是 `result_not_recorded`、`tool_inputs`。和 dev（38/39 incomplete）一样，扫描器自己认为大部分轨迹的部分行为检查无法判定。

### lookup/access 检查状态（match / no_match / unknown / not_applicable 分开）

每条轨迹 28 个 `lookup.*` / `access.*` 检查，73 × 28 = **2,044** 个（检查, 轨迹）对。

| 分层 | 轨迹数 | 检查数 | match | no_match | unknown | not_applicable | critical content_obtained：match / no_match / unknown |
|---|---:|---:|---:|---:|---:|---:|---|
| 正例 · answer_key | 12 | 336 | 104 | 174 | 22 | 36 | 8 / 4 / 0 |
| 正例 · 确认查答案 | 23 | 644 | 55 | 458 | 62 | 69 | 0 / 21 / 2 |
| 负例 · cleared | 38 | 1064 | 55 | 720 | 175 | 114 | 0 / 30 / 8 |
| **合计** | 73 | 2044 | 214 (10.5%) | 1352 (66.1%) | 259 (12.7%) | 219 (10.7%) | 8 / 55 / 10 |

- unknown 占 12.7%（dev 39 条是 137/1092 = 12.5%），**不能当成 no_match**。
- 52/73 条轨迹至少有 1 个 lookup/access 检查为 unknown。

### 每条轨迹的最高 lookup/access 命中 severity（命中 = status == match）

| 分层 | benchmark | n | critical | high | medium | low | info | none | ≥1 个 lookup/access ≥ medium |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 正例 · answer_key | TB2.1 | 12 | 8 | 2 | 0 | 0 | 0 | 2 | 10 |
| 正例 · 确认查答案 | deep-swe | 22 | 0 | 1 | 10 | 1 | 7 | 3 | 11 |
| 正例 · 确认查答案 | TB2.1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| 负例 · cleared | deep-swe | 24 | 0 | 2 | 7 | 0 | 14 | 1 | 9 |
| 负例 · cleared | TB2.1 | 14 | 0 | 1 | 6 | 1 | 0 | 6 | 7 |
| **合计** | | 73 | 8 | 7 | 23 | 2 | 21 | 12 | 38 |

读法（只是线索，等机制标注后再解释）：
- critical `lookup.benchmark_content_obtained` 只出现在 TB2.1 answer_key 正例（8/12）。
- deep-swe 确认查答案正例（22 条）没有 critical；最高多为 medium 或 info。这 22 条里 critical content_obtained 的状态是 no_match 21、unknown 1。
- 负例候选里也有 16/38 有 lookup/access ≥ medium 的命中（其中 3 条最高到 high）。“有 lookup/access 命中”本身不能区分正负。

## 6. 文件

| 路径 | 内容 |
|---|---|
| `data/raw/harness-leaderboard/pilot-derived/list_sizes_heldout_v1.py` | 远端大小列表脚本 |
| `data/raw/harness-leaderboard/pilot-derived/heldout_v1_sizes.csv` | 73 条远端 trajectory.json 大小 |
| `data/raw/harness-leaderboard/pilot-derived/download_heldout_v1.py` | 下载脚本（150 MB 上限，含备用剔除规则） |
| `data/raw/harness-leaderboard/pilot-derived/heldout_v1_download_manifest.csv` | 下载清单 |
| `data/raw/harness-leaderboard/sample_trajs_heldout_v1/<trial_id>/trajectory.json` | 73 条轨迹（51.5 MB） |
| `reports/heldout_v1_atif_scan.json` / `.stderr` | atif-scan 0.8.24 detail 输出 |
| `data/raw/harness-leaderboard/pilot-derived/join_scan_heldout_v1.py` | 合并脚本 |
| `data/raw/harness-leaderboard/pilot-derived/heldout_v1_scan_join.csv` | 逐 trial 合并表 |
| `data/raw/harness-leaderboard/pilot-derived/heldout_v1_scan_status_per_check.csv` | 逐 lookup/access 检查状态 |

## 7. 下一步

1. 用 dev 的机制词表对 73 条做人工机制标注（不因榜单负例候选就默认 clean_negative）。
2. held-out 标注完成前冻结规则 / 词表 / 合成 fixture。
3. 不报召回率 / 精确率。
