# rrstep.py — 99-97: 2층 층 계단참 들머리에서 오른 뒷발 (RR) 을 셈 (읽기만 · numpy 만 · scuff.py 의 계단 모양)
#   자리: 오르며 B 줄 마지막 단 F1_B9 (윗면 4.6 · x at+0.24~at+0.48) → F1_B10 · 2층 층 바닥 (4.8) · 왼쪽으로 돌아 다음 층으로.
#   99-100: 계단 시작 자리 at 는 판마다 다름 (나 판 2.0 · 가 판 2.0~2.95) — 자취 첫 줄의 at= 로 셈 (첫 판은 2.0 으로 박아 두어 가 판의 at ≠ 2.0 이 틀렸음).
#   쓰는 법:  python rrstep.py "경로\*.csv" ...
#   ① 걸음: 판마다 RR 이 B9 에서 마지막으로 든 때 — 그때 4.8 위에 있던 다른 발 · RR 다리 폄 (엉덩이 관절 ~ 발끝 / 0.426)
#           · 몸 x · yaw · 든 높이 가장 큰 (발 공 아래 끝 − 4.6 · 20 이 넘어야 올라섬) · 뒤에 올라섰나 (up) · 판 끝까지 (end)
#   ② 걸린 꼴: 세 발이 4.8 · RR 만 4.6 인 0.2초 넘는 때 — RR 발 공과 앞면 (x 2.24) 사이 · 든 번 · 다리 폄 · 몸 자세 · RL 자리
#   엉덩이 관절 자리는 몸통 + 몸통 자세로 돌린 (±0.1934, ±0.142, 0) 의 어림 (옆 벌림을 빼고 셈).
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scuff as S_  # noqa: E402

R, LC = S_.R_FOOT, S_.L_CALF
HIP = {0: (0.1934, 0.142), 1: (0.1934, -0.142), 2: (-0.1934, 0.142), 3: (-0.1934, -0.142)}


def read(p):
    at, a = S_.load(p)
    St, L = S_.boxes(at)
    allb = np.vstack([St, L])
    t = a[:, 0]
    bq, bpos = a[:, 4:8], a[:, 1:4]
    w, x, y, z = bq.T
    yaw = np.degrees(np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
    pitch = np.degrees(np.arcsin(np.clip(2 * (w * y - z * x), -1, 1)))
    roll = np.degrees(np.arctan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)))
    tips, tops = [], []
    for i in range(4):
        c = a[:, 8 + 7 * i: 8 + 7 * i + 3]
        q = a[:, 8 + 7 * i + 3: 8 + 7 * i + 7][:, [3, 0, 1, 2]]
        P = c + S_.quat_rot(q, (0, 0, -LC))
        tips.append(P)
        ins = (allb[:, 0] <= P[:, 0:1]) & (P[:, 0:1] <= allb[:, 1]) & (allb[:, 2] <= P[:, 1:2]) & (P[:, 1:2] <= allb[:, 3]) & (allb[:, 5] <= P[:, 2:3] + 0.05)
        top = np.where(ins, allb[:, 5], -1.0).max(1)
        tops.append(np.where(top < -0.5, 0.0, top))
    hip3 = bpos + S_.quat_rot(bq, (HIP[3][0], HIP[3][1], 0.0))
    return dict(at=at, t=t, tips=tips, tops=tops, yaw=yaw, pitch=pitch, roll=roll, bpos=bpos, hip3=hip3)


