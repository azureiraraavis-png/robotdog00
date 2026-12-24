# switch_terrain.py — robotdog00 · 꺾인 계단 (참에서 180도 도는 계단) 학습 지형 (2026-10-29, README 83-1)
#
#  flat_env_cfg.py 의 SWITCH_STAIRS = True 일 때 지형 조각 "switch_up" · "switch_down" 으로 씁니다
#  (cfg 에는 "모듈:함수" 글자로만 적음 — 이 파일은 지형을 만들 때 (시뮬레이터가 뜬 뒤) 불러옵니다 · 77-2 와 같은 까닭).
#  numpy · trimesh 만 씁니다 (pxr 를 안 부름).
#
#  모양 (한 조각 8 × 8 m · rig 의 v2 무대를 본뜸 · 79-2):
#      x →   [바닥참 floor_depth] [단 num_steps × step_width] [가운데 참 landing_depth]
#      y ↑   A 쪽 단 (폭 flight_width) · 칸막이 (gap) · B 쪽 단 (폭 flight_width)
#      A 쪽: 바닥참 높이 0 → 단을 +x 로 오름 → 가운데 참 (높이 N·r · A · B 를 다 덮음)
#      B 쪽: 가운데 참에서 −x 로 오름 → 위 바닥참 (높이 2N·r)
#      둘레와 칸막이는 벽 (가장 높은 바닥 + wall_height) · 계단실 밖은 벽 높이까지 막힌 덩어리.
#      위아래 층이 겹치지 않습니다 (한 조각 = 한 층 높이) — 위에서 쏘는 높이 스캔이 머리 위 층에 맞지 않게.
#  start = "bottom" (switch_up): A 쪽 바닥참 가운데에 놓임 → 오르기
#  start = "top"    (switch_down): B 쪽 위 바닥참 가운데에 놓임 → 내려가기
#  rig 와 다른 점 (적어 둠): 가운데 참의 깎은 모서리 없음 · 문 · 사람 없음 · 1층 들머리 없음 · 한 조각에 한 층.
import numpy as np
import trimesh


def switch_layout(cfg):
    """조각 안의 치수 (조각 왼쪽 아래 모서리 = (0, 0))."""
    W, G, N, t = cfg.flight_width, cfg.gap, int(cfg.num_steps), cfg.step_width
    L = cfg.floor_depth + N * t + cfg.landing_depth
    x0 = 0.5 * (cfg.size[0] - L)
    y0 = 0.5 * (cfg.size[1] - (2 * W + G))
    xa = x0 + cfg.floor_depth           # 단 시작
    xm = xa + N * t                     # 가운데 참 시작
    x1 = xm + cfg.landing_depth         # 가운데 참 끝 (뒤 벽)
    yA0, yA1 = y0, y0 + W
    yB0, yB1 = yA1 + G, yA1 + G + W
    return dict(x0=x0, xa=xa, xm=xm, x1=x1, yA0=yA0, yA1=yA1, yB0=yB0, yB1=yB1, N=N, t=t, W=W, G=G)


def _box(x0, x1, y0, y1, z0, z1):
    return trimesh.creation.box(
        (x1 - x0, y1 - y0, z1 - z0),
        trimesh.transformations.translation_matrix((0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))))


