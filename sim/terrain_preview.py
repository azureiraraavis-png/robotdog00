# terrain_preview.py — 99-114: 새 학습 지형 두 조각을 창으로 보기 (학습 없음 · 로봇 없음 · 물리 없음)
#   돌리는 법:  C:\isaacsim\python.bat D:\workspace_raraavis\robotdog00\sim\terrain_preview.py
#     --rise 0.10,0.16,0.20   보여 줄 단 높이 (m · 쉼표로 · 기본 셋)
#   보이는 것 (한 줄에 한 꼴 · 왼쪽부터 단이 높아짐):
#     앞줄 (y 0)  : switch2 — 층 계단참에서 다음 층으로 (A 단 → 가운데 참 1 → B 단 → 층 계단참 → C 단 → 가운데 참 2)
#     뒷줄 (y 10) : lobby   — 1층 들머리 (1층 바닥 → 돌단 4오름 → 작은 참 → 왼쪽 90° → A 단 → 가운데 참)
#     빨간 상자 = Go2 크기 (0.70 × 0.31 × 0.40 m) · 오르기 출발 자리에 놓음 · 파란 상자 = 내려가기 출발 자리
#   지형 모양은 isaaclab_edits/go2/switch_terrain.py 의 함수를 그대로 부름 (학습에 넣을 때 쓸 것과 같은 코드).
#   창을 닫으면 끝납니다. 닫힐 때 멈춰 있으면 이 창에서 Ctrl+C.
#   ※ 로봇(실기체)과는 아무 상관 없습니다.
import argparse
import importlib.util
import os
import types

ap = argparse.ArgumentParser()
ap.add_argument("--rise", default="0.10,0.16,0.20")
args = ap.parse_args()
rises = [float(v) for v in args.rise.split(",") if v.strip()]

from isaacsim import SimulationApp

simulation_app = SimulationApp({"headless": False})

import numpy as np
import omni.usd
from pxr import Gf, Sdf, UsdGeom, UsdLux, Vt

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(os.path.dirname(here), "isaaclab_edits", "go2", "switch_terrain.py")
spec = importlib.util.spec_from_file_location("switch_terrain_preview", src)
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)
print(f"[지형 미리 보기] {src} 를 불러옴 · switch2 {'있음' if hasattr(st, 'switch2_stairs_terrain') else '✖ 없음'} · lobby {'있음' if hasattr(st, 'lobby_stairs_terrain') else '✖ 없음'}", flush=True)

H_RANGE = (0.03, 0.23)                      # 학습의 SCRATCH99_H 와 같음 (단계 0 → 9)


def make_cfg(start):
    return types.SimpleNamespace(size=(8.0, 8.0), step_height_range=H_RANGE, step_width=0.24, num_steps=10,
                                 flight_width=1.25, gap=0.40, floor_depth=1.30, landing_depth=1.30, wall_height=1.0,
                                 start=start, entry_steps=4, entry_run=0.28, entry_x=1.20, entry_y=1.60, entry_floor=1.50)


stage = omni.usd.get_context().get_stage()
UsdGeom.Xform.Define(stage, Sdf.Path("/World"))
dome = UsdLux.DomeLight.Define(stage, Sdf.Path("/World/Lights/Sky"))
dome.CreateIntensityAttr(300.0)
sun = UsdLux.DistantLight.Define(stage, Sdf.Path("/World/Lights/Sun"))
sun.CreateIntensityAttr(1200.0)
sun.CreateAngleAttr(1.5)
sx = UsdGeom.Xformable(sun.GetPrim())
sx.ClearXformOpOrder()
sx.AddRotateXYZOp().Set(Gf.Vec3f(48.0, 18.0, 25.0))


