# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

from isaaclab_newton.physics import MJWarpSolverCfg, NewtonCfg
from isaaclab_physx.physics import PhysxCfg

from isaaclab.managers import CurriculumTermCfg as CurrTerm
from isaaclab.sim import SimulationCfg
from isaaclab.utils.configclass import configclass

import isaaclab_tasks.manager_based.locomotion.velocity.mdp as vel_mdp

from isaaclab_tasks.utils import PresetCfg

from .rough_env_cfg import UnitreeGo2RoughEnvCfg


@configclass
class PhysicsCfg(PresetCfg):
    default = PhysxCfg(gpu_max_rigid_patch_count=10 * 2**15)
    newton_mjwarp = NewtonCfg(
        solver_cfg=MJWarpSolverCfg(
            njmax=65,
            nconmax=35,
            cone="pyramidal",
            impratio=1,
            integrator="implicitfast",
        ),
        num_substeps=1,
        debug_mode=False,
    )
    physx = default


@configclass
class UnitreeGo2FlatEnvCfg(UnitreeGo2RoughEnvCfg):
    sim: SimulationCfg = SimulationCfg(physics=PhysicsCfg())

    def __post_init__(self):
        # post init of parent
        super().__post_init__()

        # override rewards
        self.rewards.flat_orientation_l2.weight = -2.5
        self.rewards.feet_air_time.weight = 0.25

        # change terrain to flat
        self.scene.terrain.terrain_type = "plane"
        self.scene.terrain.terrain_generator = None
        # no height scan
        self.scene.height_scanner = None
        self.observations.policy.height_scan = None
        # no terrain curriculum
        self.curriculum.terrain_levels = None


class UnitreeGo2FlatEnvCfg_PLAY(UnitreeGo2FlatEnvCfg):
    def __post_init__(self) -> None:
        # post init of parent
        super().__post_init__()

        # make a smaller scene for play
        self.scene.num_envs = 50
        self.scene.env_spacing = 2.5
        # disable randomization for play
        self.observations.policy.enable_corruption = False
        # remove random pushing event
        self.events.base_external_force_torque = None
        self.events.push_robot = None



# ─────────────────────────────────────────────────────────────
#  robotdog00 — 안내견 속도대로 좁힌 환경
#
#  왜: NVIDIA 가 내준 정책은 1 m/s 근처에서 학습됐습니다. 우리가
#      쓰는 0.31 m/s 에서는 보폭만 줄고 걸음 박자는 그대로라,
#      1 m 당 10 cm 씩 옆으로 미끄러집니다 (README 33-6).
#
#  기준선: 원래 과제(Isaac-Velocity-Flat-Unitree-Go2-v0)를 그대로
#      두었으니 언제든 견줄 수 있습니다.
# ─────────────────────────────────────────────────────────────
@configclass
class UnitreeGo2GuideEnvCfg(UnitreeGo2FlatEnvCfg):
    def __post_init__(self):
        super().__post_init__()

        # 앞으로: 안내견이 실제로 내는 속도만
        self.commands.base_velocity.ranges.lin_vel_x = (0.2, 0.5)

        # 옆으로: 안 씁니다. 열어두면 명령의 대부분이 옆걸음이 됩니다
        self.commands.base_velocity.ranges.lin_vel_y = (0.0, 0.0)

        # 서 있기: 2% 는 안내견에게 모자랍니다. 설명하는 동안 서 있어야
        #          하고, 오늘 그 자세에서 무너지는 것을 봤습니다
        self.commands.base_velocity.rel_standing_envs = 0.15


        # 서 있으라고 말해줍니다.
        #
        #   상 열 개 중에 키에 대한 항이 없었습니다. 기울지 말라는 말은
        #   있어도 서 있으라는 말은 없어서, 정책이 배를 깔고 기었습니다
        #   (몸 높이 0.154 m — 제대로 선 것의 절반).
        from isaaclab.envs import mdp
        from isaaclab.managers import RewardTermCfg as RewTerm

        self.rewards.base_height_l2 = RewTerm(
            func=mdp.base_height_l2,
            weight=-30.0,
            params={"target_height": 0.30},
        )


class UnitreeGo2GuideEnvCfg_PLAY(UnitreeGo2GuideEnvCfg):
    def __post_init__(self) -> None:
        super().__post_init__()
        self.scene.num_envs = 50
        self.scene.env_spacing = 2.5
        self.observations.policy.enable_corruption = False
        self.events.base_external_force_torque = None
        self.events.push_robot = None


        

# ─────────────────────────────────────────────────────────────
#  robotdog00 — 우리가 실제로 걸을 곳만 담은 지형 (2026-09-18, README 40)
#
#  왜 새로 짜는가
#  ──────────────
#  기본 ROUGH_TERRAINS_CFG 로 커리큘럼을 4.62 까지 올렸더니, 그 정책이
#  **평지에서 주저앉았습니다.** 20초에 0.43 m (단계 2.31 짜리는 3.64 m).
#  망가진 게 아니라 **거기에만 맞춰진** 것입니다 — 단계 4.62 의 지형은
#  계단 14 cm · 상자 13 cm · 경사 0.2 이고, **평지가 한 칸도 없습니다.**
#
#  terrain_importer.py:348 을 보면 지형 **종류**는 env 마다 처음에
#  정해지고 끝까지 안 바뀝니다. 커리큘럼은 난이도(줄)만 움직입니다.
#  그래서 `flat` 을 한 종류로 넣어두면 **그 열의 개들은 훈련 내내
#  평지를 걷습니다** — 단계가 어디서 평형을 이루든 상관없이.
#
#  우리 목표는 "모든 지형"이 아니라 **복도 평지 + 문턱 + 층간 계단**
#  입니다. 경사와 울퉁불퉁한 땅은 8층 건물 복도에 없습니다. 뺍니다.
#
#  계단 높이를 (0.08, 0.22) 로 잡은 셈
#  ──────────────────────────────────
#    난이도 = (줄 + 무작위 0~1) / 10          (terrain_generator.py:261)
#    계단   = 0.08 + 난이도 × 0.14            (mesh_terrains.py:76)
#      단계 0 →  9 cm      단계 5 → 16 cm
#      단계 3 → 13 cm      단계 9 → 21 cm
#    ★ 층간 계단 15~18 cm 이 단계 4.6~6.5 에 놓입니다 — 오늘 커리큘럼이
#      실제로 평형을 이룬 자리(4.62)가 바로 거기입니다. ★
# ─────────────────────────────────────────────────────────────
import isaaclab.terrains as terrain_gen
from isaaclab.terrains import TerrainGeneratorCfg


# ─────────────────────────────────────────────────────────────
#  robotdog00 — 꺾인 계단 지형 조각 (2026-10-29, README 83-1)
#  rig 의 v2 무대 (79-2) 를 본뜬 한 층 높이의 꺾인 계단: 바닥참 1.30 · 단 10칸 × 디딤 0.24 · 가운데 참 1.30 ·
#  단 폭 1.25 · 칸막이 0.40 · 둘레 벽. 높이는 난이도대로 (0.13 ~ 0.23 · FINE_TUNE_STAIRS 의 계단과 같음).
#  만드는 함수는 switch_terrain.py (글자로만 적음 — 지형을 만들 때 불러옴 · 77-2 와 같은 까닭).
#  start = "bottom" → A 쪽 바닥참에 놓임 (오르기) · "top" → B 쪽 위 바닥참에 놓임 (내려가기).
# ─────────────────────────────────────────────────────────────
@configclass
class SwitchStairsTerrainCfg(terrain_gen.SubTerrainBaseCfg):
    function: str = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.switch_terrain:switch_stairs_terrain"
    step_height_range: tuple = (0.13, 0.23)
    step_width: float = 0.24
    num_steps: int = 10
    flight_width: float = 1.25
    gap: float = 0.40
    floor_depth: float = 1.30
    landing_depth: float = 1.30
    wall_height: float = 1.0
    start: str = "bottom"
    pillar_p: float = 0.0          # 99-1: 단마다 사람 높이 기둥을 세울 확률 (0 = 없음 · 83 · 86 과 같음)
    pillar_w: float = 0.45
    pillar_d: float = 0.24
    pillar_h: float = 1.70


@configclass
class Switch2StairsTerrainCfg(SwitchStairsTerrainCfg):
    """99-115: 층 계단참에서 다음 층으로 (switch_terrain.py switch2_stairs_terrain · 줄 셋 · 99-114)."""
    function: str = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.switch_terrain:switch2_stairs_terrain"


@configclass
class LobbyStairsTerrainCfg(SwitchStairsTerrainCfg):
    """99-115: 1층 들머리 (switch_terrain.py lobby_stairs_terrain · rig --sb-entry 와 같은 치수 · 99-114)."""
    function: str = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.switch_terrain:lobby_stairs_terrain"
    entry_steps: int = 4
    entry_run: float = 0.28
    entry_x: float = 1.20
    entry_y: float = 1.60
    entry_floor: float = 1.50

# ※ 2026-10-01 (README 41-17): 아래 이름표가 **거꾸로** 입니다.
#   mesh_terrains.py 의 origin 을 보면 —
#     pyramid_stairs          origin z = +(계단수+1)×높이  → 꼭대기 출발, **내려옴**
#     inverted_pyramid_stairs origin z = −(계단수+1)×높이  → 바닥 출발, **올라감**
#     box                     origin z = +높이              → 상자 위 출발, **내려옴**
#   그러니 "stairs_up" 은 내려가는 칸이고 "sill" 도 내려가기만 합니다.
#   이 판의 실제 구성: 평지 30 · 내려가기 45 · 올라가기 25 (%).
#   기록으로 남겨두고 쓰지 않습니다 — 아래 GUIDE_CLIMB_TERRAINS_CFG 를 씁니다.
GUIDE_TERRAINS_CFG = TerrainGeneratorCfg(
    size=(8.0, 8.0),          # ← 승급선이 이것의 절반(4.0 m)입니다. 건드리지 마십시오 (README 39)
    border_width=20.0,
    num_rows=10,              # 난이도 10 단
    num_cols=20,              # 종류를 여기에 나눠 담습니다
    horizontal_scale=0.1,
    vertical_scale=0.005,
    slope_threshold=0.75,
    use_cache=False,
    sub_terrains={
        # 복도 — 20칸 중 6칸. **이게 빠져서 오늘 개가 평지에서 주저앉았습니다.**
        "flat": terrain_gen.MeshPlaneTerrainCfg(proportion=0.30),
        # 문턱 — 올라섰다 내려오는 단 하나 (우리 sim_go2 --sill-deep 시험대와 같은 모양)
        "sill": terrain_gen.MeshBoxTerrainCfg(
            proportion=0.20, box_height_range=(0.02, 0.15), platform_width=2.0
        ),
        # 층간 계단 — 오르는 쪽
        "stairs_up": terrain_gen.MeshPyramidStairsTerrainCfg(
            proportion=0.25, step_height_range=(0.08, 0.22), step_width=0.30,
            platform_width=3.0, border_width=1.0, holes=False,
        ),
        # 층간 계단 — 내려오는 쪽 (0.15 m 판에서 하산 기울기가 +34도였습니다. 더 위험합니다)
        "stairs_down": terrain_gen.MeshInvertedPyramidStairsTerrainCfg(
            proportion=0.25, step_height_range=(0.08, 0.22), step_width=0.30,
            platform_width=3.0, border_width=1.0, holes=False,
        ),
    },
)


# ─────────────────────────────────────────────────────────────
#  robotdog00 — 오르기를 늘린 지형 (2026-10-01, README 41-17)
#
#  왜: 0.15 · 0.18 실패가 넷 다 같은 모양 — **몸통은 올라서는데 뒷발이
#  못 따라옵니다** (41-16). 그런데 GUIDE_TERRAINS_CFG 는 올라가기가 25% 뿐
#  이었습니다 (위 ※). 기본 ROUGH 의 20% 와 거의 같습니다.
#
#  바꾼 것은 한 칸입니다 — 내려가기만 하던 상자(box, 20%)를
#  **올라서기만 하는 구덩이(pit, 20%)** 로. 구덩이 바닥에서 출발하니
#  승급선(4.0 m)에 닿으려면 반드시 턱 하나를 올라서야 합니다.
#  시험대의 턱과 가장 닮은 모양입니다.
#
#    평지 30  ·  올라가기 45 (계단 25 + 턱 20)  ·  내려가기 25 (계단)
#
#  높이는 계단과 같은 셈으로 맞췄습니다:
#    높이 = 0.08 + 난이도 × 0.14    (단계 3 → 13 cm · 단계 5 → 16 cm)
#  층간 계단 15~18 cm 이 단계 5~7 에 놓입니다.
# ─────────────────────────────────────────────────────────────
GUIDE_CLIMB_TERRAINS_CFG = TerrainGeneratorCfg(
    size=(8.0, 8.0),          # ← 승급선이 이것의 절반(4.0 m)입니다. 건드리지 마십시오 (README 39)
    border_width=20.0,
    num_rows=10,
    num_cols=20,
    horizontal_scale=0.1,
    vertical_scale=0.005,
    slope_threshold=0.75,
    use_cache=False,
    sub_terrains={
        # 복도
        "flat": terrain_gen.MeshPlaneTerrainCfg(proportion=0.30),
        # 턱 올라서기 — 구덩이 바닥에서 출발 (origin z = −깊이)
        "step_up": terrain_gen.MeshPitTerrainCfg(
            proportion=0.20, pit_depth_range=(0.08, 0.22), platform_width=2.0,
            double_pit=False,
        ),
        # 계단 오르기 — inverted 가 **오르는** 쪽입니다 (바닥 출발)
        "climb": terrain_gen.MeshInvertedPyramidStairsTerrainCfg(
            proportion=0.25, step_height_range=(0.08, 0.22), step_width=0.30,
            platform_width=3.0, border_width=1.0, holes=False,
        ),
        # 계단 내려가기 — 피라미드 꼭대기 출발
        "descend": terrain_gen.MeshPyramidStairsTerrainCfg(
            proportion=0.25, step_height_range=(0.08, 0.22), step_width=0.30,
            platform_width=3.0, border_width=1.0, holes=False,
        ),
    },
)