def switch_stairs_terrain(difficulty: float, cfg):
    r = cfg.step_height_range[0] + difficulty * (cfg.step_height_range[1] - cfg.step_height_range[0])
    g = switch_layout(cfg)
    N, t = g["N"], g["t"]
    top = 2 * N * r
    wall = top + cfg.wall_height
    zb = -0.5                                                     # 덩어리의 밑 (바닥 아래로 묻음)
    sx, sy = cfg.size
    m = []
    # A 쪽: 바닥참 (0) · 단 (오름)
    m.append(_box(g["x0"], g["xa"], g["yA0"], g["yA1"], zb, 0.0))
    for k in range(1, N + 1):
        m.append(_box(g["xa"] + (k - 1) * t, g["xa"] + k * t, g["yA0"], g["yA1"], zb, k * r))
    # 가운데 참 (A · 칸막이 · B 를 다 덮음)
    m.append(_box(g["xm"], g["x1"], g["yA0"], g["yB1"], zb, N * r))
    # B 쪽: 가운데 참에서 −x 로 오르는 단 · 위 바닥참
    for k in range(1, N + 1):
        m.append(_box(g["xm"] - k * t, g["xm"] - (k - 1) * t, g["yB0"], g["yB1"], zb, N * r + k * r))
    m.append(_box(g["x0"], g["xa"], g["yB0"], g["yB1"], zb, top))
    # 칸막이 (단 사이 · 바닥참에서 가운데 참 앞까지)
    m.append(_box(g["x0"], g["xm"], g["yA1"], g["yB0"], zb, wall))
    # 계단실 밖은 벽 높이까지 막음 (네 덩어리)
    m.append(_box(0.0, sx, 0.0, g["yA0"], zb, wall))
    m.append(_box(0.0, sx, g["yB1"], sy, zb, wall))
    m.append(_box(0.0, g["x0"], g["yA0"], g["yB1"], zb, wall))
    m.append(_box(g["x1"], sx, g["yA0"], g["yB1"], zb, wall))
    # 99-1: 사람 높이 기둥 — 단마다 pillar_p 의 확률로 하나 · 칸막이 쪽 (안쪽) 에 붙여 세움 (85-6: 사람은 안쪽으로 비킴)
    #   기둥은 어깨 폭 pillar_w × 디딤 하나 깊이 pillar_d × 키 pillar_h. 단의 3~N−2 번째 칸 위. 바깥쪽으로 1.25 − pillar_w 가 남음.
    if getattr(cfg, "pillar_p", 0.0) > 0.0:
        pw, pd, ph = cfg.pillar_w, min(cfg.pillar_d, t), cfg.pillar_h
        for side in ("A", "B"):
            if np.random.rand() >= cfg.pillar_p:
                continue
            k = int(np.random.randint(3, N - 1))                 # 3 .. N−2
            if side == "A":                                      # A 쪽 단: +x 로 오름 · 안쪽 = yA1 쪽
                x0p = g["xa"] + (k - 1) * t
                m.append(_box(x0p, x0p + pd, g["yA1"] - pw, g["yA1"], k * r, k * r + ph))
            else:                                                # B 쪽 단: −x 로 오름 · 안쪽 = yB0 쪽
                x1p = g["xm"] - (k - 1) * t
                m.append(_box(x1p - pd, x1p, g["yB0"], g["yB0"] + pw, N * r + k * r, N * r + k * r + ph))
    xc = 0.5 * (g["x0"] + g["xa"])
    if cfg.start == "top":
        origin = np.array([xc, 0.5 * (g["yB0"] + g["yB1"]), top])
    else:
        origin = np.array([xc, 0.5 * (g["yA0"] + g["yA1"]), 0.0])
    return m, origin


def switch_offsets(cfg):
    """놓인 자리 (origin) 에서 본 길의 치수 — 명령 클래스 · 커리큘럼이 씁니다 (guide_mix_command.py).
    u = x − 놓인 x · 가운데 참의 가운데 u_mid · 단 끝 (참 시작) u_land · 건너편 단의 줄은 놓인 y + dy."""
    g = switch_layout(cfg)
    xc = 0.5 * (g["x0"] + g["xa"])
    u_land = g["xm"] - xc
    u_mid = 0.5 * (g["xm"] + g["x1"]) - xc
    dy = (0.5 * (g["yB0"] + g["yB1"]) - 0.5 * (g["yA0"] + g["yA1"]))
    return dict(u_land=u_land, u_mid=u_mid, dy=(dy if cfg.start != "top" else -dy), lane_half=0.5 * g["W"])


