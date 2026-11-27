# clawhunt-2329-clip-snap

ClawHunt #2329（S5-IP-021）最小可验证样品：会员空间平台 · 切片起止吸附
句子边界与时长合规校验。

对模型返回的切片做校验与修正：起止吸附到句子边界（句末标点或停顿
>= 0.5 秒处，优先使用逐字时间戳），时长合规 30–60 秒，敏感段丢弃，
重叠 > 50% 只保留排名靠前的一条，字幕行重分配时间码，通过的写入
`ip_output_versions`（`output_type=clip_script`）。核心逻辑是纯函数。

## 一键复跑

```bash
bash setup.sh
```

自测内容：pytest 22 项、变异自证、演示、MANIFEST 核验；任何一步失败
即退出非零。实测结果（Python 3.12.3，pytest 9.2.0，纯标准库 + pytest）：

```text
22 passed
MUTATION CHECK: PASS（A 相全过；B1/B2 变异后对应测试变红；C 相全过，源码未变）
WRITE: ip_output_versions id=1 output_type=clip_script
SELFTEST: PASS
```

## 结构

```text
src/clip_check/core.py        校验与吸附纯函数（吸附、时长、敏感、重叠、字幕）
src/clip_check/store.py       写库函数（sqlite 实现，output_type=clip_script）
src/clip_check/__init__.py    公开接口
tests/test_ac1_cases.py       AC1：14 组构造用例（过短、过长、句中切断、重叠、含敏感段）
tests/test_ac2_property.py    AC2：属性测试 100 例（保留 31 例，时长全在 30–60 秒内）
tests/test_ac3_subtitles.py   AC3：字幕行单调递增且在切片范围内（构造 + 100 例复核 34 例）
tests/test_store.py           写库函数：只写 kept，output_type=clip_script
scripts/demo.py               演示：句中切断切片校验 + 写库
scripts/mutation_check.py     变异自证：阈值变异后对应测试须变红
docs/clip-rules.md            规则手册（吸附、时长、敏感、重叠、字幕、写库、生产接线）
ACCEPTANCE-EVIDENCE.md        逐条验收证据（原始输出逐字摘录）
evidence/                     实测原始日志（每次自测会重写，不进 MANIFEST）
```

## 规则（口径见 docs/clip-rules.md）

- 吸附：起点取不大于 raw 起点的最大句子边界，止点取不小于 raw 止点
  的最小句子边界；有逐字时间戳时句末取末词 `end_ms`；停顿指相邻
  词间隔 >= 500 毫秒。
- 时长：小于 30 秒向后扩展止点，大于 60 秒向前收缩止点，调不进
  30–60 秒丢弃（`discard_reason=duration`）。
- 敏感：与 `pending` / `remove` / `need_license` 段有交集丢弃
  （`discard_reason=sensitive`）；`approved` 不视为敏感。
- 重叠：重叠率 = 重叠毫秒 / 较短一条时长，> 0.5 只保留排名靠前
  的一条（`discard_reason=overlap`，rank 数字越小越靠前）。
- 字幕：钳制到切片范围内、丢弃范围外与空行、强制单调递增。
- 写库：只写 `status == "kept"`，未通过的写入报 `ValueError`。

## 生产接线

- 输入是普通 dict（文稿、切片、敏感段），生产侧按同一字段名拼装后
  传入 `validate_clip` 即可，不用改核心逻辑。
- 写库把 `SqliteClipStore` 换成 PostgreSQL 实现（同一
  `insert(result) -> version_id` / `get(version_id)` 签名），表名与
  字段名不变。
- 不在本样品范围：真实 ASR 逐字时间戳来源、真实 PostgreSQL 连接、
  模型返回切片的拉取方式。

## 数据说明

全部测试数据均为虚构（通用中文例句与随机生成的毫秒时间戳），不含
真实个人信息与企业信息，不出现客户名称。

## MANIFEST

`MANIFEST` 是全部交付文件的 SHA256 清单（`sha256sum -c MANIFEST`
核验）。清单不含 `MANIFEST` 自身与每次自测都会重写的
`evidence/*.log`（两类文件仍在仓内，见上）。
