# tilt.py — 99-85: 넘어짐 자의 구멍 훑기 — 몸이 옆 · 앞뒤로 60° 넘게 기운 채 1초 넘게 있었던 판을 자취에서 찾아 rig 판정과 견줌 (읽기만 · 표준 라이브러리만)
#   쓰는 법:  python tilt.py 발자취폴더 runs.tsv            (꼬리표가 99… · 26h · 26g · 26r · 79f 인 가 · 나 자취 모두 · 창으로 본 gui99… 는 뺌)
#   셈 (README 99-85 · 셈하기 전에 정함):
#     기욺   = 몸통 자세 (자취의 bq0~bq3 · w x y z) 에서 roll · pitch (도) · 10줄마다 하나 (0.05초 남짓)
#     누움   = |roll| > 60° 또는 |pitch| > 60° 가 1.0초 넘게 이어짐 (계단 위 앞 들림 · 숙임은 많아야 40° 안팎)
#     구멍   = 누움이 있는데 rig 판정 (runs.tsv verdict) 에 "넘어짐" 이 없는 판
import csv
import math
import os
import re
import sys
from collections import defaultdict

csv.field_size_limit(10 ** 8)
PAT = re.compile(r"^(.+?)(up|down)_(.+)_(s\d+|at[\d.]+)\.csv$")
KEEP = re.compile(r"^(99[A-Za-z0-9]+|26h|26g|26r|79f)$")


def tilt(path, step=10):
    best = (0.0, 0.0)          # 가장 큰 |roll| · |pitch|
    run, t0, longest, at = False, None, 0.0, None
    with open(path, encoding="utf-8", errors="replace") as f:
        for k, line in enumerate(f):
            if k < 2 or (k - 2) % step:
                continue
            p = line.split(",", 8)
            if len(p) < 8:
                continue
            try:
                t, w, x, y, z = float(p[0]), float(p[4]), float(p[5]), float(p[6]), float(p[7])
            except ValueError:
                continue
            roll = math.degrees(math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)))
            pitch = math.degrees(math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x)))))
            best = (max(best[0], abs(roll)), max(best[1], abs(pitch)))
            if abs(roll) > 60 or abs(pitch) > 60:
                if not run:
                    run, t0 = True, t
                if t - t0 > longest:
                    longest, at = t - t0, t0
            else:
                run = False
    return best, longest, at


def main():
    feet, tsv = sys.argv[1], sys.argv[2]
    rows = list(csv.DictReader(open(tsv, encoding="utf-8-sig"), delimiter="\t"))
    idx = {}
    for r in rows:
        ev = r.get("sb_events") or ""
        m = re.match(r"s(\d+) ", ev)
        try:
            at = f"{float(r.get('at') or 'nan'):g}"
        except ValueError:
            at = ""
        if m:
            idx[(r["tag"], r["mode"], "s" + m.group(1))] = r
        if at and at != "nan":
            idx[(r["tag"], r["mode"], "at" + at)] = r
    groups = defaultdict(lambda: [0, 0, 0])
    found = []
    names = sorted(os.listdir(feet))
    for n in names:
        m = PAT.match(n)
        if not m or n.startswith("gui"):
            continue
        tag, d, nm0, key = m.groups()
        if not KEEP.match(tag):
            continue
        if key.startswith("at"):
            key = "at" + f"{float(key[2:]):g}"
        r = idx.get((tag, "sb-" + d, key))
        (mr, mp), longest, at = tilt(os.path.join(feet, n))
        g = groups[tag]
        g[0] += 1
        if longest > 1.0:
            g[1] += 1
            v = (r.get("verdict") or "") if r else "(runs.tsv 줄 없음)"
            hole = "넘어짐" not in v
            g[2] += hole
            found.append((tag, n, at, longest, mr, mp, v, hole))
    print("   꼬리표 · 자취 수 · 누운 판 (60° 넘게 1초 넘게) · 그 가운데 rig 가 넘어짐으로 안 센 판 (구멍)")
    for tag in sorted(groups):
        a, b, c = groups[tag]
        print(f"   {tag:8s} {a:3d} · {b:2d} · {c:2d}{'  ◀ 구멍' if c else ''}")
    print(f"   모두 {sum(g[0] for g in groups.values())} 자취 · 누운 판 {len(found)} · 구멍 {sum(1 for f in found if f[7])}")
    print("   누운 판 (꼬리표 · 파일 · 누운 때 · 이어진 초 · 가장 큰 |roll| · |pitch| · rig 판정)")
    for tag, n, at, longest, mr, mp, v, hole in found:
        print(f"     {'★' if hole else ' '} {n} · {at:.1f}초부터 {longest:.1f}초 · roll {mr:.0f}° · pitch {mp:.0f}° · {v[:40]}")


if __name__ == "__main__":
    main()