# ─────────────────────────────────────────────────────────────
#  99-114: rig 에는 있고 학습 지형에는 없던 두 꼴 (99-113) — 아직 학습에 안 씀 · 미리 보기 (sim/terrain_preview.py) 로만
#
#  ① switch2_stairs_terrain — "층 계단참에서 다음 층으로"
#      rig 는 층을 위로 쌓지만 학습에서는 높이 스캔 때문에 쌓지 않음 (위 첫머리) → 줄을 셋으로 펼침:
#        A 쪽 단 (+x 오름) → 가운데 참 1 (A · B) → B 쪽 단 (−x 오름) → **층 계단참 (B · C · 깊이 floor_depth)**
#        → C 쪽 단 (+x 오름) → 가운데 참 2 (C · 맨 위)
#      층 계단참에서 개가 겪는 꼴 (단 끝 → 참 → 180° 돌아 다음 단 들머리) 은 rig 와 같음. 다른 점: rig 는 왼쪽으로 돌고
#      여기는 오른쪽으로 돎 (C 가 B 바깥에 있음) — 학습의 좌우 대칭 (99-13) 이 거울 경험을 더하므로 둘 다 배움.
#      start = "bottom": **가운데 참 1 의 A 쪽 가운데** (오르기 · 99-115: 길이 길어 20초 판 안에 층 계단참을 지나게 A 단은 건너뜀)
#              · "top": 가운데 참 2 가운데 (내려가기).
#
#  ② lobby_stairs_terrain — "1층 들머리" (rig --sb-entry 와 같은 치수 · README 79)
#      1층 바닥 (+y 쪽) → 돌단 entry_steps 오름 (−y 로 · 디딤 entry_run) → 작은 참 (x entry_x × y entry_y)
#      → 왼쪽 90° 돌아 A 쪽 단 (+x) → 가운데 참 (A · B 폭 · 맨 위). B 쪽 단은 없음 (rig 에서는 B 의 위 참이
#      들머리 위에 쌓이므로) · B 줄의 단 자리는 막힌 덩어리.
#      start = "bottom": 1층 바닥 가운데 (오르기) · "top": 가운데 참 가운데 (내려가기).
# ─────────────────────────────────────────────────────────────
def _outer_walls(m, x0, x1, y0, y1, zb, wall, sx, sy):
    """계단실 (x0..x1 · y0..y1) 밖을 벽 높이까지 막는 네 덩어리."""
    m.append(_box(0.0, sx, 0.0, y0, zb, wall))
    m.append(_box(0.0, sx, y1, sy, zb, wall))
    m.append(_box(0.0, x0, y0, y1, zb, wall))
    m.append(_box(x1, sx, y0, y1, zb, wall))


def switch2_layout(cfg):
    W, G, N, t = cfg.flight_width, cfg.gap, int(cfg.num_steps), cfg.step_width
    L = cfg.floor_depth + N * t + cfg.landing_depth
    x0 = 0.5 * (cfg.size[0] - L)
    y0 = 0.5 * (cfg.size[1] - (3 * W + 2 * G))
    xa = x0 + cfg.floor_depth
    xm = xa + N * t
    x1 = xm + cfg.landing_depth
    yA0 = y0
    yB0 = yA0 + W + G
    yC0 = yB0 + W + G
    return dict(x0=x0, xa=xa, xm=xm, x1=x1, yA0=yA0, yA1=yA0 + W, yB0=yB0, yB1=yB0 + W, yC0=yC0, yC1=yC0 + W, N=N, t=t, W=W, G=G)


def switch2_stairs_terrain(difficulty: float, cfg):
    r = cfg.step_height_range[0] + difficulty * (cfg.step_height_range[1] - cfg.step_height_range[0])
    g = switch2_layout(cfg)
    N, t = g["N"], g["t"]
    top = 3 * N * r
    wall = top + cfg.wall_height
    zb = -0.5
    sx, sy = cfg.size
    m = []
    m.append(_box(g["x0"], g["xa"], g["yA0"], g["yA1"], zb, 0.0))                       # A 바닥참
    for k in range(1, N + 1):                                                         # A 쪽 단 (+x)
        m.append(_box(g["xa"] + (k - 1) * t, g["xa"] + k * t, g["yA0"], g["yA1"], zb, k * r))
    m.append(_box(g["xm"], g["x1"], g["yA0"], g["yB1"], zb, N * r))                    # 가운데 참 1 (A · B)
    for k in range(1, N + 1):                                                         # B 쪽 단 (−x)
        m.append(_box(g["xm"] - k * t, g["xm"] - (k - 1) * t, g["yB0"], g["yB1"], zb, N * r + k * r))
    m.append(_box(g["x0"], g["xa"], g["yB0"], g["yC1"], zb, 2 * N * r))                # 층 계단참 (B · C)
    for k in range(1, N + 1):                                                         # C 쪽 단 (+x)
        m.append(_box(g["xa"] + (k - 1) * t, g["xa"] + k * t, g["yC0"], g["yC1"], zb, 2 * N * r + k * r))
    m.append(_box(g["xm"], g["x1"], g["yC0"], g["yC1"], zb, top))                      # 가운데 참 2 (C · 맨 위)
    m.append(_box(g["x0"], g["xm"], g["yA1"], g["yB0"], zb, wall))                     # 칸막이 A | B (바닥참 · 단)
    m.append(_box(g["xa"], g["x1"], g["yB1"], g["yC0"], zb, wall))                     # 칸막이 B | C (단 · 두 가운데 참 사이)
    _outer_walls(m, g["x0"], g["x1"], g["yA0"], g["yC1"], zb, wall, sx, sy)
    if cfg.start == "top":
        origin = np.array([0.5 * (g["xm"] + g["x1"]), 0.5 * (g["yC0"] + g["yC1"]), top])
    else:
        origin = np.array([0.5 * (g["xm"] + g["x1"]), 0.5 * (g["yA0"] + g["yA1"]), N * r])
    return m, origin


