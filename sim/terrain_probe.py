# terrain_probe.py — 99-115: 새 학습 지형 (switch2 · lobby · 길잡이) 탐침의 미리 정한 읽기 (읽기만).
#   쓰는 법:  python terrain_probe.py 탐침학습로그 [견줄학습로그]        (견줄 것: 같은 씨앗 · 새 지형 없는 판 · train99Eok5a_train.log)
#   읽기 (README 99-115 · 모두 지나야 0 으로 끝남):
#     1. 줄: [새 지형 99-115] (switch2_up · switch2_down · lobby_up · lobby_down) · [길 따라 99-115] (그 위의 개 0 아님) · [꺾인 계단] (옛 조각도 그대로)
#     2. 끝까지: 999번째 줄 있음 · NaN 감시 0
#     3. 길을 따라 감: Curriculum/path_prog (끝난 판의 새 조각 위 개가 길 따라 간 거리) 900~999번째 평균 ≥ 2.0 m
#     4. 꺾는 곳을 지남: Curriculum/path_pass (그 가운데 승급 거리 = 겨냥한 꺾는 곳을 넘은 몫) 900~999번째 평균 ≥ 0.05
#     5. 새 조각의 지형 단계: Curriculum/path_level 999번째 ≥ 1.0 (0 으로 갇히지 않음)
#     6. 전체 지형 단계: 999번째가 500번째보다 높고, 견줄 로그 (99Eok5a) 999번째의 0.8 배 이상 (견줄 로그가 없으면 ≥ 1.0)
#     7. 몸통 닿음으로 끝난 판 (Episode_Termination/base_contact) 900~999번째 평균 ≤ 0.09
#   적기만: 500번째의 같은 값 · switch_prog (옛 꺾인 계단) · Mean reward · 견줄 로그의 값.
#   일곱 다 지나면 로그 옆에 terrain_probe_ok.txt 를 쓰고, 못 지나면 지움.
import os
import re
import sys


def blocks(path):
    L = open(path, encoding="utf-8", errors="replace").read()
    out = {}
    for b in re.split(r"Learning iteration\s+", L)[1:]:
        m = re.match(r"(\d+)/", b)
        if m:
            out[int(m.group(1))] = b
    return L, out


def val(b, key):
    m = re.search(re.escape(key) + r":\s*(-?[\d.eE+-]+|nan|inf)", b or "")
    return float(m.group(1)) if m else float("nan")


def mean_over(bl, key, a, z):
    v = [val(bl[i], key) for i in range(a, z + 1) if i in bl]
    v = [x for x in v if x == x]
    return sum(v) / len(v) if v else float("nan")


def main():
    L, bl = blocks(sys.argv[1])
    ok = True

    def mark(c):
        return "✔" if c else "✖"
    m_new = re.search(r"\[새 지형 99-115\][^\n]*", L)
    m_path = re.search(r"\[길 따라 99-115\][^\n]*", L)
    m_old = re.search(r"\[꺾인 계단\][^\n]*", L)
    c_new = bool(m_new) and all(k in m_new.group(0) for k in ("switch2_up", "switch2_down", "lobby_up", "lobby_down"))
    c_path = bool(m_path) and ("그 위의 개 0 /" not in m_path.group(0))
    c1 = c_new and c_path and bool(m_old)
    ok &= c1
    print(f"1. 줄 {mark(c1)} — 새 지형 {mark(c_new)} · 길 따라 {mark(c_path)} · 꺾인 계단 {mark(bool(m_old))}")
    for m in (m_new, m_path, m_old):
        if m:
            print("     " + m.group(0)[:260])
    nan = len(re.findall(r"\[NaN 감시 #", L))
    last = max(bl) if bl else -1
    c2 = (999 in bl) and nan == 0
    ok &= c2
    print(f"2. 끝까지 {mark(c2)} — 마지막 {last}번째 · NaN 감시 {nan}")
    pp = mean_over(bl, "Curriculum/path_prog", 900, 999)
    c3 = pp >= 2.0
    ok &= c3
    print(f"3. 길을 따라 감 {mark(c3)} — path_prog 900~999번째 평균 {pp:.2f} m (≥ 2.0) · (적기만) 400~500번째 {mean_over(bl, 'Curriculum/path_prog', 400, 500):.2f}")
    ps = mean_over(bl, "Curriculum/path_pass", 900, 999)
    c4 = ps >= 0.05
    ok &= c4
    print(f"4. 꺾는 곳을 지남 {mark(c4)} — path_pass 900~999번째 평균 {ps:.3f} (≥ 0.05) · (적기만) 400~500번째 {mean_over(bl, 'Curriculum/path_pass', 400, 500):.3f}")
    pl9 = val(bl.get(999), "Curriculum/path_level")
    c5 = pl9 >= 1.0
    ok &= c5
    print(f"5. 새 조각의 지형 단계 {mark(c5)} — path_level 999번째 {pl9:.3f} (≥ 1.0) · (적기만) 500번째 {val(bl.get(500), 'Curriculum/path_level'):.3f}")
    t5, t9 = val(bl.get(500), "Curriculum/terrain_levels"), val(bl.get(999), "Curriculum/terrain_levels")
    ref9 = float("nan")
    if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
        _, b2 = blocks(sys.argv[2])
        ref9 = val(b2.get(999), "Curriculum/terrain_levels")
    floor = 0.8 * ref9 if ref9 == ref9 else 1.0
    c6 = t9 > t5 and t9 >= floor
    ok &= c6
    print(f"6. 전체 지형 단계 {mark(c6)} — 500번째 {t5:.3f} · 999번째 {t9:.3f} (≥ {floor:.3f}" + (f" = 견줄 로그 999번째 {ref9:.3f} × 0.8)" if ref9 == ref9 else ")"))
    bc = mean_over(bl, "Episode_Termination/base_contact", 900, 999)
    c7 = bc <= 0.09
    ok &= c7
    print(f"7. 몸통 닿음으로 끝난 판 {mark(c7)} — 900~999번째 평균 {bc:.4f} (≤ 0.09)")
    print(f"   (적기만) 옛 꺾인 계단 switch_prog 900~999번째 {mean_over(bl, 'Curriculum/switch_prog', 900, 999):.2f} m · "
          f"Mean reward 999번째 {val(bl.get(999), 'Mean reward'):.2f} · 판 길이 {val(bl.get(999), 'Mean episode length'):.1f}")
    if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
        print(f"   (견줌 · {os.path.basename(sys.argv[2])}) 지형 단계 500 · 999번째 {val(b2.get(500), 'Curriculum/terrain_levels'):.3f} · {ref9:.3f} · "
              f"switch_prog 900~999 {mean_over(b2, 'Curriculum/switch_prog', 900, 999):.2f} m · 몸통 닿음 900~999 {mean_over(b2, 'Episode_Termination/base_contact', 900, 999):.4f} · "
              f"Mean reward 999번째 {val(b2.get(999), 'Mean reward'):.2f}")
    print("→ " + ("일곱 다 지남 — 새 지형으로 본 판을 돌릴 수 있음 (돌릴지는 사이안 님이 정함)" if ok else "못 지난 것이 있음 (위 ✖)"))
    flag = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "terrain_probe_ok.txt")
    if ok:
        open(flag, "w", encoding="utf-8").write("ok\n")
    elif os.path.exists(flag):
        os.remove(flag)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
