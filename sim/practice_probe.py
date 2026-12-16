# practice_probe.py — 99-107: 연습 셋 (다리 힘 빼기 · 자세 넣기 · 걸친 자세 되감기) 탐침의 미리 정한 읽기 (읽기만).
#   쓰는 법:  python practice_probe.py 탐침학습로그 [견줄학습로그]        (견줄 것: 같은 씨앗 · 연습 없는 판 · 예 train99Eok5a_train.log)
#   읽기 (99-107 · 모두 지나야 0 으로 끝남 · 하나라도 못 지나면 1 → chain99 가 본 판 전에 멈춤):
#     1. 줄: [연습 99] 머리 · 준비 (꺼진 장치 없음) · 첫 시작 / 첫 적용 / 첫 적어 둠 / 되감기 첫 적용 넷 · "[연습 99] ✖" 0
#     2. 끝까지: 999번째 줄 있음 · NaN 감시 0
#     3. 연습이 실제로 일어남: 900~999번째의 Metrics/base_velocity/limp_steps · pose_steps · rewind_n 의 평균이 모두 0 보다 큼
#     4. 지형 단계: 999번째 ≥ 1.0 이고 500번째보다 높음
#     5. 몸통 닿음으로 끝난 판 (Episode_Termination/base_contact) 900~999번째 평균 ≤ 0.09 (99Eok5a 의 같은 때 약 0.045 의 두 배)
#   적기만: 견줄 로그의 같은 값 · Mean reward · snap_n.
#   다섯 다 지나면 로그 옆에 practice_probe_ok.txt 를 쓰고, 못 지나면 지움 (chain99 가 그 파일로 본 판을 엶).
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
    m = re.search(re.escape(key) + r":\s*(-?[\d.eE+-]+|nan|inf)", b)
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
    lines = {k: (re.search(p, L) is not None) for k, p in [
        ("머리", r"\[연습 99\] GuideScratchAEdgeAllPracticeVelocityCommand"),
        ("준비 (꺼진 장치 없음)", r"\[연습 99\] 준비 .*꺼진 장치 없음"),
        ("다리 힘 빼기 첫 시작", r"\[연습 99\] 다리 힘 빼기 첫 시작"),
        ("자세 넣기 첫 적용", r"\[연습 99\] 자세 넣기 첫 적용"),
        ("걸친 자세 첫 적어 둠", r"\[연습 99\] 걸친 자세 첫 적어 둠"),
        ("되감기 첫 적용", r"\[연습 99\] 되감기 첫 적용")]}
    off = len(re.findall(r"\[연습 99\] ✖", L))
    c1 = all(lines.values()) and off == 0
    ok &= c1
    print(f"1. 줄 {mark(c1)} — " + " · ".join(f"{k} {mark(v)}" for k, v in lines.items()) + f" · [연습 99] ✖ {off}")
    for m in re.finditer(r"\[연습 99\] (준비|다리 힘 빼기 첫|자세 넣기 첫|걸친 자세 첫|되감기 첫)[^\n]*", L):
        print("     " + m.group(0)[:200])
    nan = len(re.findall(r"\[NaN 감시 #", L))
    last = max(bl) if bl else -1
    c2 = (999 in bl) and nan == 0
    ok &= c2
    print(f"2. 끝까지 {mark(c2)} — 마지막 {last}번째 · NaN 감시 {nan}")
    ms = {k: mean_over(bl, f"Metrics/base_velocity/{k}", 900, 999) for k in ("limp_steps", "pose_steps", "rewind_n", "snap_n")}
    c3 = all(ms[k] > 0 for k in ("limp_steps", "pose_steps", "rewind_n"))
    ok &= c3
    print(f"3. 연습이 일어남 {mark(c3)} — 900~999번째 판 평균: 다리 힘 빼기 걸음 {ms['limp_steps']:.2f} · 자세 넣기 걸음 {ms['pose_steps']:.2f} · "
          f"되감기 {ms['rewind_n']:.3f} · (적기만) 적어 둔 걸음 {ms['snap_n']:.2f}")
    t5, t9 = (val(bl[i], "Curriculum/terrain_levels") if i in bl else float("nan") for i in (500, 999))
    c4 = t9 >= 1.0 and t9 > t5
    ok &= c4
    print(f"4. 지형 단계 {mark(c4)} — 500번째 {t5:.3f} · 999번째 {t9:.3f}")
    bc = mean_over(bl, "Episode_Termination/base_contact", 900, 999)
    c5 = bc <= 0.09
    ok &= c5
    print(f"5. 몸통 닿음으로 끝난 판 {mark(c5)} — 900~999번째 평균 {bc:.4f} (≤ 0.09)")
    print(f"   (적기만) Mean reward 999번째 {val(bl.get(999, ''), 'Mean reward'):.2f} · 판 길이 {val(bl.get(999, ''), 'Mean episode length'):.1f}")
    if len(sys.argv) > 2:
        _, b2 = blocks(sys.argv[2])
        print(f"   (견줌 · {sys.argv[2].split(chr(92))[-1]}) 지형 단계 500 · 999번째 {val(b2.get(500, ''), 'Curriculum/terrain_levels'):.3f} · "
              f"{val(b2.get(999, ''), 'Curriculum/terrain_levels'):.3f} · 몸통 닿음 900~999 평균 {mean_over(b2, 'Episode_Termination/base_contact', 900, 999):.4f} · "
              f"Mean reward 999번째 {val(b2.get(999, ''), 'Mean reward'):.2f}")
    print("→ " + ("다섯 다 지남 — 본 판으로 갑니다" if ok else "못 지난 것이 있음 — 본 판 전에 멈춥니다 (위 ✖ 를 붙여 주세요)"))
    import os
    flag = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "practice_probe_ok.txt")    # chain99.ps1 -Set KP 가 이 파일로 본 판을 엶 (python.bat 의 종료 코드를 믿지 않음)
    if ok:
        open(flag, "w", encoding="utf-8").write("ok\n")
    elif os.path.exists(flag):
        os.remove(flag)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
