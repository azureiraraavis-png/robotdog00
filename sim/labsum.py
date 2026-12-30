# labsum.py — 99-121: 학습 세상 재기 (labeval_*.log) 를 한 표로 (읽기만)
#   쓰는 법:  python labsum.py D:\workspace_raraavis\robotdog00\sim
#   줄마다 정책 · 칸마다 변형 (없음 = 99-120 의 학습 그대로) · 값 = "0.8 m 넘게 오른 판" 의 몫 (모두) · 괄호 = 꺾인 계단 오르기
#   99-123:  python labsum.py D:\workspace_raraavis\robotdog00\sim pairs
#     → 둘씩 짝 표 · 값 = 피라미드 셋을 합친 몫 (판 수로 무게) · 괄호 = 꺾인 계단 오르기 · 읽기는 피라미드 값으로 (README 99-123)
import os
import re
import sys

d = sys.argv[1]
mode = sys.argv[2] if len(sys.argv) > 2 else ""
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


if mode == "pairs":
    vars2 = [("", "학습 그대로"), ("_rigcmd2", "rig 명령2"), ("_nonoise", "잡음 끔"), ("_implicit", "엔진 PD"),
             ("_rigcmd2_implicit", "명령2+PD"), ("_rigcmd2_nonoise", "명령2+잡음"), ("_nonoise_implicit", "잡음+PD"),
             ("_rigcmd2_nonoise_implicit", "셋 모두2")]

    def read2(p):
        if not os.path.exists(p):
            return None
        t = open(p, encoding="utf-8", errors="replace").read()
        if "[실험실 재기 99-119] 끝" not in t:
            return "✖"
        n_up = n_all = 0
        for m in re.finditer(r"\] (pyramid\S+) · 판 (\d+) · [\d.]+ m 넘게 오른 판 (\d+) %", t):
            k = int(m.group(2))
            n_all += k
            n_up += k * int(m.group(3)) / 100.0
        b = re.search(r"\] switch_up · 판 \d+ · [\d.]+ m 넘게 오른 판 (\d+) %", t)
        return f"{100 * n_up / n_all:.0f} ({b.group(1)})" if n_all and b else "?"

    print("   정책 (rig 에서) · " + " · ".join(n for _, n in vars2) + "   — 값 = 0.8 m 넘게 오른 판 % (피라미드 셋 합) · 괄호 = 꺾인 계단 오르기")
    rows = {}
    for p, rg in pols:
        vals = [read2(os.path.join(d, f"labeval_{p}{v}.log")) or "—" for v, _ in vars2]
        rows[p] = vals
        print(f"   {p} ({rg}) · " + " · ".join(vals))
    print("   읽기 (99-123 · 피라미드 값): 못 오른 셋이 모두 오른 셋의 가장 낮은 것보다 20 %p 넘게 낮으면 → 까닭 후보")
    for j, (v, n) in enumerate(vars2):
        try:
            good = [int(rows[p][j].split()[0]) for p, rg in pols if rg == "오름"]
            bad = [int(rows[p][j].split()[0]) for p, rg in pols if rg != "오름"]
        except Exception:
            print(f"     {n}: 값이 모자람")
            continue
        gap = min(good) - max(bad)
        print(f"     {n}: 오른 셋 가장 낮은 {min(good)} · 못 오른 셋 가장 높은 {max(bad)} · 차 {gap:+d} %p → " + ("가름 ✔ (까닭 후보)" if gap > 20 else ("안쪽 (설명 못 함)" if gap <= 10 else "그 사이 (가르지 못함)")))
    print("   맞춤 살피기 (99-123): 피라미드 값 rig 명령2 ↔ 옛 rig 명령 · 셋 모두2 ↔ 옛 셋 모두 (돌기 고침은 피라미드와 무관 → 5 %p 안쪽이어야)")
    for p, rg in pols:
        out = []
        for new, old_ in (("_rigcmd2", "_rigcmd"), ("_rigcmd2_nonoise_implicit", "_rigcmd_nonoise_implicit")):
            a = read2(os.path.join(d, f"labeval_{p}{new}.log"))
            b = read2(os.path.join(d, f"labeval_{p}{old_}.log"))
            try:
                ea, eb = int(a.split()[0]), int(b.split()[0])
                out.append(f"{eb}→{ea} ({ea - eb:+d}{'' if abs(ea - eb) <= 5 else ' ✖'})")
            except Exception:
                out.append("—")
        print(f"     {p}: rig 명령 {out[0]} · 셋 모두 {out[1]}")
    print("   돌기 고침 살피기 (99-123): 꺾인 계단 몫 rig 명령2 − 옛 rig 명령 (20 %p 넘게 오르면 고침이 듦)")
    for p, rg in pols:
        a = read2(os.path.join(d, f"labeval_{p}_rigcmd2.log"))
        b = read2(os.path.join(d, f"labeval_{p}_rigcmd.log"))
        try:
            sa, sb = int(a.split("(")[1].rstrip(")")), int(b.split("(")[1].rstrip(")"))
            print(f"     {p}: {sb} → {sa} ({sa - sb:+d}{' ✔' if sa - sb > 20 else ' ✖'})")
        except Exception:
            print(f"     {p}: —")
    sys.exit(0)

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
