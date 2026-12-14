# bodysum.py — 99-101: runs.tsv 의 sb_body (sim_go2.py --body-contacts) 를 꼬리표마다 모음 (읽기만).
#   쓰는 법:  python bodysum.py runs.tsv 꼬리표 꼬리표2 ...        (예: 99Eok5af 99Eok5an)
#   sb_body = 몸통 닿음 (|F| > 5 N) 합 초 / 이어서 가장 길게 초 : 가장 큰 N @ 처음 초 | 힙 · 허벅지 닿음 합 초
#   꼬리표마다: 판수 · 몸통이 닿은 판 (합 > 0.1초) · 이어서 1초 넘게 닿은 판 · 그 판들 (오르내리기 · 출발 자리 또는 씨앗 · 판정 · 몸통 닿음).
import csv
import sys


def parse(v):
    try:
        a, b = v.split("|")
        on, rest = a.split("/")
        lg, rest = rest.split(":")
        mx, first = rest.split("@")
        return float(on), float(lg), float(mx), (None if first == "-" else float(first)), float(b)
    except Exception:
        return None


def main():
    tsv = sys.argv[1]
    rows = list(csv.DictReader(open(tsv, encoding="utf-8-sig"), delimiter="\t"))
    print("   꼬리표  판수 (sb_body 있음) · 몸통 닿은 판 (합 > 0.1초) · 이어서 1초 넘게 닿은 판 · 힙 · 허벅지 닿은 판 (합 > 0.1초)")
    for tag in sys.argv[2:]:
        rr = [r for r in rows if r.get("tag") == tag]
        got = [(r, parse(r.get("sb_body", "") or "")) for r in rr]
        got = [(r, p) for r, p in got if p is not None]
        if not got:
            print(f"   {tag:10s} 판 없음 (또는 sb_body 빈칸) · 줄 {len(rr)}")
            continue
        touch = [(r, p) for r, p in got if p[0] > 0.1]
        long_ = [(r, p) for r, p in got if p[1] > 1.0]
        leg = [(r, p) for r, p in got if p[4] > 0.1]
        print(f"   {tag:10s} {len(got)}판 · {len(touch)} · {len(long_)} · {len(leg)}")
        for r, p in long_:
            where = (r.get("sb_events", "").split(" ")[0] if r.get("mode", "").startswith("sb-") and r.get("sb_events", "").startswith("s") else f"at{r.get('at', '')}")
            print(f"      {r.get('mode', '')} {where} · {r.get('verdict', '')} · 몸통 합 {p[0]:.1f}초 · 이어서 {p[1]:.1f}초 · 가장 큰 {p[2]:.0f} N · 처음 {p[3]}초 · 힙 · 허벅지 {p[4]:.1f}초")


if __name__ == "__main__":
    main()