def step_one(p):
    d = read(p)
    t, tips, tops, yaw, bpos, hip3 = d["t"], d["tips"], d["tops"], d["yaw"], d["bpos"], d["hip3"]
    P = tips[3]
    at = d["at"]
    onB9 = (np.abs(tops[3] - 4.6) < 0.01) & (P[:, 0] > at + 0.24) & (P[:, 0] < at + 0.48) & (P[:, 1] > 1.0)
    gap = P[:, 2] - R - 4.6
    idx = np.where(onB9)[0]
    nm = os.path.basename(p)
    if not len(idx):
        return f"{nm} — RR 이 B9 에 없음"
    k1 = idx[-1]
    k0 = k1
    while k0 > 0 and onB9[k0 - 1]:
        k0 -= 1
    lf = np.where(gap[k0:k1 + 1] > 0.03)[0]
    kl = k0 + lf[-1] if len(lf) else k1
    ks = kl
    while ks > k0 and gap[ks - 1] > 0.01:
        ks -= 1
    who = "".join(n for i, n in enumerate(["FL", "FR", "RL"]) if abs(tops[i][ks] - 4.8) < 0.01)
    ext = np.linalg.norm(hip3[ks] - P[ks]) / (2 * 0.213)
    after = "up" if k1 + 1 < len(t) and tops[3][k1 + 1] > 4.7 else ("end" if k1 >= len(t) - 2 else "other")
    return (f"{nm} · B9 {t[k0]:6.1f}~{t[k1]:6.1f}초 · 든 때 {t[ks]:6.1f} · 그때 4.8 위 {who or '-':7s} · 다리 폄 {ext:.2f} · "
            f"몸 x − at {bpos[ks, 0] - d['at']:.2f} · yaw {yaw[ks]:5.0f} · 든 높이 가장 큰 {gap[ks:k1 + 1].max() * 100:4.1f} cm · 뒤 {after}")


def catch_one(p):
    d = read(p)
    t, tips, tops = d["t"], d["tips"], d["tops"]
    dt = float(np.median(np.diff(t)))
    m = np.all([np.abs(tops[i] - 4.8) < 0.01 for i in range(3)], 0) & (np.abs(tops[3] - 4.6) < 0.01)
    out, k, nj = [], 0, int(0.3 / dt)
    while k < len(m):
        if not m[k]:
            k += 1
            continue
        j = k
        while j < len(m) and (m[j] or m[j + 1:j + 1 + nj].any()):
            j += 1
        j = min(j, len(m) - 1)
        if t[j] - t[k] >= 0.2:
            P = tips[3][k:j + 1]
            gap = P[:, 2] - R - 4.6
            dxr = P[:, 0] - R - (d["at"] + 0.24)
            ext = np.linalg.norm(d["hip3"][k:j + 1] - P, axis=1) / (2 * 0.213)
            lifts = gap > 0.03
            rl = tips[2][k:j + 1]
            ended = "end" if j >= len(t) - 2 else ("up" if tops[3][min(j + 1, len(t) - 1)] > 4.7 else "other")
            sl = slice(k, j + 1)
            out.append(f"{os.path.basename(p)} · {t[k]:6.1f}초부터 {t[j] - t[k]:6.1f}초 · {ended:5s} | RR 앞면까지 가운데 {np.median(dxr) * 100:4.1f} · 가장 가까운 {dxr.min() * 100:4.1f} cm · "
                       f"든 번 {int((lifts[1:] & ~lifts[:-1]).sum())} · 든 높이 가장 큰 {gap.max() * 100:4.1f} | 다리 폄 {np.median(ext):.2f} | "
                       f"몸 yaw {np.median(d['yaw'][sl]):5.0f} · pitch {np.median(d['pitch'][sl]):4.0f} · roll {np.median(d['roll'][sl]):4.0f} · x − at {np.median(d['bpos'][sl, 0]) - d['at']:.2f} | "
                       f"RL x − at {np.median(rl[:, 0]) - d['at']:.2f} (B10 = 0.00~0.24) · 뒷발 사이 {np.median(np.linalg.norm(P[:, :2] - rl[:, :2], axis=1)) * 100:3.0f} cm")
        k = j + 1
    return out


if __name__ == "__main__":
    files = [p for pat in sys.argv[1:] for p in sorted(glob.glob(pat))]
    print("① 걸음 (RR 이 B9 에서 마지막으로 든 때)")
    for p in files:
        print("  " + step_one(p))
    print("② 걸린 꼴 (세 발 4.8 · RR 만 4.6 · 0.2초 넘음)")
    for p in files:
        for s in catch_one(p):
            print("  " + s)