def lobby_layout(cfg):
    W, G, N, t = cfg.flight_width, cfg.gap, int(cfg.num_steps), cfg.step_width
    L = cfg.floor_depth + N * t + cfg.landing_depth
    x0 = 0.5 * (cfg.size[0] - L)
    xa = x0 + cfg.floor_depth
    xm = xa + N * t
    x1 = xm + cfg.landing_depth
    NE = max(2, int(cfg.entry_steps))
    ue, ex, ey, ef = cfg.entry_run, cfg.entry_x, cfg.entry_y, cfg.entry_floor
    span = ey + (NE - 1) * ue + ef                                                  # 작은 참 앞 끝 → 1층 바닥 끝 (y)
    y0 = 0.5 * (cfg.size[1] - max(2 * W + G, span))
    yA0 = y0
    yB0 = yA0 + W + G
    ex0, ex1 = xa - ex, xa
    ey0 = yA0 + ey                                                                  # 작은 참의 돌단 쪽 끝
    ey1 = ey0 + (NE - 1) * ue                                                       # 돌단 맨 아래 끝 (1층 바닥 시작)
    ey2 = ey1 + ef                                                                  # 1층 바닥 끝
    return dict(x0=x0, xa=xa, xm=xm, x1=x1, yA0=yA0, yA1=yA0 + W, yB0=yB0, yB1=yB0 + W, N=N, t=t, W=W, G=G,
                NE=NE, ue=ue, ex0=ex0, ex1=ex1, ey0=ey0, ey1=ey1, ey2=ey2)


def lobby_stairs_terrain(difficulty: float, cfg):
    r = cfg.step_height_range[0] + difficulty * (cfg.step_height_range[1] - cfg.step_height_range[0])
    g = lobby_layout(cfg)
    N, t, NE, ue = g["N"], g["t"], g["NE"], g["ue"]
    Z0 = NE * r                                                                     # 작은 참 높이 (돌단 NE 오름)
    top = Z0 + N * r
    wall = top + cfg.wall_height
    zb = -0.5
    sx, sy = cfg.size
    ymax = max(g["yB1"], g["ey2"])
    m = []
    m.append(_box(g["ex0"], g["ex1"], g["yA0"], g["ey0"], zb, Z0))                    # 작은 참
    for i in range(NE - 1):                                                         # 돌단 (i = 0 이 맨 아래 · +y 끝)
        m.append(_box(g["ex0"], g["ex1"], g["ey0"] + (NE - 2 - i) * ue, g["ey0"] + (NE - 1 - i) * ue, zb, (i + 1) * r))
    m.append(_box(g["ex0"], g["ex1"], g["ey1"], g["ey2"], zb, 0.0))                   # 1층 바닥
    for k in range(1, N + 1):                                                         # A 쪽 단 (+x)
        m.append(_box(g["xa"] + (k - 1) * t, g["xa"] + k * t, g["yA0"], g["yA1"], zb, Z0 + k * r))
    m.append(_box(g["xm"], g["x1"], g["yA0"], g["yB1"], zb, top))                      # 가운데 참 (A · B 폭 · 맨 위)
    m.append(_box(g["xa"], g["xm"], g["yA1"], ymax, zb, wall))                         # A 단 옆 (칸막이 + B 줄 단 자리) 막음
    m.append(_box(g["x0"], g["ex0"], g["yA0"], ymax, zb, wall))                        # 작은 참 · 돌단 뒤 벽
    if ymax > g["yB1"]:
        m.append(_box(g["xm"], g["x1"], g["yB1"], ymax, zb, wall))                     # 가운데 참 옆 남는 곳
    _outer_walls(m, g["x0"], g["x1"], g["yA0"], ymax, zb, wall, sx, sy)
    if cfg.start == "top":
        origin = np.array([0.5 * (g["xm"] + g["x1"]), 0.5 * (g["yA0"] + g["yB1"]), top])
    else:
        origin = np.array([0.5 * (g["ex0"] + g["ex1"]), 0.5 * (g["ey1"] + g["ey2"]), 0.0])
    return m, origin


