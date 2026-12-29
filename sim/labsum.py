# labsum.py — 99-121: 학습 세상 재기 (labeval_*.log) 를 한 표로 (읽기만)
#   쓰는 법:  python labsum.py D:\workspace_raraavis\robotdog00\sim
#   줄마다 정책 · 칸마다 변형 (없음 = 99-120 의 학습 그대로) · 값 = "0.8 m 넘게 오른 판" 의 몫 (모두) · 괄호 = 꺾인 계단 오르기
import os
import re
import sys

d = sys.argv[1]
pols = [("99Eok5c", "오름"), ("99Eokk5c", "오름"), ("99Eoks5a", "오름"), ("99Eoks5b", "못 오름"), ("99Eokt5b", "못 오름"), ("99Eokt5c", "못 오름")]
vars_ = [("", "학습 그대로"), ("_rigcmd", "rig 명령"), ("_nonoise", "잡음 끔"), ("_implicit", "엔진 PD"), ("_rigcmd_nonoise_implicit", "셋 모두")]


def read(p):
    if not os.path.exists(p):
        return None
    t = open(p, encoding="utf-8", errors="replace").read()
    if "[실험실 재기 99-119] 끝" not in t:
        return "✖"
    a = re.search(r"\] 모두 · 판 \d+ · [\d.]+ m 넘게 오른 판 (\d+) %", t)
    b = re.search(r"\] switch_up · 판 \d+ · [\d.]+ m 넘게 오른 판 (\d+) %", t)
    return f"{a.group(1)} ({b.group(1)})" if a and b else "?"


print("   정책 (rig 에서) · " + " · ".join(n for _, n in vars_) + "   — 값 = 0.8 m 넘게 오른 판 % (모두) · 괄호 = 꺾인 계단 오르기")
rows = {}
for p, rg in pols:
    vals = [read(os.path.join(d, f"labeval_{p}{v}.log")) or "—" for v, _ in vars_]
    rows[p] = vals
    print(f"   {p} ({rg}) · " + " · ".join(vals))
print("   읽기 (99-121): 변형마다 못 오른 셋이 모두 오른 셋의 가장 낮은 것보다 20 %p 넘게 낮으면 → 그 차이가 rig 무너짐의 까닭 후보")
for j, (v, n) in enumerate(vars_):
    try:
        good = [int(rows[p][j].split()[0]) for p, rg in pols if rg == "오름"]
        bad = [int(rows[p][j].split()[0]) for p, rg in pols if rg != "오름"]
    except Exception:
        print(f"     {n}: 값이 모자람")
        continue
    gap = min(good) - max(bad)
    print(f"     {n}: 오른 셋 가장 낮은 {min(good)} · 못 오른 셋 가장 높은 {max(bad)} · 차 {gap:+d} %p → " + ("가름 ✔ (까닭 후보)" if gap > 20 else ("안쪽 (설명 못 함)" if gap <= 10 else "그 사이 (가르지 못함)")))
