# perch.py — 99-36: "걸침" 을 셈 — 앞발 짝과 뒷발 짝이 참 · 단에 나뉘어 선 순간 (읽기만 · numpy 만 · scuff.py 의 계단 모양 · 발끝 셈을 그대로 씀).
#   쓰는 법:  python perch.py 발자취폴더 runs.tsv "이름=오르기꼬리표,내려가기꼬리표,파일이름조각" ...   (나 판 · 씨앗 11~20 · creep_split.py 와 같은 묶음)
#             가 판:  "이름=ga:경로\*.csv"   (사람 · 문 · 기다림 없음 · 지키기 줄만 runs.tsv 에서 찾지 않음)
#   걸침 = 앞 두 발이 모두 참 (층 계단참 · 가운데 참 · 들머리 참) 위이고 뒷발 하나라도 단 위 (또는 그 거꾸로) · 그 발과 다른 짝의 디딤면 높이 차 10 cm 넘음.
#     (99-35: 멈춘 두 판은 세 발이 참 · 뒷발 하나만 한 칸 아래 단에 남은 자세)
#     U1 오름 · 단 끝 (앞 참 · 뒤 단 · 앞이 높음)    U0 오름 · 단 들머리 (앞 단 · 뒤 참 · 앞이 높음)
#     D0 내림 · 단 들머리 (앞 단 · 뒤 참 · 앞이 낮음)  D1 내림 · 단 끝 (앞 참 · 뒤 단 · 앞이 낮음)
#   걸침 구간 = 같은 꼴이 이어진 동안 (0.3초 안의 끊김은 이음) · 0.2초 넘는 것만.
#   긴 걸침 = 4초 넘는 구간 → 그동안 runs.tsv 의 기다림 (sb_creep · 0.06초 늦음 · creep_split.py 와 같음) 과 겹치면 "기다림", 아니면 "스스로".
#   지키기 = runs.tsv 의 sb_guard_at (rig 가 "4초 동안 거의 안 움직임" 으로 push-steer 를 넣은 때) — 그때의 자세 꼴을 셈.
#   긴 걸침마다 "풀림" (판 끝 1초 전에 그 자세를 벗어남) · "끝까지" (판이 끝날 때도 그 자세).
#   멈춘 판 = 판정에 "멈춤" · 끝 자세 꼴 · 끝 몸 앞 들림 (° · 코가 들리면 +).
#   자 확인: 디딤면을 못 찾은 발의 몫 (0 안팎이어야 함 · 계단 모양 · 발끝 셈이 맞는지) · 디딤 때 발 높이 가운데 (liftwait.py 와 같은 셈 · 0.2 cm 안팎).
import csv
import glob
import os
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore", category=RuntimeWarning)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scuff import R_FOOT, L_CALF, boxes, quat_rot, load  # noqa: E402
import creep_split as cs  # noqa: E402


def cs_seeds():
    """99-109: 씨앗 범위 — 환경 변수 SIM_SEEDS="21-40" 이 있으면 그것 · 없으면 11~20 (옛 판과 같음)."""
    v = os.environ.get("SIM_SEEDS", "").strip()
    if v:
        a, b = v.split("-")
        return range(int(a), int(b) + 1)
    return range(11, 21)

csv.field_size_limit(10 ** 8)
KINDS = ["U1", "U0", "D0", "D1"]
NAME = {"U1": "오름 · 단 끝 (앞 참 · 뒷발이 단에)", "U0": "오름 · 단 들머리 (앞 단 · 뒤 참)",
        "D0": "내림 · 단 들머리 (앞 단 · 뒤 참)", "D1": "내림 · 단 끝 (앞 참 · 뒤 단)"}
LONG = 4.0


