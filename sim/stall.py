# stall.py — 99-77: 가 내려가기 머뭇거림 자 — 지키기 (71 · 4초 동안 15 cm 도 못 감) 가 볼 자리를 자취로 찾아, 스스로 풀리는지 · 얼마나 머무는지 (읽기만 · numpy 만)
#   쓰는 법:  python stall.py 발자취폴더 runs.tsv "이름=꼬리표,파일이름조각" ...    (자취 = {꼬리표}down_{조각}_at{출발}.csv · 출발 15곳)
#   셈 (README 99-77 · 셈하기 전에 정함):
#     재는 때   = 판 시작 2.06초 (걸음 잡기 2초 + 0.06초 시계 맞추기 · creep_split.py) 부터 목표에 닿은 때 (runs.tsv sb_goal_s + 0.06) 까지 · 못 닿았으면 자취 끝까지
#     머뭇      = 지난 4초 동안 수평으로 15 cm 도 못 간 때가 이어진 한 덩이 (sim_go2.py 의 지키기와 같은 잣대) · 시작 = 지키기가 켜졌을 때
#     머뭇 길이 = 그 덩이가 이어진 시간 + 4초 (느려지기 시작해서 다시 4초에 15 cm 를 가기까지)
#     풀림      = 재는 때가 끝나기 전에 덩이가 끝남 (스스로 다시 감) · 못 풀림 = 끝까지 이어짐
#     자 확인   = 지키기를 켠 판에서는 첫 머뭇의 시작이 runs.tsv 의 첫 sb_guard_at 과 맞는가 (가장 큰 차 · 초)
import csv
import os
import sys

import numpy as np

csv.field_size_limit(10 ** 8)
OFF = 0.06
FIFT = ["2.0", "2.1", "2.2", "2.3", "2.4", "2.05", "2.15", "2.25", "2.35", "2.45", "2.55", "2.65", "2.75", "2.85", "2.95"]


def episodes(p, goal):
    a = np.genfromtxt(p, delimiter=",", comments="#", skip_header=2)
    t, xy, z = a[:, 0], a[:, 1:3], a[:, 3]
    w, qx, qy, qz = a[:, 4], a[:, 5], a[:, 6], a[:, 7]
    pitch = np.degrees(np.arcsin(np.clip(2 * (w * qy - qz * qx), -1, 1)))
    t_end = (goal + OFF) if goal is not None else t[-1]
    j = np.searchsorted(t, t - 4.0)                      # 4초 앞의 줄
    d4 = np.linalg.norm(xy - xy[j], axis=1)
    ok = (t >= 2.0 + OFF + 4.0) & (t <= t_end)
    slow = ok & (d4 < 0.15)
    E = []
    i = 0
    n = len(t)
    while i < n:
        if slow[i]:
            k = i
            while k + 1 < n and slow[k + 1]:
                k += 1
            done = (k + 1 < n) and ok[k + 1]
            E.append(dict(t0=t[i] - OFF, L=t[k] - t[i] + 4.0, done=done, z=z[i], pitch=pitch[i]))
            i = k + 1
        else:
            i += 1
    return E, t_end - OFF


def main():
    feet, tsv = sys.argv[1], sys.argv[2]
    rows = list(csv.DictReader(open(tsv, encoding="utf-8-sig"), delimiter="\t"))
    print("   묶음  판수 · 목표 닿음 · 바닥까지 걸린 초 가운데 · 머뭇이 든 판 · 머뭇 번수 · 머뭇 길이 가운데 · 가장 긴 초 · 10초 넘음 · 못 풀림 · 머뭇 때 앞 숙임 가운데 · 자 확인 (지키기 켠 판만)")
    for arg in sys.argv[3:]:
        name, spec = arg.split("=", 1)
        tg, frag = spec.split(",")
        E_all, n, n_goal, goals, n_with, chk = [], 0, 0, [], 0, []
        for at in FIFT:
            p = os.path.join(feet, f"{tg}down_{frag}_at{at}.csv")
            rr = [r for r in rows if r["tag"] == tg and r["mode"] == "sb-down" and abs(float(r["at"] or -1) - float(at)) < 1e-6]
            if not (os.path.exists(p) and rr):
                continue
            r = rr[-1]
            goal = float(r["sb_goal_s"]) if r.get("sb_goal_s") else None
            E, _ = episodes(p, goal)
            n += 1
            if goal is not None:
                n_goal += 1
                goals.append(goal)
            if E:
                n_with += 1
            E_all += E
            ga = [float(x) for x in r.get("sb_guard_at", "").split() if x]
            if ga and E:
                chk.append(abs(E[0]["t0"] - ga[0]))
        if n == 0:
            print(f"   {name:6s} (자취 또는 runs.tsv 줄이 없음)")
            continue
        L = [e["L"] for e in E_all]
        med = lambda v: f"{np.median(v):.1f}" if v else "—"
        ck = f"{max(chk):.2f}초 ({len(chk)}판)" if chk else "—"
        print(f"   {name:6s} {n:2d}판 · {n_goal} · {med(goals)} · {n_with} · {len(E_all)} · {med(L)} · {(max(L) if L else 0):.1f} · {sum(1 for x in L if x > 10)} · "
              f"{sum(1 for e in E_all if not e['done'])} · {med([e['pitch'] for e in E_all])}° · {ck}")
        for e in sorted(E_all, key=lambda e: -e["L"])[:5]:
            print(f"       {e['t0']:6.1f}초부터 {e['L']:5.1f}초 · 몸 높이 {e['z']:.2f} m · 앞 숙임 {e['pitch']:+.0f}° · {'풀림' if e['done'] else '못 풀림'}")


if __name__ == "__main__":
    main()
