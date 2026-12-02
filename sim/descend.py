# descend.py — 99-71: 내리막 걸음 자 — "겁먹은 걸음" (내리막 위에서 네 발을 다 딛고 버티는가) (읽기만 · numpy 만)
#   쓰는 법:  python descend.py 발자취폴더 runs.tsv 씨앗 "이름=꼬리표,파일이름조각" ...   (씨앗 자리에 all → 11~20 열 판을 모두 합쳐 셈 · 판 끝 멈춘 꼬리는 판 수 · 가장 긴 초)
#     예:  python descend.py feet runs.tsv 12 "2600=26h,2600" "99Y5b=99Y5bn,99Y5b_4999" "99P5b=99P5bn,99P5b_4999"
#   셈 (README 99-71 · 셈하기 전에 정함):
#     내리막 위  = 몸 앞 숙임 > 15° 인 때 · 기다림 (runs.tsv sb_creep 의 시작 −0.5초 ~ 끝 +1.0초) 과 판 끝의 멈춘 꼬리 (마지막 10초 동안 몸이 2 cm 안 → 그 멈춤의 시작부터) 를 뺌
#     발끝      = 종아리 끝 (perch.py 와 같은 셈) · "움직이는 발" = 수평 > 0.10 m/s 또는 위아래 > 0.10 m/s
#     네 발 다 섬 = 움직이는 발 0 인 때의 몫 · 몸 거의 섬 = 몸통 수평 < 0.02 m/s 인 때의 몫 · 몸 빠르기 가운데 · 앞 숙임 가운데
import csv
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perch as pc  # noqa: E402

csv.field_size_limit(10 ** 8)


def one(p, row):
    a = np.genfromtxt(p, delimiter=",", comments="#", skip_header=2)
    t = a[:, 0]
    dt = np.median(np.diff(t))
    w, qx, qy, qz = a[:, 4], a[:, 5], a[:, 6], a[:, 7]
    pitch = np.degrees(np.arcsin(np.clip(2 * (w * qy - qz * qx), -1, 1)))
    v = np.hypot(*np.gradient(a[:, 1:3], t, axis=0).T)
    mv = []
    for i in range(4):
        c = a[:, 8 + 7 * i: 8 + 7 * i + 3]
        q = a[:, 8 + 7 * i + 3: 8 + 7 * i + 7][:, [3, 0, 1, 2]]
        P = c + pc.quat_rot(q, (0.0, 0.0, -pc.L_CALF))
        fv = np.hypot(*np.gradient(P[:, :2], t, axis=0).T)
        fz = np.gradient(P[:, 2], t)
        mv.append((fv > 0.10) | (np.abs(fz) > 0.10))
    mv = np.stack(mv, 1)
    on = pitch > 15
    for e in [x for x in row.get("sb_creep", "").split() if x]:
        a0, b0 = (float(x) for x in e.split(":")[0].split("-"))
        on &= ~((t >= a0 - 0.5) & (t <= b0 + 1.0))
    xy = a[:, 1:3]
    end = len(t)
    k = end - 1
    while k > 0 and np.linalg.norm(xy[k] - xy[-1]) < 0.02:
        k -= 1
    if t[-1] - t[k] >= 10.0:
        end = k + 1
    on[end:] = False
    return dict(dt=dt, v=v[on], four=(~mv).all(1)[on], pitch=pitch[on],
                tail=t[-1] - t[end - 1] if end < len(t) else 0.0)


def show(name, D, seed):
    if not D:
        print(f"   {name:6s} (자취 또는 runs.tsv 줄이 없음)")
        return
    v = np.concatenate([d["v"] for d in D])
    four = np.concatenate([d["four"] for d in D])
    pit = np.concatenate([d["pitch"] for d in D])
    T = sum(len(d["v"]) * d["dt"] for d in D)
    tails = [d["tail"] for d in D if d["tail"] > 0]
    tl = f"{len(tails)} 판 · 가장 긴 {max(tails):.1f}" if tails else "0"
    print(f"   {name:6s} {len(D):2d}판 · {T:6.1f} · {np.median(v):.3f} · {100 * four.mean():4.1f} · {100 * (v < 0.02).mean():4.1f} · {np.median(pit):4.1f} · {tl}")

def main():
    feet, tsv, sd = sys.argv[1], sys.argv[2], sys.argv[3]
    seeds = list(range(11, 21)) if sd == "all" else [int(sd)]
    rows = list(csv.DictReader(open(tsv, encoding="utf-8-sig"), delimiter="\t"))
    print(f"   묶음  판수 · 내리막 위 초 (기다림 · 멈춘 꼬리 뺌) · 몸 빠르기 가운데 m/s · 네 발 다 섬 % · 몸 거의 섬 % · 앞 숙임 가운데 ° · 판 끝 멈춘 꼬리   (나 내려가기 · 씨앗 {sd})")
    for arg in sys.argv[4:]:
        name, spec = arg.split("=", 1)
        tg, frag = spec.split(",")
        D = []
        for seed in seeds:
            p = os.path.join(feet, f"{tg}down_{frag}_s{seed}.csv")
            rr = [r for r in rows if r["tag"] == tg and r["mode"] == "sb-down" and r.get("sb_events", "").startswith(f"s{seed} ")]
            if os.path.exists(p) and rr:
                D.append(one(p, rr[-1]))
        show(name, D, sd)

if __name__ == "__main__":
    main()
