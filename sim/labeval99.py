# labeval99.py — 99-119: 정책을 "학습 세상" (Isaac Lab 학습 환경) 안에서 잼 · 학습은 안 함 · 파일도 안 씀 (재는 줄만 찍음)
#   train99.ps1 -EvalOnly 가 flat_env_cfg.py 를 그 정책을 학습할 때의 스위치 + EVAL99 = "stairs20" 으로 바꿔 놓고 부릅니다:
#     isaaclab.bat -p sim\labeval99.py --task Isaac-Velocity-Rough-Unitree-Go2-GuideSee-v0 --headless --num_envs 512 --checkpoint <판>\model_4999.pt
#   지형 (EVAL99 = "stairs20"): 오르는 피라미드 셋 (디딤 0.24 · 0.27 · 0.29) + 꺾인 계단 오르기 · 단 높이 0.20 m 로 고정 (rig 의 계단과 같은 높이).
#   명령 · 관측 · 물리 · 판 길이 (20초) 는 학습과 같음. 판마다 (개마다) 처음 몸 높이에서 가장 높이 오른 양 · 놓인 자리에서 가장 멀리 간 거리 · 끝난 까닭을 셈.
#   찍는 줄: "[실험실 재기 99-119] …" (조각마다 · 모두) · 마지막에 "[실험실 재기 99-119] 끝".
import argparse
import contextlib
import importlib.metadata as metadata
import os
import sys

sys.path.insert(0, os.path.join(os.environ.get("ISAACLAB_PATH", r"C:\Users\user123\IsaacLab"), "scripts", "reinforcement_learning", "rsl_rl"))

import gymnasium as gym
import torch
from rsl_rl.runners import OnPolicyRunner

from isaaclab.envs import ManagerBasedRLEnvCfg
from isaaclab.utils.assets import retrieve_file_path

from isaaclab_rl.rsl_rl import RslRlBaseRunnerCfg, RslRlVecEnvWrapper, handle_deprecated_rsl_rl_cfg

import isaaclab_tasks  # noqa: F401
from isaaclab_tasks.utils import add_launcher_args, launch_simulation, setup_preset_cli
from isaaclab_tasks.utils.hydra import hydra_task_config

import cli_args  # isort: skip

parser = argparse.ArgumentParser(description="99-119: 학습 세상 안에서 정책 재기")
parser.add_argument("--num_envs", type=int, default=512)
parser.add_argument("--task", type=str, default=None)
parser.add_argument("--agent", type=str, default="rsl_rl_cfg_entry_point")
parser.add_argument("--seed", type=int, default=1)
parser.add_argument("--rounds", type=float, default=2.0, help="판 길이의 몇 배만큼 돌리나 (기본 2 = 개마다 판 두 번 안팎)")
parser.add_argument("--climb", type=float, default=0.8, help="'올랐다' 로 칠 높이 m (기본 0.8 = 20 cm 단 4칸)")
# 99-121: rig 와 다른 점을 하나씩 학습 세상에 넣어 봄
parser.add_argument("--rigcmd", action="store_true", help="명령을 rig 처럼: 앞으로 0.31 m/s 고정 · 옆 · 돌기 0 · 서기 · 멈춤 · 단 끝 멈춤 없음 (※ 99-122: 돌기 범위 0 때문에 꺾인 계단의 길잡이 돌기도 0 으로 잘림 — 고친 것은 --rigcmd2)")
parser.add_argument("--rigcmd2", action="store_true", help="99-123: --rigcmd 와 같되 돌기 범위를 학습 그대로 둠 (꺾인 계단의 길잡이 방향이 돌기 명령으로 살아남음) · 길잡이 없는 개의 돌기는 0")
parser.add_argument("--nonoise", action="store_true", help="관측 잡음을 끔 (rig 는 잡음 없이 줌)")
parser.add_argument("--implicit", action="store_true", help="관절을 rig 처럼 엔진 PD 로 (강성 25 · 감쇠 0.5 · 힘제한 23.5 · 학습은 DC 모터 흉내)")
cli_args.add_rsl_rl_args(parser)
add_launcher_args(parser)
args_cli, remaining_args = setup_preset_cli(parser)
sys.argv = [sys.argv[0]] + remaining_args
installed_version = metadata.version("rsl-rl-lib")


def _tt(x):
    return x.torch if hasattr(x, "torch") else x