def posture(p):
    at, a = load(p)
    t = a[:, 0]
    S, L = boxes(at)
    allb = np.vstack([S, L])
    isL = np.r_[np.zeros(len(S), bool), np.ones(len(L), bool)]
    top, typ, gap = [], [], []
    for i in range(4):
        c = a[:, 8 + 7 * i: 8 + 7 * i + 3]
        q = a[:, 8 + 7 * i + 3: 8 + 7 * i + 7][:, [3, 0, 1, 2]]
        P = c + quat_rot(q, (0.0, 0.0, -L_CALF))
        inside = (allb[:, 0] <= P[:, 0:1]) & (P[:, 0:1] <= allb[:, 1]) & (allb[:, 2] <= P[:, 1:2]) & (P[:, 1:2] <= allb[:, 3]) & (allb[:, 5] <= P[:, 2:3] + 0.05)
        tops = np.where(inside, allb[:, 5], -9.0)
        k = tops.argmax(1)
        ok = tops.max(1) > -5
        top.append(np.where(ok, allb[k, 5], np.nan))
        typ.append(np.where(ok, np.where(isL[k], 1, 0), -1))           # 1 참 · 0 단 · −1 못 찾음 (바닥 · 판 밖)
        gap.append(P[:, 2] - R_FOOT - np.where(ok, allb[k, 5], 0.0))
    top, typ, gap = np.stack(top, 1), np.stack(typ, 1), np.stack(gap, 1)
    bq = a[:, 4:8]                                                     # 몸통 (w, x, y, z)
    fw = quat_rot(bq, (1.0, 0.0, 0.0))
    pitch = np.degrees(np.arctan2(fw[:, 2], np.hypot(fw[:, 0], fw[:, 1])))
    with np.errstate(all="ignore"):
        fmin, fmax = np.nanmin(top[:, :2], 1), np.nanmax(top[:, :2], 1)
        rmin, rmax = np.nanmin(top[:, 2:], 1), np.nanmax(top[:, 2:], 1)
    fL, rL = (typ[:, 0] == 1) & (typ[:, 1] == 1), (typ[:, 2] == 1) & (typ[:, 3] == 1)
    fS, rS = (typ[:, 0] == 0) | (typ[:, 1] == 0), (typ[:, 2] == 0) | (typ[:, 3] == 0)
    kind = np.full(len(t), "", object)
    kind[fL & rS & (fmin - rmin > 0.10)] = "U1"                       # 뒷발 하나라도 아래 단에 남음
    kind[fS & rL & (fmax - rmin > 0.10)] = "U0"
    kind[fS & rL & (fmin - rmax < -0.10)] = "D0"
    kind[fL & rS & (fmin - rmax < -0.10)] = "D1"
    low = np.where(top[:, 2] < top[:, 3] - 0.10, "RL", np.where(top[:, 3] < top[:, 2] - 0.10, "RR", "둘"))   # U1 때 단에 남은 뒷발
    miss = float((typ == -1).mean())
    return t, a[:, 1:3], kind, pitch, miss, gap, low


def segments(t, kind):
    out = []
    i, n = 0, len(t)
    while i < n:
        if not kind[i]:
            i += 1
            continue
        k, j, last = kind[i], i, i
        while j + 1 < n and (kind[j + 1] == k or (not kind[j + 1] and t[j + 1] - t[last] < 0.3)):
            j += 1
            if kind[j] == k:
                last = j
        if t[last] - t[i] > 0.2:
            out.append((k, i, last))
        i = j + 1
    return out


def waits_of(row):
    W = []
    for e in [x for x in row.get("sb_creep", "").split() if x]:
        a, b = (float(x) for x in e.split(":")[0].split("-"))
        W.append((a + cs.OFF, b + cs.OFF))
    return W