# ─────────────────────────────────────────────────────────────
#  robotdog00 — 제자리에 멈춰 선 개의 비율 (2026-09-18, README 40-7)
#
#  커리큘럼 항의 규약을 그대로 씁니다: (env, env_ids) 를 받고 스칼라
#  하나를 돌려주면 학습 로그에 Curriculum/<이름> 으로 찍힙니다.
#  지형을 건드리지 않으므로 **학습에 아무 영향이 없습니다** — 눈금자입니다.
#
#  재는 것: 판이 끝난 개들 중, 출발 자리에서 STUCK_M(= 1.0 m) 도 못 벗어난 비율.
#  거리 셈은 terrain_levels_vel 과 **똑같이** 합니다 (같은 잣대로 봐야
#  승급선 4.0 m 와 나란히 읽힙니다).
#    isaaclab_tasks/manager_based/locomotion/velocity/mdp/curriculums.py
#
#  읽는 법: 영점은 **0.02 언저리**입니다 (9/18 실측 0.015~0.030).
#    서 있으라고 시키는 비율이 0.15 이지만, 되뽑기 10초 · 한 판 20초라
#    명령을 **두 번** 뽑습니다. 판 내내 제자리이려면 두 번 다 서라는
#    명령을 받아야 하니 0.15 × 0.15 ≈ 0.0225.
#    ⚠ 되뽑기를 20초로 바꾸면 한 번만 뽑으니 영점이 0.15 로 뜁니다.
#    (2026-09-21 고침: 처음엔 "0.15 언저리가 정상"이라고 적었습니다 — 셈을
#     안 한 값이었습니다.)
#
#  ★★ 순서가 중요합니다 — 처음 판이 전부 0.0000 이었습니다 ★★
#
#  커리큘럼 항은 판이 끝난 개들에 대해 **차례대로** 불립니다. 그런데
#  `terrain_levels_vel` 은 마지막에 이렇게 합니다:
#
#      terrain_importer.py:329
#      self.env_origins[env_ids] = self.terrain_origins[levels, types]
#
#  **원점을 다른 지형 조각으로 옮겨버립니다.** 조각 간격이 8 m 라,
#  그 뒤에 도는 항이 `env_origins` 를 읽으면 "새 원점에서의 거리"를
#  재게 되고 언제나 몇 미터가 나옵니다. 그래서 0.5 m 미만이 하나도
#  없어 비율이 정확히 0 으로 찍혔습니다.
#
#  그래서 아래 GuideCurriculumCfg 에서 **눈금자를 먼저, terrain_levels 를
#  나중에** 두었습니다. 항 순서는 선언 순서입니다.
# ─────────────────────────────────────────────────────────────
#  ★★ 문턱을 0.5 → 1.0 으로 올렸습니다 (첫 판을 보고) ★★
#
#  판이 시작될 때 개를 원점에서 흩뿌립니다:
#      velocity_env_cfg.py:253
#      reset_base ... "pose_range": {"x": (-0.5, 0.5), "y": (-0.5, 0.5), ...}
#
#  대각선으로 최대 0.71 m 입니다. **한 걸음도 안 뗀 개가 0.71 m 로
#  읽힐 수 있습니다.** 문턱이 0.5 m 면 얼어붙은 개의 상당수가 "안 멈췄다"
#  로 세어집니다. 첫 판에서 반복 1 이 1.0 이 아니라 0.25 로 나온 이유입니다
#  (무작위 정책이라 0.58초 만에 다 넘어지는데도).
#
#  1.0 m 는 뿌려지는 최대치보다 확실히 위이고, 승급선 4.0 m 의 1/4 이라
#  walk_dist 와 나란히 읽힙니다.
#
#  ※ 반복 0 의 값은 **버리십시오.** 판 시작 때 모든 개가 한 번 리셋되는데,
#    그때는 아직 각자의 지형 조각으로 옮겨지기 전이라 walk_dist 가 수십
#    미터(첫 판 27.07)로 나옵니다. 반복 1부터가 실제 값입니다.
STUCK_M = 1.0             # 이보다 덜 움직였으면 '멈춰 있었다'


def _walked(env, env_ids):
    """출발 자리에서 얼마나 멀어졌나 — terrain_levels_vel 과 같은 셈."""
    import torch

    asset = env.scene["robot"]
    return torch.linalg.norm(
        asset.data.root_pos_w.torch[env_ids, :2]
        - env.scene.env_origins[env_ids, :2], dim=1)


def stuck_fraction(env, env_ids):
    """STUCK_M(1.0 m) 도 못 벗어난 개의 비율. 영점 ≈ 0.0225 (되뽑기 10초)."""
    import torch

    d = _walked(env, env_ids)
    if d.numel() == 0:
        return torch.zeros((), device=d.device)
    return torch.mean((d < STUCK_M).float())


def walked_distance(env, env_ids):
    """간 거리의 평균. 승급선이 4.0 m 라 나란히 읽으면 뜻이 생깁니다.

    ※ 이 줄이 있어야 stuck_frac 이 맞는 값인지 스스로 검산됩니다.
      거리 평균이 8 m 를 넘으면 또 원점이 옮겨진 뒤에 재고 있는 것입니다.
    """
    import torch

    d = _walked(env, env_ids)
    if d.numel() == 0:
        return torch.zeros((), device=d.device)
    return torch.mean(d)


# ─────────────────────────────────────────────────────────────
#  robotdog00 — 명령 섞기: 뒷걸음질 · 제자리 (2026-10-26, README 77-1)
#
#  왜: 길잡이가 단 위에서 사람과 엇갈릴 때 물러나거나 (뒷걸음질) 옆으로 비켜 서야 하는데 (76-10 · 76-12),
#      지금까지의 명령은 앞 0.2~0.5 m/s 뿐이었습니다 (서 있으라는 개 15 % 는 셋 다 0).
#      "앞 0 · 옆만" 을 주니 2600 은 2~10 cm 만 움직이고, 내려가는 단에서는 미끄러졌습니다 (76-10).
#  무엇을: 기본 명령 (UniformVelocityCommand) 을 그대로 뽑은 뒤, 개마다 한 번 더 제비를 뽑아
#      MIX_P_BACK (15 %) 은 앞 명령을 뒤로 (−0.30 ~ −0.10 m/s),
#      MIX_P_SLOW (15 %) 은 앞 명령을 거의 0 (−0.05 ~ +0.05 m/s) 으로 바꿉니다 — 옆 (±0.2) · 돌기 (heading) 는 그대로라
#      "제자리에서 옆으로 · 제자리에서 돌기" 가 됩니다. 나머지 70 % 는 지금과 같습니다 (앞 0.2~0.5).
#      서 있으라는 개 (rel_standing_envs) 는 그 위에서 그대로 0 이 됩니다 (_update_command).
#  ⚠ 눈 (see_scanner) 은 몸 뒤로 0.3 m 까지만 봅니다 — 뒤로 걸을 때 뒷발 뒤 약 10 cm 만 보입니다 (77-1).
#  ⚠ 느린 명령의 개는 거의 안 움직이므로 Curriculum/stuck_frac 이 오릅니다 — 경보로 읽지 않습니다 (77-1).
# ─────────────────────────────────────────────────────────────
#  ⚠ 클래스는 이 파일이 아니라 guide_mix_command.py 에 둡니다 (77-2). 이 cfg 는 시뮬레이터가 뜨기 전에 읽히는데,
#     여기서 isaaclab.envs.mdp.commands 를 불러오면 pxr (USD) 가 먼저 올라와 SimulationApp 이 못 뜹니다
#     (10/26 첫 판: "Modules ['pxr', …] were loaded before SimulationApp was started" → RuntimeError).
#     그래서 cfg 에는 "모듈:클래스" 글자만 적고, Isaac Lab 이 명령을 만들 때 (시뮬레이터가 뜬 뒤) 불러오게 합니다.
GUIDE_MIX_CLASS = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:GuideMixVelocityCommand"
GUIDE_MIX_REWARD = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:track_lin_vel_xy_exp_mix"   # 78-3
GUIDE_STAND_STILL = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:stand_still_speed"         # 97-1
GUIDE_STILL_JV = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:stand_still_joint_vel"     # 99-20
GUIDE_STILL_AIR = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:stand_still_feet_air"     # 99-22
GUIDE_AIR_VAR = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:feet_air_time_variance"   # 99-31
GUIDE_STILL_V = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:stand_still_body_speed"   # 99-55
GUIDE_STOP_V = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:stop_transient_speed"     # 99-61
GUIDE_REAR_KNEE = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:rear_knee_straight"   # 99-98
GUIDE_REAR_STANCE = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:rear_stance_long"   # 99-111
GUIDE_PAUSE_CLASS = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:GuidePauseVelocityCommand"   # 98-1
GUIDE_SCRATCH_CLASS = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:GuideScratchVelocityCommand"  # 99-1 · 99B
GUIDE_SCRATCH_A_CLASS = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:GuideScratchAVelocityCommand"  # 99-4 · 99A
GUIDE_SCRATCH_AE_CLASS = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:GuideScratchAEdgeVelocityCommand"  # 99-47 · 99A + 단 끝 멈춤
GUIDE_SCRATCH_AEA_CLASS = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:GuideScratchAEdgeAllVelocityCommand"  # 99-95 · 단 끝 멈춤을 매번
GUIDE_SCRATCH_AEAP_CLASS = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:GuideScratchAEdgeAllPracticeVelocityCommand"  # 99-107 · + 어색한 자세 연습 셋
GUIDE_SCRATCH_AED_CLASS = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:GuideScratchAEdgeDownVelocityCommand"  # 99-58 · + 내려가다 멈춤
GUIDE_STUMBLE = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:feet_stumble_count"                # 99-1
GUIDE_RAMP = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:ramp_reward_weight"                     # 99-8
GUIDE_MIX_HOLD = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:terrain_levels_vel_hold_mix"   # 82-4
GUIDE_SIDE_MIX_CLASS = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:GuideSideMixVelocityCommand"   # 85-2
GUIDE_SWITCH_LEVELS = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:terrain_levels_vel_hold_mix_switch"   # 83-1
GUIDE_SWITCH_PROG = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:switch_progress"                       # 83-1
GUIDE_PATH_PROG = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:path_progress"                           # 99-115
GUIDE_PATH_PASS = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:path_pass"                               # 99-115
GUIDE_PATH_LEVEL = "isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command:path_level"                             # 99-115
SWITCH_PATCH_COUNT = 20 * 2**15   # 83-3: 꺾인 계단 (벽 · 칸막이) 은 접촉 패치가 많아 기본 10 × 2^15 (327680) 이 넘침 ("Patch buffer overflow" · 83 의 학습 내내)


# ─────────────────────────────────────────────────────────────
#  robotdog00 — 계단도 닿을 수 있는 승급선 (2026-10-02, README 44)
#
#  원래 규칙 (velocity/mdp/curriculums.py: terrain_levels_vel)
#      승급  원점에서 4.0 m 넘게 감          (지형 크기 8 m 의 절반)
#      강등  명령 거리의 절반도 못 감         (0.5 × |명령| × 20초)
#
#  무엇이 문제였나 (39장 · 42-7)
#      개는 계단 한 칸(0.30 m)을 1.7~2.2초에 오릅니다 — 20초에 2.7~3.5 m.
#      **계단을 완벽하게 올라도 승급선 4.0 m 에 못 닿습니다.**
#      그리고 명령이 0.5 m/s 면 강등선이 5.0 m 라 계단에서는 늘 강등입니다.
#      그래서 계단 칸의 개들은 학습 내내 10~12 cm 에 머물렀습니다.
#
#  고친 것 — 숫자 둘
#      승급  2.5 m 넘게 감                   (계단을 꾸준히 오르면 닿습니다)
#      강등  원래 식, 다만 1.5 m 를 넘지 않게  (거의 못 움직인 개만 내립니다)
#      1.5~2.5 m 는 그대로 머무는 구간입니다.
#
#  나머지는 원래 함수를 **한 줄씩 그대로** 본떴습니다. 눈금을 따로 재는
#  stuck_frac · walk_dist 와 같은 거리(_walked)를 씁니다.
#
#  ★ 조심 — 9/18 의 v2 는 승급을 쉽게 만들었다가 멈춰 서기를 배웠습니다 ★
#     Curriculum/stuck_frac 을 반드시 같이 보십시오.
# ─────────────────────────────────────────────────────────────
PROMOTE_M = 2.5           # 이만큼 멀어지면 더 험한 데로
DEMOTE_CAP_M = 1.5        # 강등선의 위 끝


