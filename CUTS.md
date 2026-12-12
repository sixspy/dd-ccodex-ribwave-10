# 江岸发射台切口

切口正文在 `backend/ribwave/rds/cuts/`。`backend/ribwave/cuts/` 里的同名文件只转给目录扫描，方便 `catalog.py` 按文件名发现，不另写一份写死的清单。

这些模块没有接进推进。分组预览现在会拦住校验失败、组型偏移错位、未进目录的节目识别、越界交替频率，以及高过执照的功率针。下面写的是还没打开的潜伏故障。

| # | 切口 | 模块 | 现状 |
| --- | --- | --- | --- |
| 1 | 块CRC失败仍入轨 | `rds/cuts/cut_01_block_crc.py` | 未接线 |
| 2 | 组型A/B错配 | `rds/cuts/cut_02_group_ab.py` | 未接线 |
| 3 | PI未登记升播 | `rds/cuts/cut_03_pi_catalog.py` | 未接线 |
| 4 | AF列表截断 | `rds/cuts/cut_04_af_trunc.py` | 未接线 |
| 5 | CT时钟组回绕 | `rds/cuts/cut_05_ct_wrap.py` | 未接线 |
| 6 | TMC事件体畸形 | `rds/cuts/cut_06_tmc_body.py` | 未接线 |
| 7 | 双编码器争用 | `rds/cuts/cut_07_encoder_lane.py` | 未接线 |
| 8 | 节目名半截 | `rds/cuts/cut_08_ps_half.py` | 未接线 |
| 9 | 交替频率越界 | `rds/cuts/cut_09_af_range.py` | 未接线 |
| 10 | 版本戳未登记 | `rds/cuts/cut_10_version_stamp.py` | 已接线（甲路径） |
| 11 | 组序超窗 | `rds/cuts/cut_11_seq_window.py` | 未接线 |
| 12 | 双通路争用 | `rds/cuts/cut_12_path_contest.py` | 未接线 |
| 13 | 入轨日志半写 | `rds/cuts/cut_13_log_half.py` | 未接线 |
| 14 | 功率板越阈假绿 | `rds/cuts/cut_14_power_mask.py` | 未接线 |
| 15 | 废组匣混读假绿 | `rds/cuts/cut_15_waste_mix.py` | 未接线 |

## 切口 10：版本戳未登记禁升正式播出

选定路径为**甲路径**，与乙路径互斥、不得并用：携带未备案版本戳字节的分组整帧丢弃，
不保留载荷副本；正式播出册零增；只递增未知版本拒收数（`version_rejects`）。
乙路径（入废组匣、派生修订帧、核准映射后重跑）不实施，废组匣不会为未备案版本留下原始字节。

同源判定只在 `rds/cuts/cut_10_version_stamp.evaluate` 一处，三面共用：

- 版本准入面：`usecases/submit_reel.py` 认 `version_state`，未登记即拒收计数。
- 正式播出册：`on_air_slots` 另有 `trg_on_air_version_registered` 触发器兜底，绕过用例也写不进去。
- 交割预览栏：`usecases/preview_group.py` 的 `deliverable` / `version_state` 与上面同算。

台站协议表 `version_registry` 由 `BootDesk` 冷启动登记；当前只登记标准 `01`。
