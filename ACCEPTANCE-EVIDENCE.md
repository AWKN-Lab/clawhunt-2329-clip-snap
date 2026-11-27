# 验收证据（S5-IP-021，#2329）

实测环境：Python 3.12.3，pytest 9.2.0，纯标准库 + pytest，无数据库、
无真实接口。原始日志在 `evidence/`。

## AC1：12 组构造用例（过短、过长、句中切断、重叠、含敏感段）结果与期望一致（pytest）

实际 14 组（`tests/test_ac1_cases.py`），全部通过：

```text
tests/test_ac1_cases.py ..............  [ 63%]
```

- 过短 2 组：20 秒切片吸附后 32 秒保留；整篇只有 20 秒、扩无可扩，
  丢弃 `duration`。
- 过长 2 组：65 秒吸附后 70 秒、止点向前收缩两步到 52 秒保留；
  单句 70 秒无边界可缩，丢弃 `duration`。
- 句中切断 1 组：起止都在句中，吸附到相邻句末（8000 / 40000）保留。
- 停顿吸附 1 组：起点落在 800 毫秒停顿里，吸附到停顿前词尾 1500。
- 逐字时间戳优先 1 组：句末标 10000、末词止于 9200，吸附用 9200。
- 敏感 3 组 + 对照 1 组：`pending` / `remove` / `need_license` 重叠
  均丢弃 `sensitive`；`approved` 保留。
- 重叠 2 组：完全重叠只保留排名靠前的一条（`overlap`）；重叠率
  30% <= 50% 时两条都保留。
- 字幕 1 组：越界行钳制、坏行与范围外行丢弃，余下 3 行
  (8000, 12000) / (30000, 35000) / (45000, 52000)。

## AC2：保留下来的切片时长都在 30–60 秒内（属性测试 100 例）

`tests/test_ac2_property.py`，固定种子 20261127：

```text
AC2 property: kept=31 discarded={'duration': 33, 'sensitive': 36}
```

100 例中保留 31 例，保留的时长全部断言在 30–60 秒内；丢弃的 69 例
原因只在 `duration` / `sensitive` 两者之中。另有去重属性复核 100 组，
去重后任意两条保留切片的重叠率均 <= 0.5（100 组共保留 93 条）。

## AC3：字幕行时间码单调递增且落在切片起止范围内（断言）

`tests/test_ac3_subtitles.py`：构造 2 项（乱序越界行重分配后单调且在
范围内；无字幕行照常保留）+ 100 例随机复核：

```text
AC3 property: checked kept=34
```

100 例中保留 34 例，逐例断言每行 `start_ms >= 切片起点`、
`end_ms <= 切片止点`、每行 `end_ms > start_ms`、后行起点不早于前行终点。

## 写库函数（交付物一部分）

`tests/test_store.py` 3 项通过：通过的切片写入后读回
`output_type=clip_script`，`clip_id` / 起止 / 时长与校验结果一致；
未通过的写入报 `ValueError` 不落库；查不到的版本号返回 None。
演示输出原文：

```text
WRITE: ip_output_versions id=1 output_type=clip_script
```

## 变异自证（测试不是空转）

`scripts/mutation_check.py` 输出原文：

```text
A: pytest in place ...
22 passed in 0.15s
B1: mutated 'OVERLAP_RATIO_THRESHOLD = 0.5' -> 'OVERLAP_RATIO_THRESHOLD = 1.0'; running tests/test_ac1_cases.py::test_case_12_overlap_over_half_keeps_higher_rank ...
   1 failed in 0.09s
B2: mutated 'MIN_DURATION_MS = 30_000' -> 'MIN_DURATION_MS = 5_000'; running tests/test_ac1_cases.py::test_case_02_short_still_too_short_discarded ...
   1 failed in 0.12s
C: src/ SHA256 与 A 相前一致；pytest in place ...
22 passed in 0.16s
MUTATION CHECK: PASS（A 相全过；B1/B2 变异后对应测试变红；C 相全过，源码未变）
```

变异只发生在临时副本里，原 `src/` 的 SHA256 在 C 相核对与 A 相前一致。

## 全量测试

```text
22 passed in 0.09s
```

14（AC1）+ 2（AC2）+ 3（AC3）+ 3（写库）= 22 项（`evidence/pytest-20261127.log` 原文）。