def terrain_levels_guide(env, env_ids):
    """terrain_levels_vel 과 같되 승급선 2.5 m · 강등선은 1.5 m 를 넘지 않음."""
    import torch

    terrain = env.scene.terrain
    command = env.command_manager.get_command("base_velocity")
    distance = _walked(env, env_ids)
    move_up = distance > PROMOTE_M
    demote_line = torch.clamp(
        torch.linalg.norm(command[env_ids, :2], dim=1) * env.max_episode_length_s * 0.5,
        max=DEMOTE_CAP_M)
    move_down = distance < demote_line
    move_down *= ~move_up
    terrain.update_env_origins(env_ids, move_up, move_down)
    return torch.mean(terrain.terrain_levels.float())


@configclass
class GuideCurriculumCfg:
    """★ 선언 순서 = 실행 순서입니다. 눈금자가 먼저입니다 ★"""

    stuck_frac = CurrTerm(func=stuck_fraction)
    walk_dist = CurrTerm(func=walked_distance)
    terrain_levels = CurrTerm(func=vel_mdp.terrain_levels_vel)


@configclass
class GuideSwitchCurriculumCfg:
    """꺾인 계단 (README 83-1) — 눈금자 셋 (switch_prog 는 꺾인 계단 위의 개가 길 따라 간 거리) 뒤에 terrain_levels (길 따라 승급 · 섞인 개는 그대로)."""

    stuck_frac = CurrTerm(func=stuck_fraction)
    walk_dist = CurrTerm(func=walked_distance)
    switch_prog = CurrTerm(func=GUIDE_SWITCH_PROG)
    terrain_levels = CurrTerm(func=GUIDE_SWITCH_LEVELS)


@configclass
class GuidePromoteCurriculumCfg:
    """승급선을 고친 묶음 (README 44). 순서는 위와 같습니다 — 눈금자가 먼저."""

    stuck_frac = CurrTerm(func=stuck_fraction)
    walk_dist = CurrTerm(func=walked_distance)
    terrain_levels = CurrTerm(func=terrain_levels_guide)


