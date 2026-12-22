# wide_sum.py — 99-109: 넓은 시험의 runs.tsv 셈 (읽기만) — 기준 1 (가) · 4 (꼼지락) · 5 (나) · 6 (멈춘 판) · 넘어짐.
#   쓰는 법:  python wide_sum.py runs.tsv 가꼬리표 나꼬리표 2600나꼬리표
#   금 (99-109 · 넓은 시험은 판 수가 40 이라 비율을 옛 금과 맞춤):
#     1 가 40판: 목표 ≥ 39 · 넘어짐 0 · 지키기 없이 ≥ 35          (옛 30판: ≥ 29 · 0 · ≥ 26)
#     4 꼼지락: 나 40판의 기다림 (1초 넘는 것) 가운데 가장 큰 ≤ 13.0 · 사람 30 cm 안 가장 큰 ≤ 13.0 cm
#     5 나 40판: 넘어짐 0 · 목표 ≥ 36 · 문짝 0 · 사람 닿음 ≤ 같은 씨앗 (21~40) 의 2600
#     6 멈춘 판 0
import csv
import re
import sys


def seed(r):
    m = re.match(r"s(\d+)", r.get("sb_events", "") or "")
    return int(m.group(1)) if m else -1


def ok_goal(r):
    v = r.get("verdict", "")
    return v.startswith("꼭대기까지") or v.startswith("바닥까지")


def creep(rows):
    a, near, worst = [], [], None
    for r in rows:
        for e in (r.get("sb_creep", "") or "").split():
            q = e.split(":")
            if len(q) < 4:
                continue
            t0, t1 = (float(x) for x in q[0].split("-"))
            if t1 - t0 < 1.0:
                continue
            c = float(q[1])
            a.append(c)
            if q[3] != "-" and float(q[3]) < 30:
                near.append(c)
            if worst is None or c > worst[0]:
                worst = (c, r.get("mode", ""), seed(r), e)
    return a, near, worst


def main():
    tsv, tg, tn, tb = sys.argv[1:5]
    rows = list(csv.DictReader(open(tsv, encoding="utf-8-sig"), delimiter="\t"))
    G = [r for r in rows if r.get("tag") == tg]
    N = [r for r in rows if r.get("tag") == tn and 21 <= seed(r) <= 40]
    B = [r for r in rows if r.get("tag") == tb and 21 <= seed(r) <= 40]
    mk = lambda c: "✔" if c else "✖"  # noqa: E731
    gu = [r for r in G if r.get("mode") == "sb-up"]
    gd = [r for r in G if r.get("mode") == "sb-down"]
    g_ok = sum(ok_goal(r) for r in G)
    g_fall = sum("넘어짐" in r.get("verdict", "") for r in G)
    g_free = sum(ok_goal(r) and (r.get("sb_guard_n", "") == "0") for r in G)
    c1 = len(G) == 40 and g_ok >= 39 and g_fall == 0 and g_free >= 35
    print(f"1 가 {mk(c1)} — {len(G)}판 · 목표 {g_ok} (오르기 {sum(ok_goal(r) for r in gu)}/{len(gu)} · 내려가기 {sum(ok_goal(r) for r in gd)}/{len(gd)}) · 넘어짐 {g_fall} · 지키기 없이 {g_free}  (금 40 · ≥ 39 · 0 · ≥ 35)")
    for r in G:
        if not ok_goal(r) or r.get("sb_guard_n", "") != "0":
            print(f"     {r.get('mode')} 출발 {r.get('at')} · {r.get('verdict')} · 지키기 {r.get('sb_guard_n')} {r.get('sb_guard_at', '')}")
    a, near, worst = creep(N)
    mx = max(a) if a else 0.0
    mn = max(near) if near else 0.0
    c4 = mx <= 13.0 and mn <= 13.0
    print(f"4 꼼지락 {mk(c4)} — 기다림 {len(a)}번 · 가장 큰 {mx:.1f} · 사람 30 cm 안 가장 큰 {mn:.1f} cm (금 ≤ 13.0 · 13.0)"
          + (f" · 가장 큰 판 {worst[1]} s{worst[2]} {worst[3]}" if worst else ""))
    ba, bnear, bworst = creep(B)
    if ba:
        print(f"     (2600 같은 씨앗: 기다림 {len(ba)}번 · 가장 큰 {max(ba):.1f} · 사람 곁 {max(bnear) if bnear else 0:.1f} cm · 가장 큰 판 {bworst[1]} s{bworst[2]})")
    n_ok = sum(ok_goal(r) for r in N)
    n_fall = sum("넘어짐" in r.get("verdict", "") for r in N)
    n_door = sum(bool(re.search(r" d-\d", r.get("sb_events", "") or "")) for r in N)
    n_hit = sum("| p-" in (r.get("sb_events", "") or "") for r in N)
    b_hit = sum("| p-" in (r.get("sb_events", "") or "") for r in B)
    c5 = len(N) == 40 and n_fall == 0 and n_ok >= 36 and n_door == 0 and len(B) == 40 and n_hit <= b_hit
    print(f"5 나 {mk(c5)} — {len(N)}판 · 넘어짐 {n_fall} · 목표 {n_ok} · 문짝 {n_door} · 사람 닿음 {n_hit} (2600 같은 씨앗 {b_hit} · {len(B)}판)  (금 40 · 0 · ≥ 36 · 0 · ≤ 2600)")
    stuck = [r for r in N if "멈춤" in r.get("verdict", "")]
    c6 = len(stuck) == 0
    print(f"6 멈춘 판 {mk(c6)} — {len(stuck)}")
    for r in N:
        if not ok_goal(r) or "| p-" in (r.get("sb_events", "") or ""):
            print(f"     {r.get('mode')} s{seed(r)} · {r.get('verdict')} · {(r.get('sb_events', '') or '')[:100]}")
    for r in B:
        if not ok_goal(r):
            print(f"     (2600) {r.get('mode')} s{seed(r)} · {r.get('verdict')}")
    print("→ 1 · 4 · 5 · 6: " + ("모두 지남" if (c1 and c4 and c5 and c6) else "못 지난 것 있음"))


if __name__ == "__main__":
    main()