@hydra_task_config(args_cli.task, args_cli.agent)
def main(env_cfg: ManagerBasedRLEnvCfg, agent_cfg: RslRlBaseRunnerCfg):
    with launch_simulation(env_cfg, args_cli):
        agent_cfg = cli_args.update_rsl_rl_cfg(agent_cfg, args_cli)
        agent_cfg = handle_deprecated_rsl_rl_cfg(agent_cfg, installed_version)
        env_cfg.scene.num_envs = args_cli.num_envs
        env_cfg.seed = args_cli.seed
        env_cfg.sim.device = args_cli.device if args_cli.device is not None else env_cfg.sim.device
        resume_path = retrieve_file_path(args_cli.checkpoint)
        var = []
        if args_cli.rigcmd and args_cli.rigcmd2:
            raise SystemExit("✖ --rigcmd 와 --rigcmd2 는 함께 쓰지 않음")
        if args_cli.rigcmd or args_cli.rigcmd2:
            c = env_cfg.commands.base_velocity
            ang0 = tuple(c.ranges.ang_vel_z)
            c.ranges.lin_vel_x, c.ranges.lin_vel_y = (0.31, 0.31), (0.0, 0.0)
            if args_cli.rigcmd:
                c.ranges.ang_vel_z = (0.0, 0.0)          # 99-121 판: 길잡이의 돌기까지 0 으로 잘림 (99-122 의 흠 · 그대로 둠)
            else:
                pass                                     # 99-123: 돌기 범위는 학습 그대로 · 뽑힌 돌기를 0 으로 하는 것은 환경을 만든 뒤 (아래)
            c.rel_standing_envs = 0.0
            if hasattr(c, "rel_heading_envs"):
                c.rel_heading_envs = 0.0
            import importlib
            gmc = importlib.import_module("isaaclab_tasks.manager_based.locomotion.velocity.config.go2.guide_mix_command")
            gmc.PAUSE_P = 0.0
            for nm in dir(gmc):
                cl = getattr(gmc, nm)
                if isinstance(cl, type):
                    for at in ("EDGE_P", "P_BACK", "P_SLOW", "SHIFT_P", "DOWN_RATE"):
                        if at in cl.__dict__:
                            setattr(cl, at, 0.0)
            var.append("rig 명령 (0.31 m/s · 멈춤 없음)" if args_cli.rigcmd else
                       f"rig 명령2 (0.31 m/s · 멈춤 없음 · 뽑힌 돌기 0 · 길잡이 돌기는 범위 {ang0} 안에서 살림)")
        if args_cli.nonoise:
            env_cfg.observations.policy.enable_corruption = False
            var.append("관측 잡음 끔")
        if args_cli.implicit:
            from isaaclab.actuators import ImplicitActuatorCfg
            old = env_cfg.scene.robot.actuators["base_legs"]
            env_cfg.scene.robot.actuators["base_legs"] = ImplicitActuatorCfg(
                joint_names_expr=list(old.joint_names_expr), stiffness=25.0, damping=0.5, effort_limit_sim=23.5, velocity_limit_sim=30.0)
            var.append(f"엔진 PD (옛 {type(old).__name__} → ImplicitActuatorCfg 25 · 0.5 · 23.5)")
        print("[실험실 재기 99-119] 변형: " + (" · ".join(var) if var else "없음 (학습 그대로)"), flush=True)
        env = gym.make(args_cli.task, cfg=env_cfg)
        if args_cli.rigcmd2:
            # 99-123 (고침): cfg 의 class_type 은 Isaac Lab 3.0 에서 글자 (ResolvableString) 라 클래스를 못 고침 → 만들어진 명령 항목 하나에만 덧씌움
            import types
            term = env.unwrapped.command_manager.get_term("base_velocity")
            orig = term._resample_command

            def _resample_zero_ang(self, env_ids, _orig=orig):
                _orig(env_ids)
                self.vel_command_b[env_ids, 2] = 0.0
            term._resample_command = types.MethodType(_resample_zero_ang, term)
            term.vel_command_b[:, 2] = 0.0                # 만들 때 이미 뽑힌 돌기도 지움 (길잡이 개는 다음 걸음에 heading 으로 다시 셈)
            print(f"[실험실 재기 99-119] rig 명령2 · 명령 항목 {type(term).__name__} 의 뽑기에 덧씌움 · 돌기 범위 {tuple(term.cfg.ranges.ang_vel_z)}", flush=True)
        env = RslRlVecEnvWrapper(env, clip_actions=agent_cfg.clip_actions)
        runner = OnPolicyRunner(env, agent_cfg.to_dict(), log_dir=None, device=agent_cfg.device)
        runner.load(resume_path)
        policy = runner.get_inference_policy(device=env.unwrapped.device)
        u = env.unwrapped
        dev = u.device
        n = u.num_envs
        # 개마다 지형 조각 (열 → 이름 · guide_mix_command 의 셈과 같음)
        import numpy as np
        tg = u.scene.terrain.cfg.terrain_generator
        names = list(tg.sub_terrains.keys())
        pr = np.array([c.proportion for c in tg.sub_terrains.values()], dtype=float)
        pr /= pr.sum()
        col_kind = [names[int(np.min(np.where(i / tg.num_cols + 0.001 < np.cumsum(pr))[0]))] for i in range(tg.num_cols)]
        types = u.scene.terrain.terrain_types.to(dev).long()
        kind_of_env = [col_kind[int(t)] for t in types.tolist()]
        hts = {k: getattr(c, "step_height_range", None) for k, c in tg.sub_terrains.items()}
        print(f"[실험실 재기 99-119] 시작 · 체크포인트 {resume_path} · 개 {n} · 조각 " + " · ".join(f"{k} {kind_of_env.count(k)}마리 (단 {hts[k]})" for k in names)
              + f" · 판 길이 {u.max_episode_length_s:g}초 · 돌림 {args_cli.rounds:g}배", flush=True)
        robot = u.scene["robot"]
        origins = u.scene.env_origins
        recs = []                                   # (조각, 오른 높이, 간 거리, 시간 다 됨?)
        steps = int(args_cli.rounds * u.max_episode_length)
        v4 = version_ge_4()
        with torch.inference_mode():
            obs = env.get_observations()
            pos = _tt(robot.data.root_pos_w)
            z0 = pos[:, 2].clone()
            zmax = pos[:, 2].clone()
            dmax = torch.zeros(n, device=dev)
            for t in range(steps):
                z0, zmax, dmax, obs = _step(env, policy, obs, robot, origins, z0, zmax, dmax, recs, kind_of_env, v4)
                if (t + 1) % 250 == 0:
                    print(f"[실험실 재기 99-119] 걸음 {t + 1}/{steps} · 끝난 판 {len(recs)}", flush=True)

        def line(tag, rs):
            if not rs:
                return f"[실험실 재기 99-119] {tag} · 판 0"
            g = sorted(r[1] for r in rs)
            m = g[len(g) // 2]
            up = sum(1 for r in rs if r[1] >= args_cli.climb) / len(rs)
            to_ = sum(1 for r in rs if r[3]) / len(rs)
            dd = sorted(r[2] for r in rs)[len(rs) // 2]
            return (f"[실험실 재기 99-119] {tag} · 판 {len(rs)} · {args_cli.climb:g} m 넘게 오른 판 {100 * up:.0f} % · 오른 높이 가운데 {m:.2f} m "
                    f"(가장 큰 {g[-1]:.2f}) · 간 거리 가운데 {dd:.2f} m · 시간 다 되어 끝남 {100 * to_:.0f} % (나머지는 넘어짐 · 닿음 등)")
        for k in names:
            print(line(k, [r for r in recs if r[0] == k]), flush=True)
        print(line("모두", recs), flush=True)
        print("[실험실 재기 99-119] 끝", flush=True)
        env.close()


def _step(env, policy, obs, robot, origins, z0, zmax, dmax, recs, kind_of_env, v4):
    """한 걸음: 정책 → 환경 · 판이 끝난 개는 끝나기 전까지의 값으로 적고 새 판의 처음 값으로 바꿈."""
    actions = policy(obs)
    obs, _, dones, extras = env.step(actions)
    if v4:
        policy.reset(dones)
    pos = _tt(robot.data.root_pos_w)
    d = dones.bool()
    to = extras.get("time_outs", torch.zeros_like(d)).bool() if isinstance(extras, dict) else torch.zeros_like(d)
    live = ~d
    zmax = torch.where(live, torch.maximum(zmax, pos[:, 2]), zmax)
    dist = torch.linalg.norm(pos[:, :2] - origins[:, :2], dim=1)
    dmax = torch.where(live, torch.maximum(dmax, dist), dmax)
    if d.any():
        for i in d.nonzero(as_tuple=False).flatten().tolist():
            recs.append((kind_of_env[i], float(zmax[i] - z0[i]), float(dmax[i]), bool(to[i])))
        z0 = torch.where(d, pos[:, 2], z0)
        zmax = torch.where(d, pos[:, 2], zmax)
        dmax = torch.where(d, torch.zeros_like(dmax), dmax)
    return z0, zmax, dmax, obs


def version_ge_4():
    from packaging import version
    return version.parse(installed_version) >= version.parse("4.0.0")


if __name__ == "__main__":
    main()