# ─────────────────────────────────────────────────────────────
#  robotdog00 — 거친 지형, 눈 없이
#
#  평지만 배운 정책은 10 cm 턱에서 넘어집니다 (README 35).
#  스캐너를 끄는 이유: 관측을 48차원으로 남겨 sim_go2.py 가 그대로
#  읽게 하고, 실기체에도 지형 지도를 물릴 길이 없기 때문입니다.
# ─────────────────────────────────────────────────────────────
@configclass
class UnitreeGo2GuideRoughEnvCfg(UnitreeGo2RoughEnvCfg):
    def __post_init__(self):
        super().__post_init__()

        # 명령 범위 — 평지 판과 같게 (견주려면 한 가지만 달라야 합니다)
        self.commands.base_velocity.ranges.lin_vel_x = (0.2, 0.5)
        self.commands.base_velocity.ranges.lin_vel_y = (0.0, 0.0)
        self.commands.base_velocity.rel_standing_envs = 0.15

        # ══════════════════════════════════════════════════════════
        #  ★ 2026-09-18 되돌림 — 아래 두 줄은 **정책을 나쁘게 만들었습니다** ★
        #
        #      self.commands.base_velocity.resampling_time_range = (20.0, 20.0)
        #      self.scene.terrain.terrain_generator = GUIDE_TERRAINS_CFG
        #
        #  지우지 않고 남겨둡니다. "이렇게 하면 나빠진다"도 알아낸 것입니다.
        #
        #  무엇을 했는가
        #    ① resampling 10 → 20초: 커리큘럼 승급선이 원점에서 4.0 m 로
        #       **고정**인데 10초마다 가야 할 방향이 바뀌어 상쇄된다는 것을
        #       소스로 확인하고 고쳤습니다. **진단 자체는 맞았습니다** —
        #       지형 단계가 2.31 → 4.62 로 올랐습니다 (README 39).
        #    ② 지형을 평지+문턱+계단만으로 새로 짰습니다 (README 40).
        #
        #  무엇이 나빠졌는가 (같은 시험대, 턱을 2.0 m 에 두고 잰 값)
        #
        #    정책                    1 cm   10 cm   15 cm
        #    ─────────────────────────────────────────────
        #    1100 (아무것도 안 함)    넘음    넘음    넘음
        #    v2   (①만)              넘음     ✖      ✖
        #    v3   (①+②)               ✖      ✖      ✖
        #
        #  1100 은 0.18 에서 판 위까지 올라가고, 0.20~0.23 에서도 25초
        #  내내 **계속 시도합니다.** v2·v3 은 한 번 막히면 소수점 셋째
        #  자리까지 굳어서 다시 안 움직입니다.
        #
        #  왜 그런가 — ★ 가설입니다. 아직 확인 안 했습니다 ★
        #    멈춰 선 개는 **벌을 안 받습니다.** 판 길이 1000/1000,
        #    넘어짐 0. 상만 조금 덜 받습니다. 지형을 어렵게 밀어올리면
        #    "시도하다 넘어지기"보다 "멈춰 서기"가 이득이 되는 선을
        #    넘습니다. 커리큘럼을 올린 것이 **포기를 가르쳤을** 수 있습니다.
        #
        #  다음에 다시 시도한다면 이 순서로:
        #    · 먼저 **"제자리에 멈춰 선 개의 비율"** 을 학습 로그에 넣을 것.
        #      지금 지표(판 길이·넘어짐)로는 막혀 선 개가 안 보입니다.
        #      Metrics/base_velocity/error_vel_xy 가 0.158 이었는데
        #      (명령 평균 0.35) 그게 유일한 힌트였고 저는 넘겼습니다.
        #    · 그다음에 커리큘럼을 올릴 것. 숫자가 안 보이면 또 착시합니다.
        # ══════════════════════════════════════════════════════════

        # ★ 2026-10-01 다시 켭니다 — 지형 **하나만** (README 41-17) ★
        #
        #   9/18 의 v3 은 ①(resampling 20초)과 ②(지형)를 **한꺼번에** 바꿨고,
        #   v2 는 ①만 바꿨습니다. **②만 바꾼 판은 한 번도 없었습니다.**
        #   위에 적어둔 순서의 첫 단계(멈춰 선 개의 비율 = stuck_frac)는
        #   9/21 부터 로그에 있습니다. 이제 두 번째 단계입니다.
        #
        #   바꾸는 것: 지형 → GUIDE_CLIMB_TERRAINS_CFG (오르기 45%)
        #     ※ 처음엔 GUIDE_TERRAINS_CFG 를 그대로 켜려 했으나, 소스를 보니
        #       그 판은 올라가기가 25% 뿐이었습니다 (위 ※). 오늘 실패를
        #       겨냥해 상자(내려가기) 칸만 구덩이(올라서기)로 바꿨습니다.
        #   그대로 두는 것: resampling(기본 10초) · 엉덩이 벌 −0.2 · 그 밖의 전부
        #   지켜볼 것: Curriculum/stuck_frac — 9/21·9/29 판은 0.02~0.03.
        #              뚜렷이 오르면 v2·v3 의 병(멈춰 서기를 배움)이 도진 것.
        #
        # ★ 2026-10-01 되돌림 (README 41-18) — 오르기 판은 **나빠졌습니다** ★
        #   stuck_frac 0.081 (경보) · terrain_levels 3.49 → 0.55 로 무너짐
        #   0.15 턱: 기준판 2/4 → 0/4 (넷 다 앞면 33~39 cm 앞에서 멈춤)
        #   원인(가설): 구덩이 하한 8 cm — 맨 아래 줄도 빠져나갈 수 없는
        #   "갇히는 칸"이라, 커리큘럼이 못하는 개를 거기 모았고 개는
        #   멈춰 서기를 배웠습니다. **하한은 상한만큼 중요합니다.**
        # self.scene.terrain.terrain_generator = GUIDE_CLIMB_TERRAINS_CFG

        # ★ 2026-10-01 (README 41-19) — 기본 ROUGH 에서 **비율만** 바꿉니다 ★
        #
        #   41-18 의 교훈: 커리큘럼의 맨 아래 줄은 빠져나갈 수 있어야 합니다.
        #   그래서 지형을 새로 짜지 않고, super() 가 이미 Go2 몸집에 맞게
        #   줄여둔 ROUGH(상자 2.5~10 cm · 울퉁불퉁 1~6 cm)를 복사해서
        #   **비율만** 고칩니다. 하한(계단 5 cm)과 디딤판은 기준판과 같습니다.
        #
        #                   기준판   이번
        #     내려가는 계단    20  →  10      (pyramid_stairs: 꼭대기 출발)
        #     오르는 계단      20  →  40      (pyramid_stairs_inv: 바닥 출발)
        #     상자 격자        20     20
        #     울퉁불퉁         20     20
        #     경사 내/오     10+10  → 5+5
        #
        #   복사하는 이유: ROUGH_TERRAINS_CFG 는 모듈 전체가 같이 쓰는 객체라
        #   제자리에서 고치면 다른 과제(Flat 이 아닌 기본 Go2 Rough 등)까지 바뀝니다.
        #
        # ★ 2026-10-01 되돌림 (README 41-20) — **효과 없음** ★
        #   0.15: 기준판 2/4 → 2/4 · 0.18: 기준판 0/3 → 0/4 (넷 다 같은 자리에서 걸침)
        #   경보 없음 (stuck_frac 0.050 · terrain_levels 2.80 · 평지 71% · 키 0.313)
        #   지형 길을 접고 기준판 설정(ROUGH 그대로)으로 둡니다.
        # import copy
        # _tg = copy.deepcopy(self.scene.terrain.terrain_generator)
        # _tg.sub_terrains["pyramid_stairs"].proportion = 0.10
        # _tg.sub_terrains["pyramid_stairs_inv"].proportion = 0.40
        # _tg.sub_terrains["boxes"].proportion = 0.20
        # _tg.sub_terrains["random_rough"].proportion = 0.20
        # _tg.sub_terrains["hf_pyramid_slope"].proportion = 0.05
        # _tg.sub_terrains["hf_pyramid_slope_inv"].proportion = 0.05
        # self.scene.terrain.terrain_generator = _tg

        # ★ 2026-10-02 (README 43) — **이어 학습용** 지형 ★
        #
        #   연속 계단 시험(42장): 15 cm 열 칸은 오르고 18 cm 는 아무도 못 오릅니다.
        #   원인은 승급선입니다 — 계단은 한 칸(0.30 m)에 2초라 20초에 3 m,
        #   승급선 4 m 에 못 닿아 학습 내내 12 cm 언저리에 머물렀습니다 (42-7).
        #
        #   승급선은 그대로 두고 **계단 높이의 바닥을 올립니다.**
        #       (0.05, 0.23) → (0.13, 0.23)
        #       단계 0 → 13~14 cm · 단계 3 → 16~17 cm · 단계 5 → 18~19 cm
        #   처음부터 배우는 판에 쓰면 맨 아래 줄이 "갇히는 칸"이 됩니다 (41-18).
        #   **15 cm 를 이미 오르는 정책에서 이어 학습할 때만** 씁니다 —
        #   그 정책에게 13 cm 는 빠져나갈 수 있는 바닥입니다.
        #   비율은 이어받는 판(10/01, 41-19)과 같게 둡니다 — 바뀌는 것은 높이 하나.
        #
        #   ★ 결과 (README 43-3): 400번 이어 학습으로 18 cm 계단 열 칸을 오릅니다 ★
        #     (마지막 세 체크포인트 중 둘 · 이어받은 판은 30칸 중 7칸)
        #
        #   ★ 기본은 **꺼 둡니다** (FINE_TUNE_STAIRS = False) ★
        #     켜진 채로 처음부터 학습하면 맨 아래 줄이 갇히는 칸이 됩니다 (41-18).
        #     이어 학습할 때만 True 로 바꾸고, 끝나면 되돌리십시오.
        #     (return 으로 막으면 안 됩니다 — 아래의 키 상 · 엉덩이 벌 · 눈금이 다 빠집니다)
        # ── 스위치 셋 (2026-10-02) ─────────────────────────────────
        #   STAIRS_40         오르는 계단 20 → 40 % (41-19). 10/01 판 · 이어 학습 판 · 44 판이 씀
        #   FINE_TUNE_STAIRS  계단 높이 바닥 13 cm (43). **이어 학습할 때만**
        #   GUIDE_PROMOTION   승급선 2.5 m · 강등선 ≤ 1.5 m (44)
        #
        #   판마다의 조합            STAIRS_40  FINE_TUNE  PROMOTION
        #   9/21 · 9/29 (기준판)       False      False      False
        #   10/01 오르는계단 판         True       False      False
        #   10/02 이어 학습 (43)        True       True       False
        #   10/02 승급선 판 (44)        True       False      True
        #
        #   ★ 결과 (README 44-3): 승급선 판은 **나빠졌습니다** ★
        #     지형 단계는 2.80 → 5.13 으로 올랐으나 계단 0.18 은 7/30 → 0/30 칸,
        #     계단 0.15 는 3/3 → 1/3. 그래서 GUIDE_PROMOTION 의 기본은 False.
        #     (씨앗 하나 — "이 한 판에서는 도움이 안 됐다"까지)
        #   기본 = 10/01 오르는계단 판의 조합. 18 cm 는 여기에 이어 학습(43)을 얹습니다.
        #
        #   FLAT_ORI_W        몸을 수평으로 두라는 벌 (flat_orientation_l2) 의 무게 (47)
        #     왜: 이어 학습(43 · 46) 뒤 두 씨앗 모두 평지에서 +14 ~ +20도 숙이고
        #     걷습니다. 이 항은 원래 있었지만 무게가 0 이었습니다 — 안 시킨 것.
        #     0.0 = 끔(기본). 이어 학습할 때 FINE_TUNE_STAIRS 와 함께 −1.0 을 넣어 봅니다.
        #     ⚠ 계단을 오를 때의 기울기(−25도쯤)도 같이 벌합니다 — 계단을 잃을 수 있습니다.
        #   10/06 숙임 판 (47)          True       True       False   + FLAT_ORI_W = -1.0
        #   ★ 결과 (README 47-3): −1.0 은 **답이 아니었습니다** ★
        #     평지 숙임 14.8 → 12.0도 (조금), 계단 0.18 꼭대기 2/3 → 0/3 (잃음).
        #     벌을 받으면서도 숙임이 돌아왔습니다 (1300 +7.7 → 1498 +12.0).
        #     그래서 기본은 0.0. 더 센 무게는 해 보지 않았습니다 (씨앗 하나 · 무게 하나).
        STAIRS_40 = True
        FINE_TUNE_STAIRS = False
        GUIDE_PROMOTION = False
        FLAT_ORI_W = 0.0
        if FLAT_ORI_W:
            self.rewards.flat_orientation_l2.weight = FLAT_ORI_W
        #   ANG_VEL_XY_W      몸통이 좌우 · 앞뒤로 빠르게 기우는 것 (ang_vel_xy_l2 · 몸의 x · y 축 각속도²) 의 벌 무게 — 0.0 = 건드리지 않음 (기본 · Isaac Lab 의 −0.05 그대로) (README 90-1)
        #     왜 (87 · 88 · 89): 명령 섞기 (거의 0 + 옆) 를 배운 정책은 오르는 단에서 앞뒤로 빠르게 끄덕인다 (2600 2.8 ↔ 88 17.3 번 /100초).
        #     켜면 학습 첫머리에 "[끄덕임 벌] …" 줄을 찍습니다.
        #   11/04 끄덕임 벌 판 (90)       88 과 같음 + ANG_VEL_XY_W = -0.15
        ANG_VEL_XY_W = 0.0
        if ANG_VEL_XY_W:
            _w0 = self.rewards.ang_vel_xy_l2.weight
            self.rewards.ang_vel_xy_l2.weight = ANG_VEL_XY_W
            print(f"[끄덕임 벌] ang_vel_xy_l2 무게 {_w0:g} → {ANG_VEL_XY_W:g} (README 90-1)", flush=True)
        #   STAND_STILL_W     명령이 거의 0 (서 있기) 인 개의 몸통 수평 빠르기 (m/s) 의 무게 — 0.0 = 항을 넣지 않음 (기본) (README 97-1)
        #     왜 (96-5 · 96-6): 2600 은 0 명령에 그 자리에서 5~16 cm 꼼지락 → 단 위 옆 틈 0 에서 사람과 닿음.
        #     함수는 guide_mix_command.py 의 stand_still_speed. 켜면 학습 첫머리에 "[가만히 서기] …" 줄을 찍습니다.
        #   11/06 가만히 서기 판 (97)     2600 의 레시피 (75-12) + STAND_STILL_W = -1.0
        STAND_STILL_W = 0.0
        if STAND_STILL_W:
            from isaaclab.managers import RewardTermCfg as _RewTerm3

            self.rewards.stand_still_speed = _RewTerm3(func=GUIDE_STAND_STILL, weight=STAND_STILL_W,
                                                       params={"command_name": "base_velocity", "threshold": 0.05})
            print(f"[가만히 서기] stand_still_speed 무게 {STAND_STILL_W:g} (README 97-1)", flush=True)
        #   FEET_AIR_W        발을 오래 들고 있으라는 상 (feet_air_time) 의 무게 (README 52)
        #     Isaac Lab 의 기본은 0.125 인데 Go2 설정(rough_env_cfg.py:39)이 0.01 로 낮춰 둡니다.
        #     우리 걸음은 발이 공중에 0.15초쯤 있고 문턱이 0.5초라, 0.01 로는 초당 −0.02 —
        #     추적 상(초당 +1.4)의 1.5 % 입니다. **사실상 꺼져 있었습니다.** 그래서 개는 발을
        #     1 cm 도 안 들고(51-3), 계단의 세운 면을 열 칸에 10번 칩니다(51-6).
        #     0.125 면 초당 −0.25 (추적 상의 18 %). 0.0 = 건드리지 않음(기본 · 0.01 그대로).
        #   10/07 발 들기 판 (52)       True       True       False   + FEET_AIR_W = 0.125
        FEET_AIR_W = 0.0
        if FEET_AIR_W:
            self.rewards.feet_air_time.weight = FEET_AIR_W
        #     ※ 10/07 결과 (52-4): 0.125 는 오르기 11/15 로 문을 못 지나 버렸습니다. 발도 안 들었습니다 —
        #       끄는 발은 접촉 센서에게 "땅을 떠난 적 없는 발"이라 이 상의 눈에 안 보입니다.
        #   FEET_SLIDE_W      땅에 닿은 채 움직이는 발을 벌함 (feet_slide · README 53)
        #     velocity/mdp/rewards.py 의 함수 그대로: 접촉 힘이 1 N 넘는 발의 수평 빠르기를 더합니다.
        #     Go2 설정에는 이 항이 아예 없습니다 (사람형 G1 −0.1 · H1 −0.25 에만 있음).
        #     0.0 = 항을 넣지 않음(기본).
        #   10/07 끄는 발 판 (53)       True       True       False   + FEET_SLIDE_W = -0.25
        FEET_SLIDE_W = 0.0
        if FEET_SLIDE_W:
            from isaaclab.managers import RewardTermCfg as _RewTerm
            from isaaclab.managers import SceneEntityCfg as _SceneEntityCfg

            self.rewards.feet_slide = _RewTerm(
                func=vel_mdp.feet_slide,
                weight=FEET_SLIDE_W,
                params={
                    "sensor_cfg": _SceneEntityCfg("contact_forces", body_names=".*_foot"),
                    "asset_cfg": _SceneEntityCfg("robot", body_names=".*_foot"),
                },
            )
        #     ※ 10/07 결과 (53-4): −0.25 로 발을 들고(평지 0.1~0.8 → 3.1~9.8 cm) 턱 치기가 10 → 3 으로 줄었습니다.
        #       오르기 · 내려가기 15/15 그대로. **가장 나은 정책(2026-10-07_13-24-29)이 이 값으로 나왔습니다.**
        #   LIN_VEL_Y         옆으로 가라는 명령의 범위 ±m/s (README 57)
        #     0.0 = 옆 명령 없음(기본 — 지금까지의 모든 판). 계단 위에서 몸은 곧은데 옆으로 10~25 cm
        #     미끄러지는 몫을, 도는 명령 하나로는 못 지웁니다 (55-4). 옆 명령을 들을 줄 알아야 길잡이가 되돌립니다.
        #   10/08 옆 명령 판 (57)       True       True       False   + FEET_SLIDE_W = -0.25 + LIN_VEL_Y = 0.2
        LIN_VEL_Y = 0.0
        if LIN_VEL_Y:
            self.commands.base_velocity.ranges.lin_vel_y = (-LIN_VEL_Y, LIN_VEL_Y)
        #   CALF_CONTACT_W    정강이(종아리 마디)가 무엇에 닿으면 벌함 (README 63)
        #     왜: 접촉 힘을 재 보니 내려갈 때 정강이가 칸 모서리에 얹힙니다 — 힘을 받은 시간의 20~32 % (62-4).
        #     Go2 설정(rough_env_cfg.py)은 몸 닿음 벌(undesired_contacts)을 아예 끕니다 (= None).
        #     함수는 Isaac Lab 의 undesired_contacts 그대로: 힘이 1 N 넘는 종아리 마디의 수를 셉니다.
        #     훈련 쪽 로봇은 발(.*_foot)이 종아리와 따로라, 발 디딤은 이 벌에 들지 않습니다.
        #     0.0 = 항을 넣지 않음(기본).
        CALF_CONTACT_W = 0.0
        if CALF_CONTACT_W:
            import isaaclab.envs.mdp as _env_mdp
            from isaaclab.managers import RewardTermCfg as _RewTerm2
            from isaaclab.managers import SceneEntityCfg as _SceneEntityCfg2

            self.rewards.calf_contact = _RewTerm2(
                func=_env_mdp.undesired_contacts,
                weight=CALF_CONTACT_W,
                params={"sensor_cfg": _SceneEntityCfg2("contact_forces", body_names=".*_calf"), "threshold": 1.0},
            )
        #   STAND_MORE        서 있으라는 개의 몫 (rel_standing_envs) — 0.0 = 건드리지 않음(기본 · 위의 0.15 그대로) (README 73)
        #     왜: 1498 은 내려가다 멈추면 선 뒤 1~4초에 한 번 고쳐 딛고 (72-4 · 22/24), 1400 은 단 위에서 흘러내렸습니다 (72-2).
        #     명령은 10초마다 다시 뽑히므로 "걷다가 계단 위에서 서라" 는 연습은 두 번째 10초에 서 있으라고 뽑힌 개에게만 생깁니다.
        #     그 몫을 0.15 → 0.30 으로 두 배. **한 번에 하나만** — 지형 비율 · 명령 주기는 그대로 (명령 주기를 바꿨다가 나빠진 적이 있음 · 40).
        #   10/14 서 있기 판 (73)       True       True       False   + FEET_SLIDE_W = -0.25 + LIN_VEL_Y = 0.2 + STAND_MORE = 0.30
        STAND_MORE = 0.0
        if STAND_MORE:
            self.commands.base_velocity.rel_standing_envs = STAND_MORE
        #   TREAD_MIX         계단 디딤을 여럿으로 섞음 (README 75-7) — () = 끔(기본 · 디딤 0.30 하나 그대로)
        #     왜: 시설 계단(디딤 약 24~25 cm · 높이 19~20 cm)을 1498 은 0/10 (75-2). 하나씩 가르니 높이 20 만으로는 10/10,
        #     디딤 24 만으로는 내려가기가 15판 중 10 (75-4 · 75-6) — 디딤을 넓혀 가르치기로 함 (사이안 님 10/15).
        #     Isaac Lab 의 계단 지형은 디딤(step_width)이 범위가 아니라 **한 값**입니다 (terrains/trimesh/mesh_terrains_cfg.py:41).
        #     그래서 계단 지형 둘(pyramid_stairs · pyramid_stairs_inv)을 디딤마다 하나씩으로 쪼개고, 각자의 비율을 디딤 수로 똑같이 나눕니다.
        #     높이 범위 · 그 밖의 지형 · 비율의 합은 그대로입니다 (한 번에 하나).
        #     ⚠ 종류는 **열**에 비율대로 담깁니다 (terrains/terrain_generator.py:244 — 무작위가 아님). 20 열이면 내려가는 계단(0.10)이
        #       2열뿐이라 셋으로 못 나눕니다 (22 · 25 가 한 열씩, 30 은 0열). 그래서 켜면 열을 **20 → 60** 으로 늘립니다 —
        #       종류마다의 몫은 그대로 (내려가는 계단 6열 = 2·2·2 · 오르는 계단 24열 = 8·8·8 · 상자 12 · 울퉁불퉁 12 · 경사 3+3).
        #       아래에서 그 셈을 terrain_generator.py 와 같은 식으로 다시 해 찍습니다 ("[디딤 섞기]" 줄 · train75.ps1 이 확인).
        #   10/15 디딤 섞기 판 (75-7)    True       True       False   + FEET_SLIDE_W = -0.25 + LIN_VEL_Y = 0.2 + TREAD_MIX = (0.22, 0.25, 0.30)
        TREAD_MIX = ()
        #   DOWN_SHARE        내려가는 계단(pyramid_stairs · 꼭대기 출발)의 몫 — 0.0 = 건드리지 않음(기본 · STAIRS_40 의 0.10 그대로) (README 75-12)
        #     왜: 디딤 섞기 판 2296 은 시설 치수 오르기 15/15 (지키기 없이 13) 인데 내려가기는 14/15 · **지키기 없이 0/15** · 넘어짐 1 (75-10 · 75-11).
        #     내려가는 계단은 지형의 10 % (60열 중 6열) 뿐이고 오르는 계단이 40 % (41-19 에서 오르기를 겨냥해 늘린 것).
        #     계단의 몫 합 0.50 은 그대로 두고 그 안에서만 나눕니다: 내려가기 = DOWN_SHARE · 오르기 = 0.50 − DOWN_SHARE. 그 밖의 지형은 그대로.
        #     0.25 면 내려가는 15열 (디딤 섞기와 함께 5·5·5) · 오르는 15열 (5·5·5) · 상자 12 · 울퉁불퉁 12 · 경사 3+3.
        #   10/16 내려가기 몫 판 (75-12)  True       True       False   + FEET_SLIDE_W = -0.25 + LIN_VEL_Y = 0.2 + TREAD_MIX = (0.22, 0.25, 0.30) + DOWN_SHARE = 0.25
        DOWN_SHARE = 0.0
        #   MOVE_MIX          명령 섞기 — 뒷걸음질 15 % · 제자리 (앞 거의 0 · 옆 · 돌기) 15 % (README 77-1) · False = 끔(기본)
        #     guide_mix_command.py 의 GuideMixVelocityCommand 를 씁니다 (글자로만 적음 · 77-2). 켜면 학습 첫머리에 "[명령 섞기] …" 줄을 찍습니다 (train77.ps1 이 확인).
        #   10/26 명령 섞기 판 (77)      True       True       False   + FEET_SLIDE_W + LIN_VEL_Y 0.2 + TREAD_MIX + DOWN_SHARE 0.25 + MOVE_MIX
        MOVE_MIX = False
        if MOVE_MIX:
            from isaaclab.utils.string import ResolvableString   # 가벼움 (configclass 가 이미 불러온 것) — 불러오기는 쓸 때 (77-2)
            self.commands.base_velocity.class_type = ResolvableString(GUIDE_MIX_CLASS)
        #   PAUSE_GO          멈췄다 가기 — 걷는 개의 30 % 가 10초 안에 한 번 1~3초 서 있다가 같은 명령으로 다시 감 (README 98-1) · False = 끔(기본)
        #     왜 (97-3): 97b 는 단 위에서 기다린 뒤 가만히 서서 버티고 다시 못 오름 — 학습 때 "서 있다가 다시 오르기" 연습이 드묾.
        #     guide_mix_command.py 의 GuidePauseVelocityCommand (글자로만 적음). 켜면 첫머리에 "[멈췄다 가기] …" 줄. MOVE_MIX 와 같이 못 씀.
        #   11/08 멈췄다 가기 판 (98)     2600 의 레시피 (75-12) + PAUSE_GO = True
        PAUSE_GO = False
        if PAUSE_GO:
            if MOVE_MIX:
                raise ValueError("PAUSE_GO 는 MOVE_MIX 와 같이 못 씁니다 (README 98-1)")
            from isaaclab.utils.string import ResolvableString as _RS98
            self.commands.base_velocity.class_type = _RS98(GUIDE_PAUSE_CLASS)
        #   MIX_SHARP         뒤로 · 거의 0 명령의 개 (서 있기 아님) 만 속도 상의 σ² 를 이 값으로 — 0.0 = 끔(기본 · 모두 0.25) (README 78-3)
        #     왜: 77 의 2999 는 뒤로 −0.2 · −0.3 · −0.4 모두 0 m (78-2). σ² 0.25 면 −0.3 명령에 서 있어도 상 0.70 배 (78-1).
        #     0.0625 면 0.24 배. 앞으로 가는 70 % 와 서 있는 개는 그대로 0.25. MOVE_MIX 와 함께만 씁니다.
        #     guide_mix_command.py 의 track_lin_vel_xy_exp_mix (글자로만 적음). 첫 상을 셀 때 "[상 날카롭게] …" 줄을 찍습니다.
        #   10/27 상 날카롭게 판 (78)    77 과 같음 + MIX_SHARP = 0.0625
        MIX_SHARP = 0.0
        #   MIX_HOLD_LEVEL    강등 멈추기 — 그 판에 뒤로 · 거의 0 명령을 뽑은 개는 줄을 안 바꿈 (승급도 강등도 없음) · False = 끔(기본) (README 82-4)
        #     왜: 뒤로 개는 계단 끝에서 서서 (82-3) 늘 강등선 (약 2 m) 에 못 미쳐 쉬운 줄로 밀려남 → 높은 계단에서 뒤로를 연습할 일이 줌.
        #     guide_mix_command.py 의 terrain_levels_vel_hold_mix (글자로만 적음). 첫 판 끝에 "[강등 멈추기] …" 줄을 찍습니다. MOVE_MIX 와 함께만.
        #   10/29 강등 멈추기 판 (82-4)   80 과 같음 + MIX_HOLD_LEVEL = True
        MIX_HOLD_LEVEL = False
        if MIX_HOLD_LEVEL and not MOVE_MIX:
            raise ValueError("MIX_HOLD_LEVEL 은 MOVE_MIX = True 와 함께만 씁니다 (README 82-4)")
        #   MIX_NO_BACK       명령 섞기에서 뒤로 몫을 0 으로 — 그 15 % 는 앞으로 · 거의 0 (옆 · 돌기) 15 % 는 그대로 (README 85-2) · False = 끔(기본)
        #     왜: 옆걸음을 배운 정책 (78 이후 · σ 날카롭게) 은 모두 뒤로도 같이 배웠고 앞으로 계단을 잃었다 — 뒤로가 탓인지 가른다.
        #     guide_mix_command.py 의 GuideSideMixVelocityCommand (글자로만 적음 · "[명령 섞기] GuideSideMixVelocityCommand · 뒤로 0.00 …" 줄). MOVE_MIX 와 함께만.
        #   11/02 옆걸음만 섞기 판 (85)  82b 와 같음 + MIX_NO_BACK = True
        MIX_NO_BACK = False
        if MIX_NO_BACK:
            if not MOVE_MIX:
                raise ValueError("MIX_NO_BACK 은 MOVE_MIX = True 와 함께만 씁니다 (README 85-2)")
            self.commands.base_velocity.class_type = ResolvableString(GUIDE_SIDE_MIX_CLASS)
        #   SWITCH_STAIRS     꺾인 계단 지형 조각을 넣음 — 계단의 몫 0.50 가운데 피라미드 계단 (내려가는 · 오르는) 에서 0.10 씩 떼어
        #     switch_up (오르기 · 0.10) · switch_down (내려가기 · 0.10) 으로 (README 83-1) · False = 끔(기본)
        #     그 위의 개는 길잡이처럼 방향 · 옆 명령을 받고 (guide_mix_command.py), 승급 · 강등은 길 따라 간 거리로.
        #     첫머리에 "[꺾인 계단] …" 줄을 찍습니다. TREAD_MIX · DOWN_SHARE · MOVE_MIX · MIX_HOLD_LEVEL 과 함께만.
        #   10/29 꺾인 계단 판 (83)       82b 와 같음 + SWITCH_STAIRS = True
        SWITCH_STAIRS = False
        #   SCRATCH99         처음부터 다시 짜는 걸음 (README 99-1) — False = 끔(기본). 켜면 아래를 한꺼번에 (처음부터 배울 때만 · --resume 없이):
        #     지형: 시설 계단 중심 — 꺾인 계단 (디딤 0.24 · 높이 0.13~0.23 · 사람 높이 기둥 0.5) 오르기 · 내려가기 0.22 씩 ·
        #           피라미드 계단 (디딤 0.24 · 0.27 · 0.29) 오르기 · 내려가기 0.06 씩 · 상자 0.10 · 거친 땅 0.10
        #     명령: GuideScratchVelocityCommand (멈췄다 가기 0.30 · 꺾인 계단 길잡이 · 바깥쪽 옆 비키기 0.30) · 옆 명령 ±0.2
        #     상:   발 걸림 벌 STUMBLE_W · 끄덕임 벌 (ang_vel_xy_l2 −0.15) · 행동 급변 벌 (action_rate_l2 × 2) · 발 미끄럼 −0.25
        #     커리큘럼 · 접촉 버퍼: 꺾인 계단과 같게 (83-1 · 83-3). MOVE_MIX · SWITCH_STAIRS · PAUSE_GO · TREAD_MIX 와 같이 못 씀.
        SCRATCH99 = False
        SCRATCH99_B = True          # 99-4: True = 99B (사람 높이 기둥 0.5 · 바깥쪽 옆 비키기 0.30 · 99-2 탐침과 같음) · False = 99A (기둥 · 옆 비키기 없음)
        STUMBLE_W = -0.5
        SCRATCH99_RAMP = 500        # 99-8: 새 벌 넷 (발 걸림 · 끄덕임 · 행동 급변 · 발 미끄럼) 을 이 번째에 목표 무게로 올림 (그 전엔 기본값 · 0 = 처음부터 목표 무게 · 99-5 · 99-6 과 같음)
        SCRATCH99_H = (0.03, 0.23)  # 99-6: 계단 높이 범위 (단계 0 → 9) — 99-5 의 (0.13, 0.23) 은 처음부터 배우기에 단계 0 부터 너무 높았음
        #   SYM99             좌우 대칭 가르치기 (README 99-13) — False = 끔(기본). 켜면 학습 때 미니배치마다 왼 ↔ 오른을 비춘 경험을 더함
        #     (rsl_rl PPO 의 symmetry_cfg · use_data_augmentation · go2_symmetry.py). 에이전트 설정 파일은 그대로 — 이 학습 과정 안에서만 넣음.
        #     SCRATCH99 와 함께만. 첫머리에 "[대칭 99] …" 줄 · 첫 갱신 때 "[대칭] …" 줄 · 걸음마다 "Mean symmetry loss" 를 찍습니다.
        SYM99 = False
        #   STILL_JV_W        서 있기 관절 벌 (README 99-20) — 명령이 거의 0 (0.05 아래) 인 개의 열두 관절 빠르기 |rad/s| 합의 무게 · 0.0 = 끔(기본).
        #     SCRATCH99 와 함께만 · 다른 새 벌처럼 SCRATCH99_RAMP 번째에 올림 (그 전 ≈0). 첫머리에 "[서기 관절 벌] …" 줄 둘.
        STILL_JV_W = 0.0
        if STILL_JV_W and not SCRATCH99:
            raise ValueError("STILL_JV_W 는 SCRATCH99 = True 와 함께만 씁니다 (README 99-20)")
        #   STILL_AIR_W       서 있기 발 디딤 벌 (README 99-22) — 명령이 거의 0 인 개의 땅에 안 닿은 발의 수의 무게 · 0.0 = 끔(기본).
        #     왜: 기다리는 동안 뒷다리 하나를 든 채 세 다리로 얼어붙음 (2600 · 99A5a · 99S5b). SCRATCH99 와 함께만 · SCRATCH99_RAMP 번째에 올림.
        STILL_AIR_W = 0.0
        #   REW_GUARD         보상 지킴 (README 99-27) — False = 끔(기본). 켜면 rsl_rl PPO 가 받는 한 걸음의 보상에서 무한대 · NaN → 0 · ±10 넘으면 자름
        #     (go2_guard.py · 그 학습 과정 안에서만). 왜: 99U5b 3164번째에 returns 무한대로 학습이 무너짐 (99-26). 첫머리에 "[보상 지킴] 켬" 줄.
        REW_GUARD = False
        if REW_GUARD:
            from .go2_guard import install as _guard_install
            _guard_install()
        #   OBS_GUARD         관측 지킴 (README 99-93) — False = 끔(기본). 켜면 rsl_rl PPO 가 받는 관측의 무한대 · NaN → 0 · ±100 넘으면 자르고,
        #     관측이나 보상이 비정상인 마리는 보상 0 · 끝난 판으로 (go2_guard.py 의 install_obs · 그 학습 과정 안에서만).
        #     왜: 한 마리의 물리가 터지면 가치 망이 폭주해 학습이 무너짐 (99U5b · 99P5a · 99N5c 둘 · 99-91). 첫머리에 "[관측 지킴] 켬" 줄.
        OBS_GUARD = False
        if OBS_GUARD:
            from .go2_guard import install_obs as _obs_guard_install
            _obs_guard_install()
        if STILL_AIR_W and not SCRATCH99:
            raise ValueError("STILL_AIR_W 는 SCRATCH99 = True 와 함께만 씁니다 (README 99-22)")
        #   AIRVAR_W          걸음 고르기 벌 (README 99-31) — 걷는 개의 네 발 공중 · 디딘 시간 분산의 무게 · 0.0 = 끔(기본).
        #     왜: 99U 세 씨앗 모두 7a (걸음 수 쏠림) 에서 걸림 (99-30). Isaac Lab Spot 레시피의 air_time_variance (무게 -1.0) 와 같은 셈 + 걷는 개만.
        #     SCRATCH99 와 함께만 · 다른 새 벌처럼 SCRATCH99_RAMP 번째에 올림. 첫머리에 "[걸음 고르기 벌] …" 줄 둘.
        AIRVAR_W = 0.0
        if AIRVAR_W and not SCRATCH99:
            raise ValueError("AIRVAR_W 는 SCRATCH99 = True 와 함께만 씁니다 (README 99-31)")
        #   EDGE99            단 끝 멈춤 (README 99-47) — False = 끔(기본). 켜면 명령이 GuideScratchAEdgeVelocityCommand:
        #     오르다 앞발이 참에 오르고 뒷발이 아래 단에 남은 때 (눈의 바닥으로 셈), 걷는 개의 절반이 1~3초 섰다가 같은 명령으로 다시 감.
        #     왜: 99V5b 가 그 자세에서 스스로 굳고 다시 못 감 (99-35 · 37 · 39). 99A (SCRATCH99_B = False) 와 함께만. 첫머리에 "[단 끝 멈춤] …" 줄.
        EDGE99 = False
        if EDGE99 and not SCRATCH99:
            raise ValueError("EDGE99 는 SCRATCH99 = True 와 함께만 씁니다 (README 99-47)")
        #   EDGE_ALL99        단 끝 멈춤을 매번 (README 99-95) — False = 끔(기본). 켜면 명령이 GuideScratchAEdgeAllVelocityCommand (EDGE_P 0.5 → 1.0).
        #     왜: 99N 이 2층 층 계단참 들머리에서 RR 만 한 칸 아래에 남긴 채 굳음 (99-94). EDGE99 와 함께 · DOWN99 없이만.
        EDGE_ALL99 = False
        #   PRACTICE99        어색한 자세에서 다시 가는 연습 셋 (README 99-107) — False = 끔(기본). 켜면 명령이 GuideScratchAEdgeAllPracticeVelocityCommand:
        #     ① 다리 힘 빼기 (뒷다리 하나 강성 ×0.15 · 0.5~1.5초) ② 자세 넣기 (뒷다리 하나 목표를 편 자세로 0.5~1.0초) ③ 걸친 자세 되감기 (단 끝에서 느린 상태로 다시 시작 · 0.25).
        #     EDGE_ALL99 와 함께만. 첫머리에 "[연습 99] …" 줄.
        PRACTICE99 = False
        #   NEWTERRAIN99      새 학습 지형 두 조각 (README 99-115) — 꺾인 계단 몫 (0.22 + 0.22) 의 절반을 switch2 (층 계단참에서 다음 층으로 · 오르기 · 내려가기) 와
        #                     lobby (1층 들머리 · 오르기 · 내려가기) 에 나눔 · 길잡이 · 승급은 guide_mix_command.py 의 _path_guide. False = 끔(기본).
        #     왜: 지금까지 굳은 자리는 대부분 학습 지형에 없는 두 꼴 (99-113). 99A (SCRATCH99_B = False) 와 함께만. 첫머리에 "[새 지형 99-115] …" · "[길 따라 99-115] …" 줄.
        NEWTERRAIN99 = False
        #   EVAL99            학습 세상 안에서 재기 (README 99-119 · 학습에는 안 씀) — "stairs20" = 지형을 오르는 피라미드 셋 + 꺾인 계단 오르기 · 단 0.20 m 고정.
        #                     sim\train99.ps1 -EvalOnly 가 그 정책의 학습 스위치와 함께 켬 · "" = 끔(기본). 첫머리에 "[실험실 재기 99-119] 지형 …" 줄.
        EVAL99 = ""
        if NEWTERRAIN99 and not (SCRATCH99 and not SCRATCH99_B):
            raise ValueError("NEWTERRAIN99 는 SCRATCH99 = True · SCRATCH99_B = False (99A) 와 함께만 씁니다 (README 99-115)")
        if PRACTICE99 and not EDGE_ALL99:
            raise ValueError("PRACTICE99 는 EDGE_ALL99 = True 와 함께만 씁니다 (README 99-107)")
        #   STILL_V_W         서 있기 몸통 벌 (README 99-55) — 명령이 거의 0 인 개의 몸통 수평 빠르기 (m/s) 의 무게 · 0.0 = 끔(기본).
        #     왜: 99W5b 는 일곱 가운데 꼼지락 (4) 하나만 못 지남 (99-54). 97 의 stand_still_speed (−1 · 판 전체 −0.01) 와 같은 셈 · 훨씬 세게.
        #     SCRATCH99 와 함께만 · 다른 새 벌처럼 SCRATCH99_RAMP 번째에 올림. 첫머리에 "[서기 몸통 벌] …" 줄 둘.
        STILL_V_W = 0.0
        #   DOWN99            내려가다 멈춤 (README 99-58) — False = 끔(기본). 켜면 명령이 GuideScratchAEdgeDownVelocityCommand:
        #     99W 의 단 끝 멈춤 + 내려가는 계단 위 (앞 바닥이 뒤보다 8 cm 넘게 낮음) 의 걷는 개가 초마다 0.25 몫으로 1~3초 섰다가 다시 감.
        #     왜: 꼼지락은 주로 내려가기 기다림 · 거의 늘 아래쪽으로 (99-57). EDGE99 와 함께만. 첫머리에 "[내려가다 멈춤] …" 줄.
        DOWN99 = False
        #   STOP_V_W          멈추는 순간 벌 (README 99-61) — 명령이 걷기 → 거의 0 이 된 뒤 1초 동안의 몸통 수평 빠르기 (m/s) 의 무게 · 0.0 = 끔(기본).
        #     왜: 99Y 의 꼼지락은 "멈추는 순간 아래로 밀림" 이 정함 (99-59) · 99Y5c 는 참에 막 들어서 멈추다 뒤집힘 (99-60).
        #     SCRATCH99 와 함께만 · 다른 새 벌처럼 SCRATCH99_RAMP 번째에 올림. 첫머리에 "[멈추는 순간 벌] …" 줄 둘.
        STOP_V_W = 0.0
        #   REAR_KNEE_W       뒷무릎 펴짐 벌 (README 99-98) — 뒤 종아리 관절이 −1.05 rad (무릎 안쪽 약 120°) 보다 펴진 만큼 (rad) 의 무게 · 0.0 = 끔(기본).
        #     왜: 99No5c · 99Eo5c 의 2층 층 계단참 들머리 굳음 — RR 이 끝까지 펴진 다리로 한 칸 아래에 남음 (99-97). 다른 새 벌과 같이 SCRATCH99_RAMP 번째에 올림.
        #     SCRATCH99 와 함께만. 첫머리에 "[뒷무릎 펴짐 벌] …" 줄 둘.
        REAR_KNEE_W = 0.0
        if REAR_KNEE_W and not SCRATCH99:
            raise ValueError("REAR_KNEE_W 는 SCRATCH99 = True 와 함께만 씁니다 (README 99-98)")
        #   REAR_STANCE_W     뒷발 오래 디딤 벌 (README 99-111) — 걷는 개의 뒷발 둘이 1초 넘게 디딘 만큼 (초 · 1초에서 자름 · 멈추라는 동안은 안 셈) 의 무게 · 0.0 = 끔(기본).
        #     왜: 99Eok5c 넓은 시험의 멈춘 두 판 — 2층 층 계단참 들머리에서 RR 이 단에 남은 채 섬 · 7a′ 뒤 짝 1.14 (99-110). 다른 새 벌과 같이 SCRATCH99_RAMP 번째에 올림.
        #     SCRATCH99 와 함께만. 첫머리에 "[뒷발 오래 디딤 벌] …" 줄 둘.
        REAR_STANCE_W = 0.0
        if REAR_STANCE_W and not SCRATCH99:
            raise ValueError("REAR_STANCE_W 는 SCRATCH99 = True 와 함께만 씁니다 (README 99-111)")
        if STOP_V_W and not SCRATCH99:
            raise ValueError("STOP_V_W 는 SCRATCH99 = True 와 함께만 씁니다 (README 99-61)")
        if DOWN99 and not EDGE99:
            raise ValueError("DOWN99 는 EDGE99 = True 와 함께만 씁니다 (README 99-58)")
        if EDGE_ALL99 and (not EDGE99 or DOWN99):
            raise ValueError("EDGE_ALL99 는 EDGE99 = True 와 함께 · DOWN99 없이만 씁니다 (README 99-95)")
        if STILL_V_W and not SCRATCH99:
            raise ValueError("STILL_V_W 는 SCRATCH99 = True 와 함께만 씁니다 (README 99-55)")
        if SYM99:
            if not SCRATCH99:
                raise ValueError("SYM99 는 SCRATCH99 = True 와 함께만 씁니다 (README 99-13)")
            from .go2_symmetry import install as _sym_install
            _sym_install()
            print("[대칭 99] 켬 — 왼 ↔ 오른을 비춘 경험을 더해 배움 (README 99-13)", flush=True)
        if SCRATCH99 and (MOVE_MIX or SWITCH_STAIRS or PAUSE_GO or TREAD_MIX):
            raise ValueError("SCRATCH99 는 MOVE_MIX · SWITCH_STAIRS · PAUSE_GO · TREAD_MIX 와 같이 못 씁니다 (README 99-1)")
        if SWITCH_STAIRS and not (MOVE_MIX and MIX_HOLD_LEVEL and TREAD_MIX and DOWN_SHARE):
            raise ValueError("SWITCH_STAIRS 는 MOVE_MIX · MIX_HOLD_LEVEL · TREAD_MIX · DOWN_SHARE 와 함께만 씁니다 (README 83-1)")
        if MIX_SHARP:
            if not MOVE_MIX:
                raise ValueError("MIX_SHARP 는 MOVE_MIX = True 와 함께만 씁니다 (README 78-3)")
            _trk = self.rewards.track_lin_vel_xy_exp
            _trk.func = GUIDE_MIX_REWARD
            _trk.params = dict(_trk.params, std_mix=MIX_SHARP ** 0.5)
        if STAIRS_40 or FINE_TUNE_STAIRS:
            import copy
            _tg = copy.deepcopy(self.scene.terrain.terrain_generator)
            _tg.sub_terrains["pyramid_stairs"].proportion = 0.10
            _tg.sub_terrains["pyramid_stairs_inv"].proportion = 0.40
            _tg.sub_terrains["boxes"].proportion = 0.20
            _tg.sub_terrains["random_rough"].proportion = 0.20
            _tg.sub_terrains["hf_pyramid_slope"].proportion = 0.05
            _tg.sub_terrains["hf_pyramid_slope_inv"].proportion = 0.05
            if DOWN_SHARE:
                _tg.sub_terrains["pyramid_stairs"].proportion = float(DOWN_SHARE)
                _tg.sub_terrains["pyramid_stairs_inv"].proportion = 0.50 - float(DOWN_SHARE)
                print(f"[내려가기 몫] 내려가는 계단 {DOWN_SHARE:.2f} · 오르는 계단 {0.50 - DOWN_SHARE:.2f}", flush=True)
            if SWITCH_STAIRS:                       # 83-1: 피라미드 계단에서 0.10 씩 떼어 꺾인 계단으로
                _tg.sub_terrains["pyramid_stairs"].proportion -= 0.10
                _tg.sub_terrains["pyramid_stairs_inv"].proportion -= 0.10
            if FINE_TUNE_STAIRS:
                _tg.sub_terrains["pyramid_stairs"].step_height_range = (0.13, 0.23)
                _tg.sub_terrains["pyramid_stairs_inv"].step_height_range = (0.13, 0.23)
            if TREAD_MIX:
                import numpy as _np
                _split = ("pyramid_stairs", "pyramid_stairs_inv")
                _sub = {}
                for _nm in _split:                      # 순서를 지킵니다 — 열은 이 순서대로 채워집니다
                    _base = _tg.sub_terrains[_nm]
                    for _w in TREAD_MIX:
                        _c = copy.deepcopy(_base)
                        _c.step_width = float(_w)
                        _c.proportion = _base.proportion / len(TREAD_MIX)
                        _sub[f"{_nm}_w{int(round(_w * 100))}"] = _c
                for _nm, _c in _tg.sub_terrains.items():
                    if _nm not in _split:
                        _sub[_nm] = _c
                if SWITCH_STAIRS:                   # 83-1: 맨 끝에 (열은 이 순서대로 채워짐)
                    _sub["switch_up"] = SwitchStairsTerrainCfg(proportion=0.10, start="bottom")
                    _sub["switch_down"] = SwitchStairsTerrainCfg(proportion=0.10, start="top")
                _tg.sub_terrains = _sub
                _tg.num_cols = 60
                _pr = _np.array([_c.proportion for _c in _sub.values()], dtype=float)
                _pr /= _pr.sum()
                _ix = [int(_np.min(_np.where(_i / _tg.num_cols + 0.001 < _np.cumsum(_pr))[0])) for _i in range(_tg.num_cols)]
                _names = list(_sub.keys())
                print("[디딤 섞기] 열 " + str(_tg.num_cols) + " · " + " · ".join(
                    f"{_n} {_ix.count(_k)}열 (디딤 {getattr(_sub[_n], 'step_width', '-')} · 높이 {getattr(_sub[_n], 'step_height_range', '-')})"
                    if _n.startswith("pyramid") else f"{_n} {_ix.count(_k)}열" for _k, _n in enumerate(_names)), flush=True)
            self.scene.terrain.terrain_generator = _tg
        if SCRATCH99:                               # 99-1: 지형 · 명령 · 상을 한꺼번에
            import copy
            import numpy as _np
            from isaaclab.managers import RewardTermCfg as _RT99
            from isaaclab.managers import SceneEntityCfg as _SE99
            from isaaclab.utils.string import ResolvableString as _RS99
            _tg = copy.deepcopy(self.scene.terrain.terrain_generator)
            _old = _tg.sub_terrains
            _sub = {}
            for _nm in ("pyramid_stairs", "pyramid_stairs_inv"):
                for _w in (0.24, 0.27, 0.29):
                    _c = copy.deepcopy(_old[_nm])
                    _c.step_width, _c.step_height_range, _c.proportion = _w, SCRATCH99_H, 0.06
                    _sub[f"{_nm}_w{int(round(_w * 100))}"] = _c
            _sub["boxes"] = copy.deepcopy(_old["boxes"]); _sub["boxes"].proportion = 0.10
            _sub["random_rough"] = copy.deepcopy(_old["random_rough"]); _sub["random_rough"].proportion = 0.10
            _pp = 0.5 if SCRATCH99_B else 0.0
            _sub["switch_up"] = SwitchStairsTerrainCfg(proportion=0.22, start="bottom", pillar_p=_pp, step_height_range=SCRATCH99_H)
            _sub["switch_down"] = SwitchStairsTerrainCfg(proportion=0.22, start="top", pillar_p=_pp, step_height_range=SCRATCH99_H)
            if NEWTERRAIN99:                    # 99-115: 꺾인 계단 몫의 절반을 새 두 조각에
                _sub["switch_up"].proportion = _sub["switch_down"].proportion = 0.11
                _sub["switch2_up"] = Switch2StairsTerrainCfg(proportion=0.06, start="bottom", step_height_range=SCRATCH99_H)
                _sub["switch2_down"] = Switch2StairsTerrainCfg(proportion=0.06, start="top", step_height_range=SCRATCH99_H)
                _sub["lobby_up"] = LobbyStairsTerrainCfg(proportion=0.05, start="bottom", step_height_range=SCRATCH99_H)
                _sub["lobby_down"] = LobbyStairsTerrainCfg(proportion=0.05, start="top", step_height_range=SCRATCH99_H)
            if EVAL99 == "stairs20":            # 99-119: 학습 세상 안에서 재기 — 오르는 조각만 · 단 높이 0.20 m 고정
                _sub = {_k: copy.deepcopy(_sub[_k]) for _k in ("pyramid_stairs_inv_w24", "pyramid_stairs_inv_w27", "pyramid_stairs_inv_w29", "switch_up")}
                for _c in _sub.values():
                    _c.step_height_range, _c.proportion = (0.20, 0.20), 0.25
                print("[실험실 재기 99-119] 지형: " + " · ".join(_sub.keys()) + " · 단 높이 0.20 m 고정 · 학습 안 함 (README 99-119)", flush=True)
            elif EVAL99:
                raise ValueError(f"EVAL99 는 \"\" 또는 \"stairs20\" 만 됩니다 (지금 {EVAL99!r} · README 99-119)")
            _tg.sub_terrains = _sub
            _tg.num_cols = 60
            _pr = _np.array([_c.proportion for _c in _sub.values()], dtype=float)
            _pr /= _pr.sum()
            _ix = [int(_np.min(_np.where(_i / _tg.num_cols + 0.001 < _np.cumsum(_pr))[0])) for _i in range(_tg.num_cols)]
            self.scene.terrain.terrain_generator = _tg
            print("[처음부터 99] 지형 열 60 · " + " · ".join(f"{_n} {_ix.count(_k)}열" for _k, _n in enumerate(_sub.keys()))
                  + f" · 계단 높이 {SCRATCH99_H[0]:g}~{SCRATCH99_H[1]:g} · 기둥 {_pp:g} · 판 {'99B' if SCRATCH99_B else '99A'}", flush=True)
            if NEWTERRAIN99:
                print("[새 지형 99-115] " + " · ".join(f"{_n} {_ix.count(_k)}열" for _k, _n in enumerate(_sub.keys()) if _n.startswith(("switch", "lobby")))
                      + " · switch2 = 층 계단참에서 다음 층으로 · lobby = 1층 들머리 (README 99-114 · 99-115)", flush=True)
            if EDGE99 and SCRATCH99_B:
                raise ValueError("EDGE99 는 99A (SCRATCH99_B = False) 와 함께만 씁니다 (README 99-47)")
            self.commands.base_velocity.class_type = _RS99(GUIDE_SCRATCH_CLASS if SCRATCH99_B else ((GUIDE_SCRATCH_AED_CLASS if DOWN99 else ((GUIDE_SCRATCH_AEAP_CLASS if PRACTICE99 else GUIDE_SCRATCH_AEA_CLASS) if EDGE_ALL99 else GUIDE_SCRATCH_AE_CLASS)) if EDGE99 else GUIDE_SCRATCH_A_CLASS))
            self.commands.base_velocity.ranges.lin_vel_y = (-0.2, 0.2)
            _scratch_goal = {"feet_stumble": STUMBLE_W, "ang_vel_xy_l2": -0.15,
                             "action_rate_l2": 2.0 * self.rewards.action_rate_l2.weight, "feet_slide": -0.25}       # 목표 무게 (99-1)
            _tiny = -1e-6                       # 99-8: 올리기 전 — 0 이면 상 관리자가 항을 아예 안 셈하므로 아주 작게 (줄 · 로그가 나오게)
            self.rewards.feet_stumble = _RT99(func=GUIDE_STUMBLE, weight=(_tiny if SCRATCH99_RAMP else STUMBLE_W),
                                              params={"sensor_cfg": _SE99("contact_forces", body_names=[".*_foot", ".*_calf"]), "threshold": 30.0})
            if not SCRATCH99_RAMP:
                self.rewards.ang_vel_xy_l2.weight = _scratch_goal["ang_vel_xy_l2"]
                self.rewards.action_rate_l2.weight = _scratch_goal["action_rate_l2"]
            self.rewards.feet_slide = _RT99(func=vel_mdp.feet_slide, weight=(_tiny if SCRATCH99_RAMP else -0.25),
                                            params={"sensor_cfg": _SE99("contact_forces", body_names=".*_foot"),
                                                    "asset_cfg": _SE99("robot", body_names=".*_foot")})
            if STILL_JV_W:                      # 99-20: 서 있기 관절 벌 — 다른 새 벌과 같이 SCRATCH99_RAMP 번째에 올림
                self.rewards.stand_still_jvel = _RT99(func=GUIDE_STILL_JV, weight=(_tiny if SCRATCH99_RAMP else STILL_JV_W),
                                                      params={"command_name": "base_velocity", "threshold": 0.05})
                _scratch_goal["stand_still_jvel"] = STILL_JV_W
                print(f"[서기 관절 벌] stand_still_jvel 무게 {STILL_JV_W:g} · "
                      + (f"{SCRATCH99_RAMP}번째에 올림" if SCRATCH99_RAMP else "처음부터") + " (README 99-20)", flush=True)
            if STILL_AIR_W:                     # 99-22: 서 있기 발 디딤 벌 — 다른 새 벌과 같이 SCRATCH99_RAMP 번째에 올림
                self.rewards.stand_still_air = _RT99(func=GUIDE_STILL_AIR, weight=(_tiny if SCRATCH99_RAMP else STILL_AIR_W),
                                                     params={"command_name": "base_velocity", "threshold": 0.05, "force": 1.0,
                                                             "sensor_cfg": _SE99("contact_forces", body_names=".*_foot")})
                _scratch_goal["stand_still_air"] = STILL_AIR_W
                print(f"[서기 발 디딤 벌] stand_still_air 무게 {STILL_AIR_W:g} · "
                      + (f"{SCRATCH99_RAMP}번째에 올림" if SCRATCH99_RAMP else "처음부터") + " (README 99-22)", flush=True)
            if AIRVAR_W:                        # 99-31: 걸음 고르기 벌 — 다른 새 벌과 같이 SCRATCH99_RAMP 번째에 올림
                self.rewards.feet_air_var = _RT99(func=GUIDE_AIR_VAR, weight=(_tiny if SCRATCH99_RAMP else AIRVAR_W),
                                                  params={"command_name": "base_velocity", "threshold": 0.05, "clip": 0.5,
                                                          "sensor_cfg": _SE99("contact_forces", body_names=".*_foot")})
                _scratch_goal["feet_air_var"] = AIRVAR_W
                print(f"[걸음 고르기 벌] feet_air_var 무게 {AIRVAR_W:g} · "
                      + (f"{SCRATCH99_RAMP}번째에 올림" if SCRATCH99_RAMP else "처음부터") + " (README 99-31)", flush=True)
            if STOP_V_W:                        # 99-61: 멈추는 순간 벌 — 다른 새 벌과 같이 SCRATCH99_RAMP 번째에 올림
                self.rewards.stop_transient = _RT99(func=GUIDE_STOP_V, weight=(_tiny if SCRATCH99_RAMP else STOP_V_W),
                                                    params={"command_name": "base_velocity", "threshold": 0.05, "window": 1.0})
                _scratch_goal["stop_transient"] = STOP_V_W
                print(f"[멈추는 순간 벌] stop_transient 무게 {STOP_V_W:g} · 1초 · "
                      + (f"{SCRATCH99_RAMP}번째에 올림" if SCRATCH99_RAMP else "처음부터") + " (README 99-61)", flush=True)
            if STILL_V_W:                       # 99-55: 서 있기 몸통 벌 — 다른 새 벌과 같이 SCRATCH99_RAMP 번째에 올림
                self.rewards.stand_still_vel = _RT99(func=GUIDE_STILL_V, weight=(_tiny if SCRATCH99_RAMP else STILL_V_W),
                                                     params={"command_name": "base_velocity", "threshold": 0.05})
                _scratch_goal["stand_still_vel"] = STILL_V_W
                print(f"[서기 몸통 벌] stand_still_vel 무게 {STILL_V_W:g} · "
                      + (f"{SCRATCH99_RAMP}번째에 올림" if SCRATCH99_RAMP else "처음부터") + " (README 99-55)", flush=True)
            if REAR_KNEE_W:                     # 99-98: 뒷무릎 펴짐 벌 — 다른 새 벌과 같이 SCRATCH99_RAMP 번째에 올림
                self.rewards.rear_knee_straight = _RT99(func=GUIDE_REAR_KNEE, weight=(_tiny if SCRATCH99_RAMP else REAR_KNEE_W),
                                                        params={"threshold": -1.05, "asset_cfg": _SE99("robot", joint_names=["RL_calf_joint", "RR_calf_joint"])})
                _scratch_goal["rear_knee_straight"] = REAR_KNEE_W
                print(f"[뒷무릎 펴짐 벌] rear_knee_straight 무게 {REAR_KNEE_W:g} · 문턱 -1.05 rad · "
                      + (f"{SCRATCH99_RAMP}번째에 올림" if SCRATCH99_RAMP else "처음부터") + " (README 99-98)", flush=True)
            if REAR_STANCE_W:                   # 99-111: 뒷발 오래 디딤 벌 — 다른 새 벌과 같이 SCRATCH99_RAMP 번째에 올림
                self.rewards.rear_stance_long = _RT99(func=GUIDE_REAR_STANCE, weight=(_tiny if SCRATCH99_RAMP else REAR_STANCE_W),
                                                      params={"command_name": "base_velocity", "threshold": 1.0, "cap": 1.0, "cmd_threshold": 0.1,
                                                              "sensor_cfg": _SE99("contact_forces", body_names=["RL_foot", "RR_foot"])})
                _scratch_goal["rear_stance_long"] = REAR_STANCE_W
                print(f"[뒷발 오래 디딤 벌] rear_stance_long 무게 {REAR_STANCE_W:g} · 문턱 1초 · 자름 1초 · "
                      + (f"{SCRATCH99_RAMP}번째에 올림" if SCRATCH99_RAMP else "처음부터") + " (README 99-111)", flush=True)
            print(f"[처음부터 99] 상 · 발 걸림 {STUMBLE_W:g} · 끄덕임 {_scratch_goal['ang_vel_xy_l2']:g} · 행동 급변 {_scratch_goal['action_rate_l2']:g} · 발 미끄럼 -0.25"
                  + (f" · {SCRATCH99_RAMP}번째에 올림 (그 전: 발 걸림 · 발 미끄럼 ≈0 · 끄덕임 {self.rewards.ang_vel_xy_l2.weight:g} · 행동 급변 {self.rewards.action_rate_l2.weight:g})" if SCRATCH99_RAMP else " · 처음부터"), flush=True)


        # ★ 정책의 눈만 가립니다 — 스캐너는 남겨둡니다 ★
        #   관측에서만 빼면 정책은 여전히 48차원(장님)이라 sim_go2.py 가
        #   그대로 읽고, 상을 셈할 때는 지형 높이를 쓸 수 있습니다.
        #   학습 중에만 쓰는 정보라 실기체와 상관없습니다.
        self.observations.policy.height_scan = None
        # self.scene.height_scanner 는 건드리지 않습니다.

        # 서 있으라고 말해줍니다 — 지형 높이를 뺀 키로.
        #   처음엔 이 항을 아예 뺐습니다. "거친 지형에서 세계 좌표 높이를
        #   목표로 삼으면 안 된다" 는 이유는 맞았는데, 빼고 나서 대신
        #   넣은 게 없었습니다. 그래서 정책이 배를 깔고 기었습니다
        #   (README 34-3 과 똑같은 일을 하루 만에 다시).
        from isaaclab.envs import mdp
        from isaaclab.managers import RewardTermCfg as RewTerm
        from isaaclab.managers import SceneEntityCfg

        self.rewards.base_height_l2 = RewTerm(
            func=mdp.base_height_l2,
            weight=-30.0,
            params={"target_height": 0.30,
                    "sensor_cfg": SceneEntityCfg("height_scanner")},
        )

        # ★ 다리를 꼬지 말라고 말해줍니다 (2026-09-21, README 40-12) ★
        #
        #   왜: 9/18 정책은 18 cm 턱을 넘었지만 **뒷다리가 판 내내 꼬여**
        #   있었습니다 (벌림 −1.22 rad, 쉴 때는 +0.20). 좌우 다리가 각각
        #   30~37도씩 가운데를 넘어가 있습니다. 시뮬레이터에서는 공짜인데
        #   (`unitree.py:155` `enabled_self_collisions=False` — 다리가 서로를
        #   통과합니다) **진짜 몸이라면 종아리끼리 부딪힙니다.**
        #   즉 그 18 cm 는 "Go2 가 18 cm 를 넘는다"는 증거가 못 됩니다.
        #   (※ 이 정책이 실기체로 갈 일은 원래 없습니다 — README 32-0 ·
        #     34-0. 문제는 배치가 아니라 결과가 **뜻이 있느냐**입니다.)
        #
        #   왜 그랬나: 상 열한 개 중 자세를 나무라는 항이 하나도 없었습니다.
        #     flat_orientation_l2  0.0  ·  dof_pos_limits  0.0
        #     관절이 기본 자세에서 벗어나는 것에 대한 항 — 없음
        #   부딪히지도 않고 나무라지도 않으면 안 쓸 이유가 없습니다.
        #   **정책은 잘못한 게 없습니다. 우리가 안 시켰습니다.**
        #
        #   대조군: NVIDIA 기본 정책은 같은 로봇·같은 물리에서 **안 꼽니다**
        #   (벌림 최소 앞 +0.220 · 뒤 +0.304). 꼬임은 환경의 성질이 아니라
        #   우리 상 설정의 산물입니다 (README 40-12-1).
        #
        #   무게를 −0.2 로 잡은 근거 (짐작이 아니라 셈):
        #     지금 힙 넷의 기본값 대비 벗어난 양의 합 ≈ 1.9 rad
        #       FL +0.33(기본 +0.1) · FR −0.37(−0.1) · RL −0.65(+0.1) · RR +0.52(−0.1)
        #     × 0.2 = 약 −0.37/걸음.  견줄 것은 track_lin_vel_xy_exp ≈ +1.38.
        #     → 추적 상의 **27%**. 무시 못 할 값이되 걷기를 덮지는 않습니다.
        #     너무 세면 개가 다리를 묶은 채 못 걷고, 너무 약하면 안 바뀝니다.
        #
        #   ⚠ 이 항은 **걸을 때 필요한 옆 움직임까지** 같이 벌합니다.
        #     천장이 15~18 cm 아래로 내려갈 수 있습니다. 그래도 이쪽이
        #     맞는 방향입니다 — 몸이 할 수 없는 걸음으로 넘은 18 cm 보다
        #     몸이 할 수 있는 걸음으로 넘은 15 cm 가 뜻이 있습니다.
        #   (2026-09-21 결과: 천장이 안 내려갔습니다 — 18 cm 를 넘습니다. README 41.)
        #   ⚠ 안 되면 다음 수(B안): 벗어남 전체가 아니라 **가운데를 넘는
        #     것만** 벌하는 항을 따로 짭니다 (relu(−벌림)). 이번 판 결과를
        #     보고 정합니다. 한 판에 하나씩.
        self.rewards.hip_deviation = RewTerm(
            func=mdp.joint_deviation_l1,
            weight=-0.2,
            params={"asset_cfg": SceneEntityCfg(
                "robot", joint_names=[".*_hip_joint"])},
        )

        # 광선을 187개 → 4개로 줄입니다.
        #   상은 이 값들의 **평균 하나**만 씁니다. 그런데 4096마리가
        #   357만 면짜리 지형에 187줄씩 쏘느라 초당 걸음이
        #   15만 → 2.7만으로 떨어졌습니다 (17분이 1시간 20분으로).
        #   기본: size [1.6, 1.0] · 간격 0.1 → 17 × 11 = 187
        #   우리: size [0.2, 0.2] · 간격 0.2 →  2 ×  2 = 4
        self.scene.height_scanner.pattern_cfg.resolution = 0.2
        self.scene.height_scanner.pattern_cfg.size = [0.2, 0.2]

        # ★ 멈춰 선 개의 비율을 찍습니다 (2026-09-18, README 40-7·40-11) ★
        #
        #   왜 필요한가: v2 의 학습 로그는 이랬습니다 —
        #       Mean episode length   1000/1000   (아무도 안 넘어짐)
        #       base_contact             3.7 %    (배를 안 깖)
        #       terrain_levels           4.62     (지형도 오름)
        #   셋 다 좋습니다. 그리고 그 정책은 10 cm 턱을 못 넘습니다.
        #   **가만히 서 있는 개도 이 셋이 전부 좋습니다.** 지금 지표로는
        #   막혀 선 개가 한 마리도 안 보입니다.
        #
        #   커리큘럼 항으로 답니다. 판이 끝날 때 불리고, 돌려준 값이
        #   Curriculum/<이름> 으로 그대로 찍히기 때문에 상을 건드리지 않고
        #   **보기만** 할 수 있습니다. (상에 넣으면 학습이 바뀝니다.)
        #
        #   ★ 통째로 갈아끼웁니다 — 항 순서 때문입니다 ★
        #     나중에 붙이면 terrain_levels 뒤로 가고, 그러면 원점이 이미
        #     옮겨진 뒤에 재게 되어 값이 전부 0 으로 나옵니다.
        #     (첫 판이 정확히 그랬습니다 — GuideCurriculumCfg 주석 참고)
        self.curriculum = (GuidePromoteCurriculumCfg() if GUIDE_PROMOTION
                           else GuideCurriculumCfg())
        if MIX_HOLD_LEVEL:                       # 82-4: 위에서 갈아끼운 뒤에 함수만 바꿈 (항 순서 · 이름은 그대로)
            if GUIDE_PROMOTION:
                raise ValueError("MIX_HOLD_LEVEL 은 GUIDE_PROMOTION = False 일 때만 씁니다 (terrain_levels_vel 을 본뜸 · README 82-4)")
            self.curriculum.terrain_levels.func = GUIDE_MIX_HOLD
        if SWITCH_STAIRS or SCRATCH99:           # 83-1: 눈금자 switch_prog 를 더한 묶음으로 갈아끼움 (terrain_levels 는 길 따라 · 섞인 개 그대로)
            self.curriculum = GuideSwitchCurriculumCfg()
            if SCRATCH99 and NEWTERRAIN99:      # 99-115: 새 두 조각의 눈금자 셋 (보기만 · 값은 terrain_levels 가 원점을 옮기기 전에 셈해 둠)
                self.curriculum.path_prog = CurrTerm(func=GUIDE_PATH_PROG)
                self.curriculum.path_pass = CurrTerm(func=GUIDE_PATH_PASS)
                self.curriculum.path_level = CurrTerm(func=GUIDE_PATH_LEVEL)
            if SCRATCH99 and SCRATCH99_RAMP:     # 99-8: 새 벌 넷을 SCRATCH99_RAMP 번째에 목표 무게로
                for _tn, _tw in _scratch_goal.items():
                    setattr(self.curriculum, f"ramp_{_tn}", CurrTerm(func=GUIDE_RAMP, params={"term_name": _tn, "weight": float(_tw), "at_iter": int(SCRATCH99_RAMP)}))
            # 83-3: 접촉 패치 버퍼를 늘림 — 83 의 학습은 내내 "Patch buffer overflow" (접촉을 잃음) 였다
            _ph = self.sim.physics
            _set = 0
            for _c in [_ph] + [getattr(_ph, _n, None) for _n in ("default", "physx")]:
                if _c is not None and hasattr(_c, "gpu_max_rigid_patch_count"):
                    _c.gpu_max_rigid_patch_count = SWITCH_PATCH_COUNT
                    _set += 1
            print(f"[접촉 버퍼] gpu_max_rigid_patch_count = {SWITCH_PATCH_COUNT} ({_set}곳) · README 83-3", flush=True)

