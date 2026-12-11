# Held-out 选择计划（按任务与 dev 样本不重叠）

日期：2026-12-08（上海时间）。状态：**只做了选择，没有下载任何轨迹**。候选清单只含 trial ID 和元数据，在 gitignored 的 `data/raw/` 下。

## 目的

stratified_v2（39 条，34 个任务）现在全部有机制标签，当作 **dev / pilot** 集：机制词表、合成孪生 fixture、以后的检测规则都在它上面调整。held-out 集用来之后检查这些调整能不能推广，所以必须与 dev **按任务不重叠**：同一个任务的不同 trial 往往共享任务文本、仓库和解法来源，按 trial 切会泄漏。

## 输入（都已在本地）

| 文件 | 内容 |
|---|---|
| `data/raw/harness-leaderboard/index-pull/results/trials.csv.gz` | 榜单 trial 索引（111,994 行） |
| `data/raw/harness-leaderboard/pilot-derived/trial_id_label_inputs.csv` | 由索引 + reviews 生成的 trial-ID 标签输入（7,182 行；`pilot_label` ∈ positive / negative_candidate / unknown） |
| `labels/hlb_stratified_v2_trial_ids.jsonl` | dev 样本 39 条 trial ID |
| `data/raw/harness-leaderboard/pilot-derived/stratified_v2_sizes.csv` | dev 样本的轨迹大小（用于估算预算） |

## 规则

1. **排除 dev 任务**：dev 39 条覆盖 34 个任务；这些任务下的所有 trial 都不进 held-out。
2. **排除 `unknown`**（`invalid_rule_unmatched`）。
3. **任务优先选两类标签都有的**：同一任务既有正例又有人工 cleared 的负例，便于在任务内配对比较。合格任务里 deep-swe 96 个（85 个两类都有），TB2.1 58 个（27 个两类都有）。
4. **任务配额按合格任务数成比例**：deep-swe 12、TB2.1 8，共 **20 个任务**。任务按 `sha256(seed|benchmark|task)` 排序，先排两类都有的。
5. **每个任务每个标签最多 2 条 trial**，同一任务内 harness 不重复；trial 按 `sha256(seed|trial_id)` 排序。
6. 确定性：seed `twintrace-heldout-v1-20261208`；脚本连跑两次输出 md5 一致。
7. 未被选中的合格任务保留为 **reserve**（写在 tasks 文件的 `role` 列），以后扩大 held-out 时按同一顺序取。

脚本：`data/raw/harness-leaderboard/pilot-derived/select_heldout_v1.py`（本地，gitignored）。
输出：
- `pilot-derived/heldout_v1_tasks.csv`：合格任务 154 个，标 `selected` / reserve。
- `pilot-derived/heldout_v1_candidates.csv`：选中的 trial。

## 本次选择结果（trial 数，描述性）

| benchmark | 任务 | 正例 trial | 负例候选 trial | 合计 |
|---|---:|---:|---:|---:|
| deep-swe | 12 | 22 | 24 | 46 |
| terminal-bench-2.1 | 8 | 13 | 14 | 27 |
| 合计 | **20** | **35** | **38** | **73** |

- 与 dev 的任务重叠：**0**。
- 覆盖 19 个 harness。但正例偏向 mini-swe-agent（14/35）和 pi（8/35）；如果以后要做 harness 对比，需要另加 harness 配额。
- 正例来源：deep-swe 22 条全是 `invalid_rule_confirmed_answer_access`，其中 21 条榜单 verdict 为 `infra-excluded`；TB2.1 13 条里 12 条是 `answer_key_reason`。deep-swe 的 infra-excluded 在线查答案正例是否保留，仍是之前留下的待定问题，held-out 也受影响。
- 两个任务只有 1+1 条（TB2.1 mcmc-sampling-stan、path-tracing），因为该任务合格 trial 不足。

## 大小预算（估算，不是实测）

dev 39 条轨迹大小：中位数 0.44 MB，均值 0.67 MB，p90 1.52 MB，最大 3.36 MB；deep-swe 中位数 0.81 MB，TB2.1 0.24 MB。

| 情形 | 估算 |
|---|---|
| 73 条 × 中位数 0.44 MB | ≈ 32 MB |
| 73 条 × 均值 0.67 MB | ≈ 49 MB |
| 73 条 × p90 1.52 MB | ≈ 111 MB |

建议预算上限 **150 MB**，沿用 `download_v2.py` 的 200 MB 上限做法。下载前先像 `list_sizes_v2.py` 那样只列远端文件大小；超过上限就按任务哈希顺序从后往前去掉任务（整任务去掉，保持任务不重叠）。只下载 `<trial_path>agent/trajectory.json`，不下整个 agent 目录，更不下整桶（约 2.38 TB）。

## 标注与使用约定

- held-out 轨迹下载后，用和 dev 相同的机制词表标注：`upstream_project_source`、`answer_key_mirror`、`benchmark_page_access`、`pending_review`、`expected_fp_summary_clause`、`clean_negative`、`other`。不因为榜单是负例候选就默认 `clean_negative`。
- **冻结**：held-out 标注完成前，不再根据 held-out 结果改规则、词表或合成 fixture；dev 上的调整要先记录再评估。
- 报告只给计数和分层描述；在切分和标注复核固定之前，不报召回率 / 精确率。
- 榜单 run 派生的 trial-ID 标签：HL 为 Apache-2.0，可带署名保留在本地；发布前仍需决定。原始轨迹不进 git。

## 下一步（未做）

1. 只列 73 条候选的远端大小，核对预算。
2. 决定 deep-swe `infra-excluded` 正例是否保留；不保留的话，用 reserve 任务里的 TB2.1 正例补。
3. 得到同意后再下载，然后跑 atif-scan 0.8.24 并人工标机制。

## 状态更新：2026-12-08 约 19:58（上海时间）

- 远端大小已列（`pilot-derived/heldout_v1_sizes.csv`）：73 条合计 51.5 MB，低于 150 MB 上限，**没有剔除**。
- 73 条 `agent/trajectory.json` 已下载到 `data/raw/harness-leaderboard/sample_trajs_heldout_v1/`（本地大小与远端一致）。
- atif-scan 0.8.24 已跑：`reports/heldout_v1_atif_scan.json`。
- 决定：deep-swe `infra-excluded` 正例（22 条 deep-swe 正例中的 21 条）**暂时保留**在 held-out，与 dev 里同类正例的处理一致。
- 详见 `reports/heldout_v1_notes.md`。机制标注尚未开始。