# ─────────────────────────────────────────────────────────────
#  99-115: 새 두 조각의 길 (놓인 자리에서 본 꺾는 점들 · 명령 클래스의 길잡이 · 커리큘럼이 씀 · guide_mix_command.py)
#  돌려줌: dict(pts = [(u, v), ...] 놓인 자리 기준 · promote = 승급에 필요한 길 따라 간 거리 m · key = 그 거리의 뜻)
#  승급 거리는 "겨냥한 꺾는 곳을 지나 다음 줄에 들어섬" 으로 잡음 (옛 꺾인 계단 5.0 m = 가운데 참을 건너 건너편 단 들머리와 같은 뜻).
# ─────────────────────────────────────────────────────────────
def _poly_len(pts, upto):
    return float(sum(np.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(upto)))


def switch2_path(cfg):
    g = switch2_layout(cfg)
    xf = 0.5 * (g["x0"] + g["xa"])                      # 층 계단참 가운데 x
    xl = 0.5 * (g["xm"] + g["x1"])                      # 가운데 참 가운데 x
    yA, yB, yC = (0.5 * (g["yA0"] + g["yA1"]), 0.5 * (g["yB0"] + g["yB1"]), 0.5 * (g["yC0"] + g["yC1"]))
    if cfg.start == "top":
        w = [(xl, yC), (xf, yC), (xf, yB), (xl, yB)]         # 가운데 참 2 → C 단 내려감 → 층 계단참 → B 단 내려감 → 가운데 참 1
        o = (xl, yC)
        key_seg = 2                                        # 층 계단참을 건너 B 단 들머리
    else:
        w = [(xl, yA), (xl, yB), (xf, yB), (xf, yC), (xl, yC)]   # 가운데 참 1 (A 쪽) → B 쪽 → B 단 오름 → 층 계단참 → C 단 오름 → 가운데 참 2
        o = (xl, yA)
        key_seg = 3                                        # 층 계단참을 건너 C 단 들머리
    pts = [(x - o[0], y - o[1]) for (x, y) in w]
    return dict(pts=pts, promote=_poly_len(pts, key_seg), key="층 계단참을 건너 다음 단 들머리")


def lobby_path(cfg):
    g = lobby_layout(cfg)
    ex = 0.5 * (g["ex0"] + g["ex1"])                     # 돌단 · 작은 참 가운데 x
    yA = 0.5 * (g["yA0"] + g["yA1"])                     # A 단 가운데 줄
    yF = 0.5 * (g["ey1"] + g["ey2"])                     # 1층 바닥 가운데 y
    xl = 0.5 * (g["xm"] + g["x1"])                      # 가운데 참 가운데 x
    yL = 0.5 * (g["yA0"] + g["yB1"])                     # 가운데 참 가운데 y
    if cfg.start == "top":
        w = [(xl, yL), (xl, yA), (ex, yA), (ex, yF)]          # 가운데 참 → A 단 내려감 → 작은 참에서 90° → 돌단 내려감 → 1층 바닥
        o = (xl, yL)
        key_seg = 2                                        # 작은 참에서 돌아 돌단 들머리
    else:
        w = [(ex, yF), (ex, yA), (xl, yA)]                    # 1층 바닥 → 돌단 오름 → 작은 참에서 90° → A 단 오름 → 가운데 참
        o = (ex, yF)
        key_seg = 1                                        # 작은 참에서 돌아 A 단 들머리
    pts = [(x - o[0], y - o[1]) for (x, y) in w]
    return dict(pts=pts, promote=_poly_len(pts, key_seg) + 0.5, key="작은 참에서 돌아 다음 단 들머리 (+0.5 m)")


def path_of(cfg):
    """새 조각 cfg → 길 (아니면 None)."""
    fn = getattr(cfg, "function", "")
    nm = fn if isinstance(fn, str) else getattr(fn, "__name__", "")       # 글자 ("모듈:함수") 이든 이미 불러온 함수이든
    cls = type(cfg).__name__
    if nm.endswith("switch2_stairs_terrain") or cls == "Switch2StairsTerrainCfg":
        return switch2_path(cfg)
    if nm.endswith("lobby_stairs_terrain") or cls == "LobbyStairsTerrainCfg":
        return lobby_path(cfg)
    return None