# ─────────────────────────────────────────────────────────────
#  ★ 눈을 줍니다 — Isaac-Velocity-Rough-Unitree-Go2-GuideSee-v0 (2026-10-06, README 48) ★
#
#  왜: 눈 없는 정책은 이어 학습으로 18 cm 계단을 오르내리지만 평지에서 +14 ~ +20도
#  숙이고 걷습니다 (46-3). 수평 벌로는 못 고쳤습니다 — 벌을 받으면서도 숙임이 돌아왔고
#  계단을 잃었습니다 (47-3). 짐작: 언제 계단이 나올지 모르니 늘 대비하는 자세.
#  맞다면 계단이 오는 것을 **알려줘야** 고쳐집니다.
#
#  바꾸는 것은 하나 — 관측에 높이 스캔 65점을 붙입니다 (48 → 113칸).
#  상 · 지형 · 승급 · 명령은 UnitreeGo2GuideRoughEnvCfg 그대로 (스위치도 그대로 따라옵니다).
#
#  ★ 스캐너를 **따로 하나 더** 답니다 ★
#    원래 것(height_scanner)은 키 상(base_height_l2)이 평균을 내는 데 쓰고 있고,
#    그래서 발밑 0.2 × 0.2 m · 4점으로 줄여 두었습니다. 그것을 넓히면 **상이 바뀝니다.**
#    정책이 보는 것은 see_scanner 로 따로 둡니다.
#      격자  x −0.6~+0.6 · y −0.2~+0.2 · 간격 0.1 → 13 × 5 = 65점
#      자리  몸통에서 앞으로 +0.3 → 앞뒤 −0.3 ~ +0.9 m · 좌우 ±0.2 m
#            (디딤 0.30 인 계단이 세 칸 미리 보입니다. 뒤는 뒷발 자리까지.)
#      방향  yaw 만 따라감 (몸이 기울어도 격자는 수평) — 원래 것과 같음
#      값    몸통 z − 바닥 z − 0.5 · 잡음 ±0.1 · −1~+1 로 자름 — 기본 설정과 같음
#    기본 설정(187점 · 앞뒤 ±0.8 · 좌우 ±0.5)보다 작게 잡았습니다 — 광선이 많을수록
#    학습이 느립니다 (위 "광선을 187개 → 4개로" 주석).
#
#  ★ sim_go2.py 가 **같은 값**을 셈해서 줘야 합니다 ★
#    격자 · 순서 · 값의 식을 바꾸면 sim_go2.py 의 SEE_* 와 see_scan() 도 같이 바꿉니다.
#    맞는지는 scan_check.py 로 잽니다 (README 48-2).
# ─────────────────────────────────────────────────────────────
@configclass
class UnitreeGo2GuideSeeEnvCfg(UnitreeGo2GuideRoughEnvCfg):
    def __post_init__(self):
        super().__post_init__()
        from isaaclab.envs import mdp
        from isaaclab.managers import ObservationTermCfg as ObsTerm
        from isaaclab.managers import SceneEntityCfg
        from isaaclab.sensors import RayCasterCfg, patterns
        from isaaclab.utils.noise import UniformNoiseCfg as Unoise

        # ─── 스위치 (README 80-1) ───
        #   REAR_EYE   뒤 눈 — False = 끔(기본 · 65점 · 앞뒤 −0.3~+0.9 그대로)
        #              True  = 격자 x −0.9~+0.9 (19) · 앞으로 0 → 앞뒤 −0.9 ~ +0.9 m · 19 × 5 = 95점 (정책 입력 143)
        #              순서는 그대로 y 바깥 · x 안쪽 → 옛 65점의 (iy, ix) 는 새 자리 iy·19 + ix + 6.
        #              ⚠ 65점 정책 (2600 등) 에 이것만 켜면 입력 칸 수가 안 맞아 못 불러옵니다 —
        #                rear_warm.py 로 만든 체크포인트 (뒤 30칸이 0 인 2600w) 와 같이 씁니다.
        #              ⚠ sim_go2.py 는 정책 입력 143 을 보고 스스로 95점을 줍니다 (뒤 30점은 지형만).
        REAR_EYE = False
        _see_size, _see_fwd = ([1.8, 0.4], 0.0) if REAR_EYE else ([1.2, 0.4], 0.3)
        if REAR_EYE:
            print("[뒤 눈] 95점 · 앞뒤 −0.9~+0.9 · 좌우 ±0.2 · 정책 입력 143 (README 80-1)")

        self.scene.see_scanner = RayCasterCfg(
            prim_path="{ENV_REGEX_NS}/Robot/base",
            offset=RayCasterCfg.OffsetCfg(pos=(_see_fwd, 0.0, 20.0)),
            ray_alignment="yaw",
            pattern_cfg=patterns.GridPatternCfg(resolution=0.1, size=_see_size),
            debug_vis=False,
            mesh_prim_paths=["/World/ground"],
        )
        self.scene.see_scanner.update_period = self.decimation * self.sim.dt

        # 부모가 None 으로 지운 자리에 다시 넣습니다 — 자리가 맨 끝 그대로입니다.
        self.observations.policy.height_scan = ObsTerm(
            func=mdp.height_scan,
            params={"sensor_cfg": SceneEntityCfg("see_scanner")},
            noise=Unoise(n_min=-0.1, n_max=0.1),
            clip=(-1.0, 1.0),
        )


