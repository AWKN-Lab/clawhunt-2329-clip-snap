# 切片校验规则手册（S5-IP-021）

任务：对模型返回的切片做校验与修正。核心逻辑是纯函数
（`src/clip_check/core.py`），写库函数在 `src/clip_check/store.py`。
时间单位一律毫秒；全部测试数据均为虚构。

## 1. 句子边界

边界 = 文稿起点 + 每句句末 + 停顿处词尾。

- 有逐字时间戳时，句末取最后一词的 `end_ms`，不用句子 `end_ms`
  （优先使用逐字时间戳）。
- 停顿：相邻两词 `下一词 start_ms - 上一词 end_ms >= 500` 毫秒时，
  上一词的 `end_ms` 是一个边界。
- 无词时取句子 `start_ms` / `end_ms`。

## 2. 吸附

- 起点：不大于 raw 起点的最大边界；无则取文稿起点。
- 止点：不小于 raw 止点的最小边界；无则取文稿终点。
- 吸附只会把起点往前移、止点往后移，不会把句子从中间切断。

## 3. 时长合规（30–60 秒）

吸附后按 `start_ms / end_ms` 算时长：

- 小于 30 秒：止点向后扩展到下一个句子边界，逐个边界扩，直到进入
  30–60 秒；无边界可扩时丢弃，`discard_reason=duration`。
- 大于 60 秒：止点向前收缩到上一个句子边界，逐个边界缩，直到进入
  30–60 秒；收缩一步会跌破 30 秒、或无边界可缩时丢弃，
  `discard_reason=duration`。
- 调整后仍不在 30–60 秒内则丢弃，`discard_reason=duration`。

## 4. 敏感段

调整后的切片与 `disposition` 为 `pending` / `remove` /
`need_license` 的敏感段有交集（> 0 毫秒）时丢弃，
`discard_reason=sensitive`。`approved` 等其他处置不视为敏感。
校验顺序：吸附 → 时长调整 → 敏感检查 → 重叠去重。

## 5. 重叠去重

重叠率 = 重叠毫秒 / 两条中较短一条的时长；> 0.5 判定为重叠。
多条切片按 `rank` 升序（数字越小排名越靠前）贪心保留，后者丢弃，
`discard_reason=overlap`。

## 6. 字幕行时间码

- 每行钳制到切片起止范围内；完全落在范围外的行丢弃；
  钳制后 `end_ms <= start_ms` 的行丢弃。
- 按 `(start_ms, end_ms)` 排序；后行起点不早于前行终点，
  被挤压到空的行丢弃。
- 保证：每行在切片起止范围内、单调递增（见 AC3 测试）。

## 7. 写库

通过的切片（`status == "kept"`）由 `write_clip_script` 写入
`ip_output_versions`，`output_type=clip_script`。未通过的写入会报
`ValueError`，不落库。`store.py` 是 sqlite 实现（测试与演示用）。

## 8. 生产接线（未在本样品内直连真实服务）

- 文稿（含逐字时间戳）与敏感段来自上游接口：本样品的输入是普通
  dict，生产侧按同一字段名拼装后传入 `validate_clip` 即可，
  不用改核心逻辑。
- 写库：把 `SqliteClipStore` 换成 PostgreSQL 实现（同一
  `insert(result) -> version_id` / `get(version_id)` 签名），表名与
  字段名不变；`output_type` 恒为 `clip_script`。
- 不在本样品范围：真实 ASR 逐字时间戳来源、真实 PostgreSQL 连接、
  模型返回切片的拉取方式。