def run_one(p, row, R):
    t, xy, kind, pitch, miss, gap, low = posture(p)
    R["miss"].append(miss)
    R["n"] += 1
    W = waits_of(row) if row else []
    for k, i, j in segments(t, kind):
        d = t[j] - t[i]
        R["dur"][k].append(d)
        if d > LONG:
            wait = any(a < t[j] and b > t[i] for a, b in W)
            R["long"][k].append((d, "기다림" if wait else "스스로", float(np.median(pitch[i:j + 1])), os.path.basename(p), round(t[i], 1),
                                 low[j] if k == "U1" else "", "끝까지" if t[-1] - t[j] < 1.0 else "풀림"))
    if row:
        for g in [float(x) for x in row.get("sb_guard_at", "").split() if x]:
            m = int(np.searchsorted(t, g + cs.OFF))
            m = min(m, len(t) - 1)
            R["guard"].append(kind[m] or "-")
        if "멈춤" in row.get("verdict", ""):
            R["stuck"].append((os.path.basename(p), (kind[-1] + (f" ({low[-1]} 이 단에)" if kind[-1] == "U1" else "")) or "-", float(pitch[-1]), row["verdict"].replace("★ ", "")))
    st = gap < 0.02
    R["gap"].append(float(np.median(gap[st])) if st.any() else np.nan)


def summarize(name, R):
    if not R["n"]:
        print(f"   {name:6s} 판 없음")
        return
    print(f"   {name:6s} {R['n']}판 · 자 확인: 디딤면 못 찾은 발 {100 * np.mean(R['miss']):.1f} % · 디딤 때 발 높이 가운데 {100 * np.nanmedian(R['gap']):.1f} cm")
    for k in KINDS:
        v = R["dur"][k]
        if not v:
            continue
        lg = R["long"][k]
        own = sum(1 for x in lg if x[1] == "스스로")
        end = sum(1 for x in lg if x[6] == "끝까지")
        print(f"     {k} {NAME[k]:22s} {len(v):3d}번 · 머문 시간 가운데 {np.median(v):.1f} · 가장 긴 {max(v):.1f}초 · "
              f"4초 넘음 {len(lg)} (스스로 {own} · 기다림 {len(lg) - own} · 판 끝까지 {end})"
              + ("" if not lg else " · 몸 앞 들림 가운데 " + f"{np.median([x[2] for x in lg]):+.0f}°"))
        for x in sorted(lg, reverse=True)[:8]:
            print(f"         {x[3]} · {x[4]}초부터 {x[0]:.1f}초 · {x[1]} · {x[6]} · 앞 들림 {x[2]:+.0f}°" + (f" · 단에 남은 뒷발 {x[5]}" if x[5] else ""))
    if R["guard"]:
        from collections import Counter
        c = Counter(R["guard"])
        print(f"     지키기 (push-steer) {len(R['guard'])}번 · 그때 자세: " + " · ".join(f"{k} {c[k]}" for k in KINDS + ["-"] if c[k]))
    for s in R["stuck"]:
        print(f"     멈춘 판 {s[0]} · {s[3]} · 끝 자세 {s[1]} · 끝 몸 앞 들림 {s[2]:+.0f}°")


def new():
    return {"n": 0, "miss": [], "gap": [], "dur": {k: [] for k in KINDS}, "long": {k: [] for k in KINDS}, "guard": [], "stuck": []}


def main():
    feet, tsv = sys.argv[1], sys.argv[2]
    rows = list(csv.DictReader(open(tsv, encoding="utf-8-sig"), delimiter="\t"))
    print("   묶음  판수 · 자 확인 / 걸침 꼴마다: 번수 · 머문 시간 · 4초 넘는 걸침 (스스로 = 기다리라는 때와 안 겹침) · 지키기 때의 자세 · 멈춘 판의 끝 자세")
    for arg in sys.argv[3:]:
        name, spec = arg.split("=", 1)
        R = new()
        if spec.startswith("ga:"):
            for p in sorted(glob.glob(spec[3:])):
                run_one(p, None, R)
            summarize(name, R)
            continue
        tu, td, frag = spec.split(",")
        for seed in cs_seeds():
            for d, tg, mode in (("up", tu, "sb-up"), ("down", td, "sb-down")):
                p = os.path.join(feet, f"{tg}{d}_{frag}_s{seed}.csv")
                rr = [r for r in rows if r["tag"] == tg and r["mode"] == mode and cs.seed_of(r) == seed]
                if os.path.exists(p) and rr:
                    run_one(p, rr[-1], R)
        summarize(name, R)


if __name__ == "__main__":
    main()