def add_mesh(path, meshes, offset, color, wall_z):
    """trimesh 상자들을 USD 메시 둘 (바닥 · 벽) 로 — 벽 (가장 높은 윗면) 은 반투명 회색으로 따로."""
    floor_v, floor_f, wall_v, wall_f = [], [], [], []
    for mm in meshes:
        v = np.asarray(mm.vertices, dtype=float) + np.asarray(offset, dtype=float)
        f = np.asarray(mm.faces, dtype=int)
        is_wall = float(mm.bounds[1][2]) >= wall_z - 1e-6
        vv, ff = (wall_v, wall_f) if is_wall else (floor_v, floor_f)
        base = sum(len(a) for a in vv)
        vv.append(v)
        ff.append(f + base)
    for nm, vv, ff, col, op in (("Floor", floor_v, floor_f, color, 1.0), ("Walls", wall_v, wall_f, (0.55, 0.55, 0.58), 0.25)):
        if not vv:
            continue
        V, F = np.concatenate(vv), np.concatenate(ff)
        mesh = UsdGeom.Mesh.Define(stage, Sdf.Path(f"{path}/{nm}"))
        mesh.CreatePointsAttr(Vt.Vec3fArray([Gf.Vec3f(*map(float, p)) for p in V]))
        mesh.CreateFaceVertexCountsAttr(Vt.IntArray([3] * len(F)))
        mesh.CreateFaceVertexIndicesAttr(Vt.IntArray([int(i) for i in F.reshape(-1)]))
        mesh.CreateSubdivisionSchemeAttr("none")
        g = UsdGeom.Gprim(mesh.GetPrim())
        g.CreateDisplayColorAttr([Gf.Vec3f(*col)])
        g.CreateDisplayOpacityAttr([op])


def add_box(path, center, size, color):
    cube = UsdGeom.Cube.Define(stage, Sdf.Path(path))
    cube.CreateSizeAttr(1.0)
    x = UsdGeom.Xformable(cube.GetPrim())
    x.ClearXformOpOrder()
    x.AddTranslateOp().Set(Gf.Vec3d(*map(float, center)))
    x.AddScaleOp().Set(Gf.Vec3f(*map(float, size)))
    UsdGeom.Gprim(cube.GetPrim()).CreateDisplayColorAttr([Gf.Vec3f(*color)])


kinds = [("switch2", st.switch2_stairs_terrain, (0.78, 0.62, 0.42), 0.0),
         ("lobby", st.lobby_stairs_terrain, (0.55, 0.60, 0.72), 10.0)]
for kname, fn, col, oy in kinds:
    for i, rise in enumerate(rises):
        d = min(1.0, max(0.0, (rise - H_RANGE[0]) / (H_RANGE[1] - H_RANGE[0])))
        off = (i * 10.0, oy, 0.0)
        mb, ob = fn(d, make_cfg("bottom"))
        mt, ot = fn(d, make_cfg("top"))
        wall_z = max(float(mm.bounds[1][2]) for mm in mb)
        add_mesh(f"/World/T_{kname}_{i}", mb, off, col, wall_z)
        add_box(f"/World/T_{kname}_{i}/Go2Up", (ob[0] + off[0], ob[1] + off[1], ob[2] + 0.20), (0.70, 0.31, 0.40), (0.85, 0.15, 0.12))
        add_box(f"/World/T_{kname}_{i}/Go2Down", (ot[0] + off[0], ot[1] + off[1], ot[2] + 0.20), (0.70, 0.31, 0.40), (0.15, 0.35, 0.85))
        print(f"[지형 미리 보기] {kname} · 단 {rise:.2f} m (난이도 {d:.2f} · 학습 단계 약 {d * 10:.1f}) · 맨 위 {wall_z - 1.0:.2f} m · "
              f"오르기 출발 ({ob[0]:.2f}, {ob[1]:.2f}, {ob[2]:.2f}) · 내려가기 출발 ({ot[0]:.2f}, {ot[1]:.2f}, {ot[2]:.2f}) · 놓은 자리 x {off[0]:.0f} · y {off[1]:.0f}", flush=True)

try:
    from isaacsim.core.utils.viewports import set_camera_view
    set_camera_view(eye=[4.0, -9.0, 9.0], target=[4.0, 4.0, 1.0])
except Exception as e:  # noqa: BLE001
    print(f"[지형 미리 보기] 카메라를 못 맞춤 ({type(e).__name__}: {e}) — 창에서 직접 돌려 보세요", flush=True)

print("[지형 미리 보기] 창이 떴습니다 — 마우스로 돌려 보세요 (오른쪽 단추 + W/A/S/D 로 날기 · F 로 고른 것에 맞춤). 다 보면 창을 닫으세요.", flush=True)
while simulation_app.is_running():
    simulation_app.update()
simulation_app.close()
