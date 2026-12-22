# liftwait.py — 99-22: 기다리는 동안 "발을 든 채 서 있나" (세 다리로 얼어붙기) 를 셈 (읽기만 · numpy 만).
#   쓰는 법:  python liftwait.py 발자취폴더 runs.tsv "이름=오르기꼬리표,내려가기꼬리표,파일이름조각" ...    (creep_split.py 와 같은 묶음 · 나 판 씨앗 11~20)
#             평지 판:  "이름=flat:경로\*.csv"   (판 전체 · 처음 2초 뺌 · 바닥 = 0)
#   기다림 = runs.tsv 의 sb_creep (1초 넘는 것) · 멈춘 때 (creep_split.py 와 같은 자) 0.5초 뒤부터 끝까지만 봄 (멈추는 동안의 걸음은 뺌).
#   발 높이 = 발끝 (종아리 + 0.213 m) 공 아래 끝이 그 아래 디딤면 (scuff.py 의 계단 모양) 보다 높은 만큼 · 기다림 동안의 가운데.
#   들린 발 = 그 가운데가 3 cm 넘는 발. 자 확인: 기다림마다 가장 낮은 발의 높이 가운데 (0 안팎이어야 함 · 디딤면 셈이 맞는지).
import csv
import glob
import os
import sys

import numpy as np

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
LEGS = ["FL", "FR", "RL", "RR"]
LIFT = 0.03


def foot_gap(p, flat=False):
    at, a = load(p)
    t = a[:, 0]
    S, L = boxes(at)
    allb = np.vstack([S, L])
    G = []
    for i in range(4):
        c = a[:, 8 + 7 * i: 8 + 7 * i + 3]
        q = a[:, 8 + 7 * i + 3: 8 + 7 * i + 7][:, [3, 0, 1, 2]]
        P = c + quat_rot(q, (0.0, 0.0, -L_CALF))
        if flat:
            top = np.zeros(len(t))
        else:
            inside = (allb[:, 0] <= P[:, 0:1]) & (P[:, 0:1] <= allb[:, 1]) & (allb[:, 2] <= P[:, 1:2]) & (P[:, 1:2] <= allb[:, 3]) & (allb[:, 5] <= P[:, 2:3] + 0.05)
            top = np.where(inside, allb[:, 5], -1.0).max(1)
            top = np.where(top < -0.5, 0.0, top)
        G.append(P[:, 2] - R_FOOT - top)
    return t, a[:, 1:3], np.stack(G, 1)


def one_wait(t, G, t_from, t_to):
    m = (t >= t_from) & (t <= t_to)
    if m.sum() < 20:
        return None
    med = np.median(G[m], axis=0)
    return med


def summarize(name, W):
    if not W:
        print(f"   {name:6s} 기다림 없음")
        return
    M = np.array(W)
    lifted = M > LIFT
    n1 = int((lifted.sum(1) >= 1).sum())
    n2 = int((lifted.sum(1) >= 2).sum())
    hs = M[lifted] * 100
    per = " · ".join(f"{lg} {int(lifted[:, i].sum())}" for i, lg in enumerate(LEGS))
    low = np.median(M.min(1)) * 100
    print(f"   {name:6s} {len(W)}번 · 들린 발이 있는 기다림 {n1} ({100 * n1 / len(W):.0f} %) · 두 발 넘게 {n2} · "
          f"들린 높이 가운데 {np.median(hs) if len(hs) else 0:.1f} · 가장 큰 {np.max(hs) if len(hs) else 0:.1f} cm · 다리마다 {per} · 자 확인 (가장 낮은 발 가운데) {low:.1f} cm")


def main():
    feet, tsv = sys.argv[1], sys.argv[2]
    rows = list(csv.DictReader(open(tsv, encoding="utf-8-sig"), delimiter="\t"))
    print(f"   묶음  기다림 · 들린 발 (멈춘 뒤 발 높이 가운데 > {LIFT * 100:.0f} cm) 이 있는 기다림 · 두 발 넘게 · 들린 높이 · 다리마다 · 자 확인")
    for arg in sys.argv[3:]:
        name, spec = arg.split("=", 1)
        W = []
        if spec.startswith("flat:"):
            for p in sorted(glob.glob(spec[5:])):
                t, xy, G = foot_gap(p, flat=True)
                w = one_wait(t, G, t[0] + 2.0, t[-1])
                if w is not None:
                    W.append(w)
            summarize(name, W)
            continue
        tu, td, frag = spec.split(",")
        for seed in cs_seeds():
            for d, tg, mode in (("up", tu, "sb-up"), ("down", td, "sb-down")):
                p = os.path.join(feet, f"{tg}{d}_{frag}_s{seed}.csv")
                rr = [r for r in rows if r["tag"] == tg and r["mode"] == mode and cs.seed_of(r) == seed]
                if not os.path.exists(p) or not rr:
                    continue
                t, xy, G = foot_gap(p)
                for e in [x for x in rr[-1].get("sb_creep", "").split() if x]:
                    q = e.split(":")
                    a, b = (float(x) for x in q[0].split("-"))
                    if len(q) < 4 or b - a < 1.0:
                        continue
                    s = cs.split_one(t, xy, a + cs.OFF, b + cs.OFF)
                    t0 = a + cs.OFF + (s["tstop"] + 0.5 if s and s["tstop"] is not None else 1.0)
                    w = one_wait(t, G, t0, b + cs.OFF)
                    if w is not None:
                        W.append(w)
        summarize(name, W)


if __name__ == "__main__":
    main()