class UnitreeGo2GuideRoughEnvCfg_PLAY(UnitreeGo2GuideRoughEnvCfg):
    def __post_init__(self) -> None:
        super().__post_init__()
        self.scene.num_envs = 50
        self.scene.env_spacing = 2.5
        self.observations.policy.enable_corruption = False
        self.events.base_external_force_torque = None
        self.events.push_robot = None

        # ─── 구경용으로만 고칩니다 (2026-09-18, README 40) ───
        #   학습 설정은 위 클래스 그대로입니다. 여기만 바꿉니다.
        #
        #   왜: --viz kit 으로 봤더니 개 몇 마리가 가만히 서 있었습니다.
        #       고장이 아니라 **서 있으라고 시킨 개들**이었습니다
        #       (rel_standing_envs = 0.15 → 32마리 중 다섯쯤).
        #       게다가 명령 주기를 20초로 늘려놔서, 한 번 서면 한 판
        #       내내 서 있습니다. 학습에는 해롭지 않지만 구경은 망칩니다.
        self.commands.base_velocity.rel_standing_envs = 0.0

        #   그리고 가야 할 방향이 −π~π 무작위라 판이 시작될 때마다
        #   제자리에서 도는 시간이 깁니다. 구경할 때는 다 같은 쪽을
        #   보고 걸어야 계단을 오르는지 안 오르는지가 보입니다.
        self.commands.base_velocity.ranges.heading = (-0.3, 0.3)

        #   빠른 쪽만 시켜서 실제로 전진하게 합니다 (학습 범위는 0.2~0.5).
        self.commands.base_velocity.ranges.lin_vel_x = (0.5, 0.5)