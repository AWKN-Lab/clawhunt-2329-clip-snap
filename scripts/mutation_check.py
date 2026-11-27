"""变异自证：证明测试对核心阈值敏感，不是空转。

三相（与 #2936 同一做法，变异只发生在临时副本里，原文件不动）：
  A 相：原地跑 pytest，须全过。
  B 相：把 src/ 与 tests/ 拷到临时副本，逐一改一个阈值，跑对应测试，
        须变红——
        B1：OVERLAP_RATIO_THRESHOLD 0.5 -> 1.0，
            test_case_12（完全重叠只保留一条）须失败——两条完全重叠的
            重叠率为 1.0，阈值 1.0 时严格大于不成立，不再去重；
        B2：MIN_DURATION_MS 30000 -> 5000，
            test_case_02（20 秒短切片须丢弃）须失败。
  C 相：核对原 src/ 文件 SHA256 与 A 相前一致，原地再跑 pytest 全过。

用法：python3 scripts/mutation_check.py [--python PY]
任何一步与预期不符即退出非零并打印 MUTATION CHECK: FAIL。
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = ROOT / ".tmp-mutation"


def sha_tree(directory: Path) -> dict[str, str]:
    out = {}
    for path in sorted(directory.rglob("*.py")):
        out[str(path.relative_to(directory))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=600)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", default=sys.executable)
    args = ap.parse_args()
    # 解释器须转成绝对路径：B 相在临时副本目录里跑，相对路径找不到。
    # 注意不用 resolve()：.venv/bin/python 是指回系统 Python 的符号链接，
    # resolve 后会丢掉 venv 里的 pytest，改用 absolute() 只补目录不解链接。
    py = str(Path(args.python).absolute())

    before = sha_tree(ROOT / "src")
    print("A: pytest in place ...")
    a = run([py, "-m", "pytest", "-q", "tests"], ROOT)
    print(a.stdout.strip().splitlines()[-1] if a.stdout.strip() else a.stderr.strip()[-500:])
    if a.returncode != 0:
        print("MUTATION CHECK: FAIL (A 相未全过)")
        return 1

    if TMP.exists():
        shutil.rmtree(TMP)
    shutil.copytree(ROOT / "src", TMP / "src")
    shutil.copytree(ROOT / "tests", TMP / "tests")

    mutations = [
        ("OVERLAP_RATIO_THRESHOLD = 0.5", "OVERLAP_RATIO_THRESHOLD = 1.0",
         "tests/test_ac1_cases.py::test_case_12_overlap_over_half_keeps_higher_rank", "B1"),
        ("MIN_DURATION_MS = 30_000", "MIN_DURATION_MS = 5_000",
         "tests/test_ac1_cases.py::test_case_02_short_still_too_short_discarded", "B2"),
    ]
    for old, new, target, label in mutations:
        core = TMP / "src" / "clip_check" / "core.py"
        text = core.read_text(encoding="utf-8")
        assert old in text, "%s: 找不到待变异行 %r" % (label, old)
        core.write_text(text.replace(old, new), encoding="utf-8")
        print("%s: mutated %r -> %r; running %s ..." % (label, old, new, target))
        b = run([py, "-m", "pytest", "-q", target], TMP)
        tail = (b.stdout.strip().splitlines() or [""]) [-1]
        print("   %s" % tail)
        if b.returncode == 0:
            print("MUTATION CHECK: FAIL (%s 相变异后测试仍全过，测试不敏感)" % label)
            return 1
        # 还原该变异，再做下一项
        core.write_text(text, encoding="utf-8")

    after = sha_tree(ROOT / "src")
    if before != after:
        print("MUTATION CHECK: FAIL (C 相原 src/ 已被改动)")
        return 1
    print("C: src/ SHA256 与 A 相前一致；pytest in place ...")
    c = run([py, "-m", "pytest", "-q", "tests"], ROOT)
    print(c.stdout.strip().splitlines()[-1] if c.stdout.strip() else c.stderr.strip()[-500:])
    if c.returncode != 0:
        print("MUTATION CHECK: FAIL (C 相未全过)")
        return 1
    shutil.rmtree(TMP, ignore_errors=True)
    print("MUTATION CHECK: PASS（A 相全过；B1/B2 变异后对应测试变红；C 相全过，源码未变）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
