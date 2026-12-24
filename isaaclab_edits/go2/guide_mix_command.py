# guide_mix_command.py — robotdog00 · 명령 섞기 (2026-10-26, README 77-1 · 77-2)
#
#  flat_env_cfg.py 의 MOVE_MIX = True 일 때 base_velocity 명령으로 씁니다 (cfg 에는 "모듈:클래스" 글자로만 적음).
#  이 파일은 Isaac Lab 이 명령을 만들 때 (시뮬레이터가 뜬 뒤) 불러옵니다 — cfg 를 읽을 때 불러오면
#  pxr 가 먼저 올라와 SimulationApp 이 못 뜹니다 (77-2).
#
#  기본 명령 (UniformVelocityCommand) 을 그대로 뽑은 뒤, 개마다 한 번 더 제비를 뽑아
#      MIX_P_BACK (15 %) 은 앞 명령을 뒤로 (−0.30 ~ −0.10 m/s),
#      MIX_P_SLOW (15 %) 은 앞 명령을 거의 0 (−0.05 ~ +0.05 m/s) 으로 바꿉니다 — 옆 · 돌기는 그대로.
#      나머지 70 % 는 그대로 (앞 0.2~0.5). 서 있으라는 개는 그 위에서 0 이 됩니다 (_update_command).
#
#  78-3: 개마다 어느 몫인지 (mix_mode: 0 앞 · 1 뒤로 · 2 거의 0) 를 들고 있고,
#      mix_sharp = (뒤로 또는 거의 0) 이면서 서 있는 개가 아님 → track_lin_vel_xy_exp_mix 가 이 개들만 σ² 를 작게 씁니다.
#      학습 로그에 뒤로 개만 따로 적습니다 (보기만 · 학습은 안 바꿈):
#        Metrics/base_velocity/back_steps   뒤로 개의 걸음 수 (에피소드 합의 평균)
#        Metrics/base_velocity/back_vx_sum  그동안 실제 앞뒤 속도의 합
#        Metrics/base_velocity/back_cmd_sum 그동안 명령한 앞뒤 속도의 합
#        → back_vx_sum ÷ back_cmd_sum = 명령의 몇 배를 갔나 (1 = 명령대로 · 0 = 서 있음)
import torch

from isaaclab.envs.mdp.commands.velocity_command import UniformVelocityCommand as _UniformVelocityCommand
from isaaclab.managers import SceneEntityCfg

MIX_P_BACK, MIX_BACK = 0.15, (-0.30, -0.10)
MIX_P_SLOW, MIX_SLOW = 0.15, (-0.05, 0.05)


class GuideMixVelocityCommand(_UniformVelocityCommand):
    """UniformVelocityCommand 와 같되, 앞 명령의 일부를 뒤로 · 거의 0 으로 바꿈 (README 77-1)."""
    P_BACK = MIX_P_BACK              # 85-2: 몫을 클래스에 둠 (GuideSideMixVelocityCommand 가 0 으로 바꿈)
    P_SLOW = MIX_P_SLOW

    def __init__(self, cfg, env):
        super().__init__(cfg, env)
        self.mix_mode = torch.zeros(self.num_envs, dtype=torch.long, device=self.device)      # 0 앞 · 1 뒤로 · 2 거의 0 (78-3)
        self.mix_sharp = torch.zeros(self.num_envs, dtype=torch.bool, device=self.device)     # 날카로운 상을 쓸 개 (78-3)
        self.mix_ever = torch.zeros(self.num_envs, dtype=torch.bool, device=self.device)      # 이 판에 한 번이라도 뒤로 · 거의 0 을 뽑았나 (82-4)
        for _k in ("back_steps", "back_vx_sum", "back_cmd_sum"):                               # 보기만 (78-3)
            self.metrics[_k] = torch.zeros(self.num_envs, device=self.device)
        print(f"[명령 섞기] {type(self).__name__} · 뒤로 {self.P_BACK:.2f} ({MIX_BACK[0]:+.2f}~{MIX_BACK[1]:+.2f})"
              f" · 거의 0 {self.P_SLOW:.2f} ({MIX_SLOW[0]:+.2f}~{MIX_SLOW[1]:+.2f}) · 나머지 앞 {cfg.ranges.lin_vel_x}"
              f" · 옆 {cfg.ranges.lin_vel_y} · 서 있기 {cfg.rel_standing_envs}", flush=True)

    def _resample_command(self, env_ids):
        super()._resample_command(env_ids)
        if isinstance(env_ids, slice):
            ids = torch.arange(self.num_envs, device=self.device)[env_ids]
        else:
            ids = torch.as_tensor(env_ids, device=self.device, dtype=torch.long).flatten()
        n = ids.numel()
        if n == 0:
            return
        u = torch.rand(n, device=self.device)
        back = u < self.P_BACK
        slow = (u >= self.P_BACK) & (u < self.P_BACK + self.P_SLOW)
        vx = self.vel_command_b[ids, 0].clone()
        vx = torch.where(back, torch.empty(n, device=self.device).uniform_(*MIX_BACK), vx)
        vx = torch.where(slow, torch.empty(n, device=self.device).uniform_(*MIX_SLOW), vx)
        self.vel_command_b[ids, 0] = vx
        mode = torch.zeros(n, dtype=torch.long, device=self.device)
        mode = torch.where(back, torch.ones_like(mode), mode)
        mode = torch.where(slow, torch.full_like(mode, 2), mode)
        self.mix_mode[ids] = mode
        self.mix_sharp[ids] = (mode > 0) & ~self.is_standing_env[ids]
        self.mix_ever[ids] |= mode > 0                                   # 82-4: 판 끝의 커리큘럼이 읽고 지움

    def _update_command(self):
        """83-1: 꺾인 계단 조각 위의 개는 길잡이처럼 — 방향 (heading) 은 길의 방향 · 옆 명령은 줄에서 벗어난 만큼 되돌림.
        나머지 개는 그대로. 그다음 원래의 _update_command (heading → 돌기 · 서 있으라는 개는 0)."""
        g = _switch_guide(self._env, advance=True)
        if g is not None:
            ids, heading, e_left, _s = g
            self.heading_target[ids] = heading
            self.is_heading_env[ids] = True
            self.vel_command_b[ids, 1] = torch.clamp(-SWITCH_K_LANE * e_left, -SWITCH_VY_MAX, SWITCH_VY_MAX)
        super()._update_command()

    def _update_metrics(self):
        super()._update_metrics()
        b = ((self.mix_mode == 1) & ~self.is_standing_env).float()
        self.metrics["back_steps"] += b
        self.metrics["back_vx_sum"] += b * self.robot.data.root_lin_vel_b.torch[:, 0]
        self.metrics["back_cmd_sum"] += b * self.vel_command_b[:, 0]


class GuideSideMixVelocityCommand(GuideMixVelocityCommand):
    """85-2: GuideMixVelocityCommand 와 같되 뒤로 몫 0 — 그 15 % 는 앞으로 (0.2~0.5) 남음. 거의 0 (옆 · 돌기) 15 % 는 그대로.
    flat_env_cfg.py 의 MIX_NO_BACK = True 일 때 씁니다 (글자로만 적음)."""
    P_BACK = 0.0


# ─────────────────────────────────────────────────────────────
#  98-1: 멈췄다 가기 — 걷는 명령을 받은 개 가운데 PAUSE_P 는 그 10초 안에 한 번 PAUSE_DUR 초 동안 0 명령 (서 있기) 을 받고,
#      끝나면 **같은 걷는 명령** 으로 돌아감. 계단 위에서 "서 있다가 다시 오르기" 를 연습시키려고 (97-3: 97b 는 단 위에서
#      기다린 뒤 가만히 서서 버팀). 명령 주기 (10초) · 서 있기 몫 (0.15) · 명령 범위는 그대로 (40 · 73 에서 배운 것 — 한 번에 하나).
#  멈춤 동안은 원래의 "서 있으라는 개" 와 똑같이 다룸 (is_standing_env → _update_command 가 0 으로).
#  학습 로그: Metrics/base_velocity/pause_steps = 판마다 멈춤 걸음 수의 평균 (보기만).
# ─────────────────────────────────────────────────────────────
PAUSE_P, PAUSE_START, PAUSE_DUR = 0.30, (2.0, 6.0), (1.0, 3.0)


class GuidePauseVelocityCommand(_UniformVelocityCommand):
    """UniformVelocityCommand 와 같되, 걷는 개의 일부가 10초 안에 한 번 잠깐 서 있다가 같은 명령으로 다시 감 (README 98-1)."""

    def __init__(self, cfg, env):
        super().__init__(cfg, env)
        n = self.num_envs
        self.pause_on = torch.zeros(n, dtype=torch.bool, device=self.device)
        self.pause_hi = torch.zeros(n, device=self.device)        # time_left 가 이 값 아래로 내려오면 멈춤 시작
        self.pause_lo = torch.zeros(n, device=self.device)        # time_left 가 이 값 아래로 내려오면 멈춤 끝
        self.saved_cmd = torch.zeros(n, 3, device=self.device)
        self.real_standing = torch.zeros(n, dtype=torch.bool, device=self.device)
        self.pausing = torch.zeros(n, dtype=torch.bool, device=self.device)
        self.metrics["pause_steps"] = torch.zeros(n, device=self.device)
        print(f"[멈췄다 가기] {type(self).__name__} · 걷는 개의 {PAUSE_P:.2f} · 시작 {PAUSE_START[0]:g}~{PAUSE_START[1]:g}초 · "
              f"길이 {PAUSE_DUR[0]:g}~{PAUSE_DUR[1]:g}초 · 명령 주기 {cfg.resampling_time_range} · 서 있기 {cfg.rel_standing_envs} (README 98-1)", flush=True)

    def _resample_command(self, env_ids):
        super()._resample_command(env_ids)
        if isinstance(env_ids, slice):
            ids = torch.arange(self.num_envs, device=self.device)[env_ids]
        else:
            ids = torch.as_tensor(env_ids, device=self.device, dtype=torch.long).flatten()
        n = ids.numel()
        if n == 0:
            return
        self.real_standing[ids] = self.is_standing_env[ids]
        self.saved_cmd[ids] = self.vel_command_b[ids]
        hi = self.time_left[ids] - torch.empty(n, device=self.device).uniform_(*PAUSE_START)
        lo = hi - torch.empty(n, device=self.device).uniform_(*PAUSE_DUR)
        on = (torch.rand(n, device=self.device) < PAUSE_P) & ~self.is_standing_env[ids] & (lo > 0.5)
        self.pause_hi[ids], self.pause_lo[ids], self.pause_on[ids] = hi, lo, on

    def _update_command(self):
        s = self.pause_on
        self.vel_command_b[s] = self.saved_cmd[s]                     # 멈춤 앞뒤로는 같은 걷는 명령
        self.pausing = s & (self.time_left <= self.pause_hi) & (self.time_left > self.pause_lo)
        self.is_standing_env[:] = self.real_standing | self.pausing   # 멈춤 동안은 "서 있으라는 개"
        super()._update_command()

    def _update_metrics(self):
        super()._update_metrics()
        self.metrics["pause_steps"] += self.pausing.float()


# ─────────────────────────────────────────────────────────────
#  99-1: 처음부터 다시 짜는 걸음 — 명령: 멈췄다 가기 (98-1) + 꺾인 계단 길잡이 (83-1) + 단 위에서 바깥쪽으로 옆 비키기.
#  꺾인 계단 위의 개 가운데 SHIFT_P 는 그 10초 동안 줄을 SHIFT_M 만큼 바깥 벽 쪽 (칸막이 반대쪽 · 오를 때 길의 오른쪽) 으로 옮긴 줄을 따라감
#  (단 위에서만 · 참에서는 원래 줄). 멈춤 동안에도 옆 명령은 살려 둠 → "서서 옆으로 비키기" 연습 (85 의 "거의 0 + 옆" 과 같은 뜻).
# ─────────────────────────────────────────────────────────────
SHIFT_P, SHIFT_M = 0.30, 0.20


class GuideScratchVelocityCommand(GuidePauseVelocityCommand):
    """99-1: GuidePauseVelocityCommand + 꺾인 계단 길잡이 + 바깥쪽 옆 비키기 (99B). 99A 는 아래 GuideScratchAVelocityCommand (옆 비키기 0)."""
    SHIFT_P = SHIFT_P
    EDGE_P = 0.0          # 99-47: 단 끝 멈춤 — 0 이면 셈도 안 함 (옛 판과 같음)
    DOWN_RATE = 0.0       # 99-58: 내려가다 멈춤 — 내려가는 계단 위의 걷는 개가 초마다 이 몫으로 섬 · 0 이면 셈도 안 함 (옛 판과 같음)

    def __init__(self, cfg, env):
        super().__init__(cfg, env)
        n = self.num_envs
        self.edge_left = torch.zeros(n, device=self.device)            # 99-47: 단 끝 멈춤이 남은 초
        self.edge_prev = torch.zeros(n, dtype=torch.bool, device=self.device)
        self.edge_hold = torch.zeros(n, dtype=torch.bool, device=self.device)   # 이 명령 주기에 단 끝 멈춤을 한 개 → 멈춤 뒤 같은 걷는 명령으로
        self.edge_pausing = torch.zeros(n, dtype=torch.bool, device=self.device)
        self.metrics["edge_pause_steps"] = torch.zeros(n, device=self.device)
        self._edge_said = False
        self.down_kind = torch.zeros(n, dtype=torch.bool, device=self.device)   # 99-58: 지금의 계단 멈춤이 "내려가다 멈춤" 인가
        self.down_pausing = torch.zeros(n, dtype=torch.bool, device=self.device)
        self.metrics["down_pause_steps"] = torch.zeros(n, device=self.device)
        self._down_said = False
        self.shift_on = torch.zeros(self.num_envs, dtype=torch.bool, device=self.device)
        self.metrics["shift_steps"] = torch.zeros(self.num_envs, device=self.device)
        self._shift_now = torch.zeros(self.num_envs, dtype=torch.bool, device=self.device)
        print(f"[처음부터 99] {type(self).__name__} · 멈춤 {PAUSE_P:.2f} · 바깥쪽 옆 비키기 {self.SHIFT_P:.2f} ({SHIFT_M:.2f} m · 단 위에서만 · 멈춤 중에도) (README 99-1)", flush=True)

    def _resample_command(self, env_ids):
        super()._resample_command(env_ids)
        if isinstance(env_ids, slice):
            ids = torch.arange(self.num_envs, device=self.device)[env_ids]
        else:
            ids = torch.as_tensor(env_ids, device=self.device, dtype=torch.long).flatten()
        if ids.numel():
            self.shift_on[ids] = (torch.rand(ids.numel(), device=self.device) < self.SHIFT_P) & ~self.is_standing_env[ids]
            self.edge_hold[ids] = False
            self.edge_left[ids] = 0.0
            self.down_kind[ids] = False

    def _edge_now(self):
        """99-47: 단 끝 (오름) — 몸 앞 0.15~0.55 m 의 바닥이 평평 (3 cm 안) 하고 몸 뒤 0.15~0.30 m 의 바닥이 그보다 8 cm 넘게 낮음 (앞발은 참 · 뒷발은 아래 단)."""
        env = self._env
        sc = env.scene.sensors["see_scanner"]
        h = sc.data.ray_hits_w
        h = h.torch if hasattr(h, "torch") else h
        rb = env.scene["robot"]
        p = rb.data.root_pos_w
        p = p.torch if hasattr(p, "torch") else p
        yw = rb.data.heading_w
        yw = yw.torch if hasattr(yw, "torch") else yw
        dx, dy = h[..., 0] - p[:, None, 0], h[..., 1] - p[:, None, 1]
        lx = torch.cos(yw)[:, None] * dx + torch.sin(yw)[:, None] * dy
        z = h[..., 2]
        ok = torch.isfinite(z) & (z.abs() < 1e3)
        fr = ok & (lx >= 0.15) & (lx <= 0.55)
        rr = ok & (lx >= -0.30) & (lx <= -0.15)
        big = torch.tensor(1e6, device=z.device)
        fmax = torch.where(fr, z, -big).max(1).values
        fmin = torch.where(fr, z, big).min(1).values
        rmax = torch.where(rr, z, -big).max(1).values
        has = (fr.sum(1) >= 3) & (rr.sum(1) >= 2)
        return has & (fmax - fmin < 0.03) & (fmin - rmax > 0.08)

    def _down_now(self):
        """99-58: 내려가는 계단 위 (또는 내려가기 바로 앞) — 몸 앞 0.15~0.55 m 의 바닥 (평균) 이 몸 뒤 0.15~0.30 m 의 바닥 (평균) 보다 8 cm 넘게 낮음."""
        env = self._env
        sc = env.scene.sensors["see_scanner"]
        h = sc.data.ray_hits_w
        h = h.torch if hasattr(h, "torch") else h
        rb = env.scene["robot"]
        p = rb.data.root_pos_w
        p = p.torch if hasattr(p, "torch") else p
        yw = rb.data.heading_w
        yw = yw.torch if hasattr(yw, "torch") else yw
        dx, dy = h[..., 0] - p[:, None, 0], h[..., 1] - p[:, None, 1]
        lx = torch.cos(yw)[:, None] * dx + torch.sin(yw)[:, None] * dy
        z = h[..., 2]
        ok = torch.isfinite(z) & (z.abs() < 1e3)
        fr = (ok & (lx >= 0.15) & (lx <= 0.55)).float()
        rr = (ok & (lx >= -0.30) & (lx <= -0.15)).float()
        z0 = torch.where(ok, z, torch.zeros_like(z))
        fm = (z0 * fr).sum(1) / fr.sum(1).clamp(min=1.0)
        rm = (z0 * rr).sum(1) / rr.sum(1).clamp(min=1.0)
        has = (fr.sum(1) >= 3) & (rr.sum(1) >= 2)
        return has & (rm - fm > 0.08)

    def _edge_update(self):
        if self.EDGE_P <= 0.0 and self.DOWN_RATE <= 0.0:
            return
        dt = float(self._env.step_dt)
        self.edge_left = torch.clamp(self.edge_left - dt, min=0.0)
        walk = ~self.real_standing & ~self.edge_hold & (self.edge_left <= 0.0)
        tp = self.pause_on & (self.time_left <= self.pause_hi) & (self.time_left > self.pause_lo)
        start = torch.zeros(self.num_envs, dtype=torch.bool, device=self.device)
        if self.EDGE_P > 0.0:
            edge = self._edge_now()
            start = edge & ~self.edge_prev & walk & ~tp & (torch.rand(self.num_envs, device=self.device) < self.EDGE_P)
            if start.any():
                k = int(start.sum())
                self.edge_left[start] = torch.empty(k, device=self.device).uniform_(*PAUSE_DUR)
                self.edge_hold[start] = True
            self.edge_prev = edge
            if not self._edge_said:
                self._edge_said = True
                print(f"[단 끝 멈춤] {type(self).__name__} · 단 끝 (앞 참 · 뒤 단) 에 들어선 걷는 개의 {self.EDGE_P:.2f} 가 {PAUSE_DUR[0]:g}~{PAUSE_DUR[1]:g}초 섬 · "
                      f"지금 단 끝인 개 {int(edge.sum())} / {edge.numel()} (README 99-47)", flush=True)
        if self.DOWN_RATE > 0.0:                                     # 99-58: 내려가다 멈춤 (명령 주기마다 계단 멈춤은 한 번 — 단 끝 멈춤과 함께 셈)
            down = self._down_now()
            sd = down & walk & ~start & ~tp & (torch.rand(self.num_envs, device=self.device) < self.DOWN_RATE * dt)
            if sd.any():
                k = int(sd.sum())
                self.edge_left[sd] = torch.empty(k, device=self.device).uniform_(*PAUSE_DUR)
                self.edge_hold[sd] = True
                self.down_kind[sd] = True
            if not self._down_said:
                self._down_said = True
                print(f"[내려가다 멈춤] {type(self).__name__} · 내려가는 계단 위 (앞 바닥이 뒤보다 8 cm 넘게 낮음) 의 걷는 개가 초마다 {self.DOWN_RATE:.2f} 몫으로 "
                      f"{PAUSE_DUR[0]:g}~{PAUSE_DUR[1]:g}초 섬 · 지금 내려가는 개 {int(down.sum())} / {down.numel()} (README 99-58)", flush=True)
        self.edge_pausing = self.edge_left > 0.0
        self.down_kind &= self.edge_pausing | self.edge_hold
        self.down_pausing = self.edge_pausing & self.down_kind

    def _update_command(self):
        self._edge_update()
        s = self.pause_on | self.edge_hold
        self.vel_command_b[s] = self.saved_cmd[s]
        g = _switch_guide(self._env, advance=True)
        vy_sw = None
        if g is not None:
            ids, heading, e_left, _s = g
            on_flight = (heading.abs() < 0.1) | ((heading.abs() - 3.141592653589793).abs() < 0.1)
            tgt = _switch_side(self._env) * SHIFT_M * (self.shift_on[ids] & on_flight).float()   # 바깥쪽 = 길의 오른쪽 (오를 때) · 99-1 · 99-115: 새 조각은 0
            self._shift_now.zero_()
            self._shift_now[ids] = self.shift_on[ids] & on_flight
            self.heading_target[ids] = heading
            self.is_heading_env[ids] = True
            vy_sw = torch.clamp(-SWITCH_K_LANE * (e_left - tgt), -SWITCH_VY_MAX, SWITCH_VY_MAX)
            self.vel_command_b[ids, 1] = vy_sw
        self.pausing = (self.pause_on & (self.time_left <= self.pause_hi) & (self.time_left > self.pause_lo)) | self.edge_pausing
        self.is_standing_env[:] = self.real_standing | self.pausing
        _UniformVelocityCommand._update_command(self)
        if vy_sw is not None:                                       # 멈춤 중이라도 옆 비키기 중이면 옆 명령만 살림
            keep = self.pausing[ids] & self._shift_now[ids]
            if keep.any():
                kid = ids[keep]
                self.vel_command_b[kid, 0] = 0.0
                self.vel_command_b[kid, 1] = vy_sw[keep]
                self.vel_command_b[kid, 2] = 0.0

    def _update_metrics(self):
        super()._update_metrics()
        self.metrics["shift_steps"] += self._shift_now.float()
        self.metrics["edge_pause_steps"] += (self.edge_pausing & ~self.down_pausing).float()
        self.metrics["down_pause_steps"] += self.down_pausing.float()


class GuideScratchAVelocityCommand(GuideScratchVelocityCommand):
    """99-4 · 99A: 옆 비키기 없음 (멈췄다 가기 + 꺾인 계단 길잡이만)."""
    SHIFT_P = 0.0


class GuideScratchAEdgeVelocityCommand(GuideScratchAVelocityCommand):
    """99-47: 99A + 단 끝 멈춤 — 오르다 앞발이 참에 오르고 뒷발이 아래 단에 남은 때, 걷는 개의 절반이 1~3초 섰다가 같은 명령으로 다시 감."""
    EDGE_P = 0.5


class GuideScratchAEdgeAllVelocityCommand(GuideScratchAEdgeVelocityCommand):
    """99-95: 99A + 단 끝 멈춤을 매번 — 오르다 앞발이 참에 오르고 뒷발이 아래 단에 남은 때, 걷는 개가 늘 (명령 주기마다 한 번) 1~3초 섰다가 같은 명령으로 다시 감.
    왜 (99-94): 99N 이 2층 층 계단참 들머리에서 RR 만 한 칸 아래에 남긴 채 굳음 (씨앗 8 · 9) — 바로 그 자세에서 다시 떠나는 연습을 두 배로."""
    EDGE_P = 1.0


# ─────────────────────────────────────────────────────────────
#  99-107: 어색한 자세에서 다시 가는 연습 — 99Eo 의 명령 (단 끝 멈춤 매번) + 세 장치 (사이안 님이 셋 다 고름 · 12/16).
#  왜 (99-106): 가장 잦은 실패는 굳음 — 뒷다리 하나가 아래에 남아 끝까지 펴진 채 다시 끌어올리지 못함. 학습에서는 그 자세에서 다시 가는 연습이 드뭄.
#   ① 다리 힘 빼기 (limp): 오르는 계단 위의 걷는 개가 초마다 LIMP_RATE 몫으로, 뒷다리 하나 (RL 또는 RR) 의 허벅지 · 종아리 강성을
#      LIMP_K 배로 LIMP_DUR 초 — 발이 남고 몸이 나가 "뒤에 남아 펴진 다리" 가 저절로 생김 → 강성이 돌아오면 끌어올려야 함.
#   ② 자세 넣기 (pose): 같은 개가 초마다 POSE_RATE 몫으로, 뒷다리 하나의 목표를 POSE_DUR 초 동안 허벅지는 그때 각도로 묶고
#      종아리는 POSE_CALF (거의 폄 · 무릎 약 128°) 로 (정책의 행동 대신 · 그 다리만) — 펴진 다리를 억지로 만듦 → 풀리면 다시 감.
#   ③ 걸친 자세 되감기 (rewind): 걷는 개가 단 끝 (앞 참 · 뒷발 단 · _edge_now) 에서 몸이 SNAP_V m/s 보다 느릴 때의 상태 (몸통 자세 · 빠르기 ·
#      관절) 를 그 개 자신에게 적어 두고, 그 개의 판이 끝나 다시 놓일 때 REWIND_P 몫으로 그 상태에서 다시 시작 (같은 지형 칸일 때만 ·
#      한 번 쓰면 지움). 되감은 판은 지형 단계를 안 바꿈 (mix_ever · 82-4 의 붙잡기와 같은 길 — 중간에서 시작해 길 따라 간 거리가 부풀므로).
#  ① ② 는 한 개에 한 번에 하나만. 판이 끝나면 강성 · 목표를 되돌림. Metrics/base_velocity/limp_steps · pose_steps · rewind_n · snap_n.
#  어느 장치든 처음 쓸 때 오류가 나면 그 장치만 끄고 "[연습 99] ✖ …" 줄을 찍음 (학습은 이어감 · 탐침의 셈이 0 이 되어 걸림).
# ─────────────────────────────────────────────────────────────
PRAC_LIMP_RATE, PRAC_LIMP_DUR, PRAC_LIMP_K = 0.2, (0.5, 1.5), 0.15
PRAC_POSE_RATE, PRAC_POSE_DUR, PRAC_POSE_CALF = 0.1, (0.5, 1.0), -0.9
PRAC_REWIND_P, PRAC_SNAP_V = 0.25, 0.15


def _tt(x):
    return x.torch if hasattr(x, "torch") else x


class GuideScratchAEdgeAllPracticeVelocityCommand(GuideScratchAEdgeAllVelocityCommand):
    """99-107: 99Eo 의 명령 + 어색한 자세 연습 셋 (다리 힘 빼기 · 자세 넣기 · 걸친 자세 되감기)."""

    def __init__(self, cfg, env):
        super().__init__(cfg, env)
        n, d = self.num_envs, self.device
        self.limp_left = torch.zeros(n, device=d)
        self.limp_leg = torch.zeros(n, dtype=torch.long, device=d)          # 0 = RL · 1 = RR
        self.pose_left = torch.zeros(n, device=d)
        self.pose_leg = torch.zeros(n, dtype=torch.long, device=d)
        self.pose_thigh = torch.zeros(n, device=d)
        self.snap_ok = torch.zeros(n, dtype=torch.bool, device=d)
        self.mix_ever = torch.zeros(n, dtype=torch.bool, device=d)         # 되감은 판 → 지형 단계 붙잡기 (terrain_levels_vel_hold_mix_switch)
        for k in ("limp_steps", "pose_steps", "rewind_n", "snap_n"):
            self.metrics[k] = torch.zeros(n, device=d)
        self._prac_ready = False
        self._prac_off = set()
        self._prac_said = set()
        print(f"[연습 99] {type(self).__name__} · 다리 힘 빼기 {PRAC_LIMP_RATE:.2f}/초 · {PRAC_LIMP_DUR[0]:g}~{PRAC_LIMP_DUR[1]:g}초 · 강성 ×{PRAC_LIMP_K:g} · "
              f"자세 넣기 {PRAC_POSE_RATE:.2f}/초 · 종아리 {PRAC_POSE_CALF:+.2f} rad · {PRAC_POSE_DUR[0]:g}~{PRAC_POSE_DUR[1]:g}초 · "
              f"되감기 {PRAC_REWIND_P:.2f} (단 끝 · {PRAC_SNAP_V:g} m/s 아래) (README 99-107)", flush=True)

    # ── 준비 (물리가 돈 뒤 첫 걸음에 한 번) ──
    def _prac_setup(self):
        self._prac_ready = True
        env = self._env
        rb = env.scene["robot"]
        self._rb = rb
        ids, names = rb.find_joints(["RL_thigh_joint", "RL_calf_joint", "RR_thigh_joint", "RR_calf_joint"], preserve_order=True)
        self._jid = [int(i) for i in ids]                                  # 관절 번호 (RL 허벅지 · RL 종아리 · RR 허벅지 · RR 종아리)
        try:
            act = rb.actuators["base_legs"] if "base_legs" in rb.actuators else list(rb.actuators.values())[0]
            ji = act.joint_indices
            if ji is None or (isinstance(ji, slice) and ji == slice(None)):
                col = list(self._jid)
            else:
                lst = [int(x) for x in (ji.tolist() if hasattr(ji, "tolist") else list(ji))]
                col = [lst.index(j) for j in self._jid]
            self._act, self._acol = act, col
            self._k0 = act.stiffness.clone()
            if getattr(act, "is_implicit_model", False):
                raise RuntimeError("암묵 액추에이터 — 강성을 여기서 못 바꿈")
        except Exception as e:  # noqa: BLE001
            self._prac_off.add("limp")
            print(f"[연습 99] ✖ 다리 힘 빼기를 끔 ({type(e).__name__}: {e})", flush=True)
        try:
            am = env.action_manager
            terms = getattr(am, "_terms", {})
            term = terms.get("joint_pos") if isinstance(terms, dict) else None
            if term is None:
                term = list(terms.values())[0]
            orig = term.apply_actions

            def _apply(*a, **k):
                out = orig(*a, **k)
                self._pose_apply()
                return out
            term.apply_actions = _apply
        except Exception as e:  # noqa: BLE001
            self._prac_off.add("pose")
            print(f"[연습 99] ✖ 자세 넣기를 끔 ({type(e).__name__}: {e})", flush=True)
        print(f"[연습 99] 준비 · 뒷다리 관절 {list(names)} = {self._jid} · 강성 열 {getattr(self, '_acol', None)} · "
              f"처음 강성 {float(self._k0[0, self._acol[1]]) if hasattr(self, '_k0') else float('nan'):g} · 꺼진 장치 {sorted(self._prac_off) or '없음'}", flush=True)

    def _up_now(self):
        """오르는 계단 위 (또는 오르기 바로 앞) — 몸 앞 0.15~0.55 m 의 바닥 (평균) 이 몸 뒤 0.15~0.30 m 의 바닥 (평균) 보다 8 cm 넘게 높음 (_down_now 의 거울)."""
        env = self._env
        h = _tt(env.scene.sensors["see_scanner"].data.ray_hits_w)
        rb = env.scene["robot"]
        p = _tt(rb.data.root_pos_w)
        yw = _tt(rb.data.heading_w)
        dx, dy = h[..., 0] - p[:, None, 0], h[..., 1] - p[:, None, 1]
        lx = torch.cos(yw)[:, None] * dx + torch.sin(yw)[:, None] * dy
        z = h[..., 2]
        ok = torch.isfinite(z) & (z.abs() < 1e3)
        fr = (ok & (lx >= 0.15) & (lx <= 0.55)).float()
        rr = (ok & (lx >= -0.30) & (lx <= -0.15)).float()
        z0 = torch.where(ok, z, torch.zeros_like(z))
        fm = (z0 * fr).sum(1) / fr.sum(1).clamp(min=1.0)
        rm = (z0 * rr).sum(1) / rr.sum(1).clamp(min=1.0)
        return (fr.sum(1) >= 3) & (rr.sum(1) >= 2) & (fm - rm > 0.08)

    def _say(self, key, msg):
        if key not in self._prac_said:
            self._prac_said.add(key)
            print(msg, flush=True)

    # ── ① 강성 되돌리기 / 낮추기 ──
    def _limp_set(self, envs, legs, factor):
        if envs.numel() == 0:
            return
        k = self._act.stiffness
        for leg in (0, 1):
            m = envs[legs == leg]
            if m.numel() == 0:
                continue
            for c in self._acol[2 * leg: 2 * leg + 2]:
                k[m, c] = self._k0[m, c] * factor

    # ── ② 자세 넣기 — 행동 적용 뒤 (decimation 마다) 그 다리의 목표만 덮어씀 ──
    def _pose_apply(self):
        if "pose" in self._prac_off:
            return
        try:
            on = self.pose_left > 0.0
            if not bool(on.any()):
                return
            for leg in (0, 1):
                ids = (on & (self.pose_leg == leg)).nonzero(as_tuple=False).flatten()
                if ids.numel() == 0:
                    continue
                tgt = torch.stack([self.pose_thigh[ids], torch.full_like(self.pose_thigh[ids], PRAC_POSE_CALF)], dim=1).float().contiguous()
                self._rb.set_joint_position_target_index(target=tgt, joint_ids=[self._jid[2 * leg], self._jid[2 * leg + 1]],
                                                         env_ids=ids.to(torch.int32))
            self._say("pose_ok", f"[연습 99] 자세 넣기 첫 적용 · 개 {int(on.sum())} (README 99-107)")
        except Exception as e:  # noqa: BLE001
            self._prac_off.add("pose")
            self.pose_left.zero_()
            print(f"[연습 99] ✖ 자세 넣기를 끔 ({type(e).__name__}: {e})", flush=True)

    def _update_command(self):
        super()._update_command()
        if not self._prac_ready:
            self._prac_setup()
        dt = float(self._env.step_dt)
        walk = ~self.is_standing_env
        up = self._up_now()
        free = (self.limp_left <= 0.0) & (self.pose_left <= 0.0)
        # ① 다리 힘 빼기
        if "limp" not in self._prac_off:
            try:
                was = self.limp_left > 0.0
                self.limp_left = torch.clamp(self.limp_left - dt, min=0.0)
                end = was & (self.limp_left <= 0.0)
                if bool(end.any()):
                    e = end.nonzero(as_tuple=False).flatten()
                    self._limp_set(e, self.limp_leg[e], 1.0)
                st = walk & up & free & (torch.rand(self.num_envs, device=self.device) < PRAC_LIMP_RATE * dt)
                if bool(st.any()):
                    e = st.nonzero(as_tuple=False).flatten()
                    self.limp_leg[e] = torch.randint(0, 2, (e.numel(),), device=self.device)
                    self.limp_left[e] = torch.empty(e.numel(), device=self.device).uniform_(*PRAC_LIMP_DUR)
                    self._limp_set(e, self.limp_leg[e], PRAC_LIMP_K)
                    free = free & ~st
                    self._say("limp_ok", f"[연습 99] 다리 힘 빼기 첫 시작 · 개 {int(st.sum())} · 그때 강성 {float(self._act.stiffness[e[0], self._acol[2 * int(self.limp_leg[e[0]]) + 1]]):g} (README 99-107)")
                self.metrics["limp_steps"] += (self.limp_left > 0.0).float()
            except Exception as ex:  # noqa: BLE001
                self._prac_off.add("limp")
                print(f"[연습 99] ✖ 다리 힘 빼기를 끔 ({type(ex).__name__}: {ex})", flush=True)
        # ② 자세 넣기 (시작 · 남은 시간 — 덮어쓰기는 _pose_apply)
        if "pose" not in self._prac_off:
            try:
                self.pose_left = torch.clamp(self.pose_left - dt, min=0.0)
                st = walk & up & free & (torch.rand(self.num_envs, device=self.device) < PRAC_POSE_RATE * dt)
                if bool(st.any()):
                    e = st.nonzero(as_tuple=False).flatten()
                    lg = torch.randint(0, 2, (e.numel(),), device=self.device)
                    q = _tt(self._rb.data.joint_pos)
                    th = torch.where(lg == 0, q[e, self._jid[0]], q[e, self._jid[2]])
                    self.pose_leg[e], self.pose_thigh[e] = lg, th
                    self.pose_left[e] = torch.empty(e.numel(), device=self.device).uniform_(*PRAC_POSE_DUR)
                self.metrics["pose_steps"] += (self.pose_left > 0.0).float()
            except Exception as ex:  # noqa: BLE001
                self._prac_off.add("pose")
                self.pose_left.zero_()
                print(f"[연습 99] ✖ 자세 넣기를 끔 ({type(ex).__name__}: {ex})", flush=True)
        # ③ 걸친 자세 적어 두기
        if "rewind" not in self._prac_off:
            try:
                rb = self._rb
                v = torch.norm(_tt(rb.data.root_lin_vel_b)[:, :2], dim=1)
                sn = walk & self._edge_now() & (v < PRAC_SNAP_V)
                if bool(sn.any()):
                    e = sn.nonzero(as_tuple=False).flatten()
                    if not hasattr(self, "_snap_pose"):
                        n = self.num_envs
                        self._snap_pose = torch.zeros(n, 7, device=self.device)
                        self._snap_vel = torch.zeros(n, 6, device=self.device)
                        self._snap_q = torch.zeros(n, rb.num_joints, device=self.device)
                        self._snap_dq = torch.zeros(n, rb.num_joints, device=self.device)
                        self._snap_o = torch.zeros(n, 3, device=self.device)
                    self._snap_pose[e] = _tt(rb.data.root_link_pose_w)[e].float()
                    self._snap_vel[e] = _tt(rb.data.root_com_vel_w)[e].float()
                    self._snap_q[e] = _tt(rb.data.joint_pos)[e].float()
                    self._snap_dq[e] = _tt(rb.data.joint_vel)[e].float()
                    self._snap_o[e] = self._env.scene.env_origins[e].float()
                    self.snap_ok[e] = True
                    self._say("snap_ok", f"[연습 99] 걸친 자세 첫 적어 둠 · 개 {int(sn.sum())} (README 99-107)")
                self.metrics["snap_n"] += sn.float()
            except Exception as ex:  # noqa: BLE001
                self._prac_off.add("rewind")
                print(f"[연습 99] ✖ 되감기를 끔 ({type(ex).__name__}: {ex})", flush=True)

    def reset(self, env_ids=None):
        if env_ids is None:
            ids = torch.arange(self.num_envs, device=self.device)
        elif isinstance(env_ids, slice):
            ids = torch.arange(self.num_envs, device=self.device)[env_ids]
        else:
            ids = torch.as_tensor(env_ids, device=self.device, dtype=torch.long).flatten()
        if self._prac_ready and "limp" not in self._prac_off and ids.numel():
            try:
                lm = ids[self.limp_left[ids] > 0.0]
                self._limp_set(lm, self.limp_leg[lm], 1.0)
            except Exception as ex:  # noqa: BLE001
                self._prac_off.add("limp")
                print(f"[연습 99] ✖ 다리 힘 빼기를 끔 ({type(ex).__name__}: {ex})", flush=True)
        if ids.numel():
            self.limp_left[ids] = 0.0
            self.pose_left[ids] = 0.0
        extras = super().reset(env_ids)
        if self._prac_ready and "rewind" not in self._prac_off and ids.numel() and hasattr(self, "_snap_pose"):
            try:
                same = (self._snap_o[ids] - self._env.scene.env_origins[ids].float()).abs().amax(dim=1) < 1e-3
                pick = self.snap_ok[ids] & same & (torch.rand(ids.numel(), device=self.device) < PRAC_REWIND_P)
                r = ids[pick]
                if r.numel():
                    rb, ri = self._rb, r.to(torch.int32)
                    rb.write_root_pose_to_sim_index(root_pose=self._snap_pose[r].contiguous(), env_ids=ri)
                    rb.write_root_velocity_to_sim_index(root_velocity=self._snap_vel[r].contiguous(), env_ids=ri)
                    rb.write_joint_position_to_sim_index(position=self._snap_q[r].contiguous(), env_ids=ri)
                    rb.write_joint_velocity_to_sim_index(velocity=self._snap_dq[r].contiguous(), env_ids=ri)
                    self.snap_ok[r] = False
                    self.mix_ever[r] = True
                    self.metrics["rewind_n"][r] += 1.0
                    self._say("rewind_ok", f"[연습 99] 되감기 첫 적용 · 개 {int(r.numel())} · 몸 높이 {float(self._snap_pose[r[0], 2]):.2f} m (README 99-107)")
                self.snap_ok[ids[~same]] = False
            except Exception as ex:  # noqa: BLE001
                self._prac_off.add("rewind")
                print(f"[연습 99] ✖ 되감기를 끔 ({type(ex).__name__}: {ex})", flush=True)
        return extras


class GuideScratchAEdgeDownVelocityCommand(GuideScratchAEdgeVelocityCommand):
    """99-58: 99W 의 명령 + 내려가다 멈춤 — 내려가는 계단 위의 걷는 개가 초마다 0.25 몫으로 1~3초 섰다가 같은 명령으로 다시 감 (명령 주기마다 계단 멈춤 한 번)."""
    DOWN_RATE = 0.25


_STUMBLE_SAID = [False]


def feet_stumble_count(env, sensor_cfg: SceneEntityCfg, threshold: float = 30.0) -> torch.Tensor:
    """99-1 · 발 걸림 벌: 고른 몸 (발 · 종아리) 가운데 수평 접촉 힘이 수직보다 크고 힘이 threshold N 넘는 것의 수 (95-5 의 "걸림" 자)."""
    sensor = env.scene.sensors[sensor_cfg.name]
    f = sensor.data.net_forces_w
    f = f.torch if hasattr(f, "torch") else f
    f = f[:, sensor_cfg.body_ids, :]
    fh = torch.norm(f[..., :2], dim=-1)
    hit = (fh > torch.abs(f[..., 2])) & (torch.norm(f, dim=-1) > threshold)
    if not _STUMBLE_SAID[0]:
        _STUMBLE_SAID[0] = True
        print(f"[발 걸림 벌] feet_stumble_count · 몸 {f.shape[1]}개 · 힘 {threshold:g} N 넘고 수평 > 수직 · 지금 걸린 몸 {int(hit.sum())} (README 99-1)", flush=True)
    return hit.float().sum(dim=1)


# ─────────────────────────────────────────────────────────────
#  99-8: 벌을 나중에 올리기 — 커리큘럼 항: 학습 at_iter 번째 (common_step_counter ≥ at_iter × steps_per_iter) 에 상 항의 무게를 weight 로.
#  왜 (99-7): 처음부터 새 벌 넷을 목표 무게로 주면 개가 걷지 않고 서 있기를 배움 → 걷기를 먼저 배운 뒤 올림.
#  돌려줌 = 지금 무게 (학습 로그의 Curriculum/<항 이름> 으로 보임).
# ─────────────────────────────────────────────────────────────
_RAMP_DONE = set()


def ramp_reward_weight(env, env_ids, term_name: str, weight: float, at_iter: int, steps_per_iter: int = 24):
    cfg = env.reward_manager.get_term_cfg(term_name)
    if term_name not in _RAMP_DONE and env.common_step_counter >= at_iter * steps_per_iter:
        w0 = cfg.weight
        cfg.weight = weight
        env.reward_manager.set_term_cfg(term_name, cfg)
        _RAMP_DONE.add(term_name)
        print(f"[벌 올리기] {term_name} {w0:g} → {weight:g} · 걸음 {env.common_step_counter} (약 {at_iter}번째) (README 99-8)", flush=True)
    return torch.tensor(float(env.reward_manager.get_term_cfg(term_name).weight), device=env.device)


_SHARP_SAID = [False]


def track_lin_vel_xy_exp_mix(env, std: float, std_mix: float, command_name: str,
                             asset_cfg: SceneEntityCfg = SceneEntityCfg("robot")) -> torch.Tensor:
    """isaaclab.envs.mdp.track_lin_vel_xy_exp 와 같은 식 — 다만 mix_sharp 인 개 (뒤로 · 거의 0 · 서 있기 아님) 는 std_mix 를 씀 (78-3)."""
    asset = env.scene[asset_cfg.name]
    cmd = env.command_manager.get_command(command_name)
    err = torch.sum(torch.square(cmd[:, :2] - asset.data.root_lin_vel_b.torch[:, :2]), dim=1)
    term = env.command_manager.get_term(command_name)
    sharp = getattr(term, "mix_sharp", None)
    if not _SHARP_SAID[0]:
        _SHARP_SAID[0] = True
        print(f"[상 날카롭게] track_lin_vel_xy_exp_mix · 섞인 개 σ² {std_mix ** 2:.4f} · 나머지 σ² {std ** 2:.4f} · "
              f"명령 클래스 {type(term).__name__} · mix_sharp {'있음' if sharp is not None else '없음 (✖ 모두 기본 σ)'}", flush=True)
    if sharp is None:
        return torch.exp(-err / std ** 2)
    s2 = torch.where(sharp, torch.full_like(err, std_mix ** 2), torch.full_like(err, std ** 2))
    return torch.exp(-err / s2)


# ─────────────────────────────────────────────────────────────
#  97-1: 가만히 서기 — 명령이 거의 0 (서 있기) 인 개의 몸통 수평 빠르기 (m/s) 를 그대로 돌려줌 (무게를 음수로 주면 벌).
#  왜 (96-5 · 96-6): 2600 은 0 명령에 그 자리에서 5~16 cm 꼼지락한다. track_lin_vel_xy_exp (σ² 0.25) 는 0.05 m/s 꼼지락을
#      거의 안 벌한다 (exp(−0.0025/0.25) = 0.99). 제곱이 아니라 빠르기 그대로라 작은 꼼지락에도 기울기가 있다.
# ─────────────────────────────────────────────────────────────
_STILL_SAID = [False]


def stand_still_speed(env, command_name: str, threshold: float = 0.05,
                      asset_cfg: SceneEntityCfg = SceneEntityCfg("robot")) -> torch.Tensor:
    """|명령 (앞 · 옆)| + |회전 명령| < threshold 인 개의 몸통 수평 빠르기 (몸 좌표 · m/s) · 나머지 개는 0 (97-1)."""
    asset = env.scene[asset_cfg.name]
    cmd = env.command_manager.get_command(command_name)
    still = (torch.norm(cmd[:, :2], dim=1) + torch.abs(cmd[:, 2])) < threshold
    v = torch.norm(asset.data.root_lin_vel_b.torch[:, :2], dim=1)
    if not _STILL_SAID[0]:
        _STILL_SAID[0] = True
        print(f"[가만히 서기] stand_still_speed · 명령 {threshold:g} 아래인 개의 몸통 수평 빠르기 · 지금 그런 개 {int(still.sum())} / {still.numel()} (README 97-1)", flush=True)
    return still.float() * v


# ─────────────────────────────────────────────────────────────
#  99-20: 서 있기 관절 벌 — 명령이 거의 0 인 개의 열두 관절 빠르기 합 (|rad/s| · L1).
#  왜 (99-19): 99S5b 는 기다리라는 말에 바로 서지만 선 뒤 2~3 cm 꼼지락 · 사람 코앞에서는 발만 구르는 제자리걸음.
#      몸통 빠르기 벌 (97 · stand_still_speed) 은 판 전체에서 −0.01 남짓이라 못 배웠고, 몸통이 안 가는 제자리걸음은 못 잡음.
#      관절 빠르기는 발을 구르기만 해도 커지고, 계단 위 자세를 어느 모양으로 강요하지는 않는다.
# ─────────────────────────────────────────────────────────────
_STILL_JV_SAID = [False]


def stand_still_joint_vel(env, command_name: str, threshold: float = 0.05,
                          asset_cfg: SceneEntityCfg = SceneEntityCfg("robot")) -> torch.Tensor:
    """|명령 (앞 · 옆)| + |회전 명령| < threshold 인 개의 관절 빠르기 |rad/s| 합 · 나머지 개는 0 (99-20)."""
    asset = env.scene[asset_cfg.name]
    cmd = env.command_manager.get_command(command_name)
    still = (torch.norm(cmd[:, :2], dim=1) + torch.abs(cmd[:, 2])) < threshold
    jv = asset.data.joint_vel
    jv = jv.torch if hasattr(jv, "torch") else jv
    s = torch.sum(torch.abs(jv), dim=1)
    if not _STILL_JV_SAID[0]:
        _STILL_JV_SAID[0] = True
        print(f"[서기 관절 벌] stand_still_joint_vel · 명령 {threshold:g} 아래인 개의 관절 빠르기 |rad/s| 합 · 관절 {jv.shape[1]}개 · "
              f"지금 그런 개 {int(still.sum())} / {still.numel()} (README 99-20)", flush=True)
    return still.float() * s


# ─────────────────────────────────────────────────────────────
#  99-22: 서 있기 발 디딤 벌 — 명령이 거의 0 인 개의 "땅에 안 닿은 발" 의 수 (접촉 힘 force N 아래).
#  왜 (99-22): 2600 · 99A5a · 99S5b 모두 기다리는 동안 뒷다리 하나를 12~35 cm 든 채 세 다리로 얼어붙는다 (사이안 님이 창으로 봄 · 자취로 확인).
#      관절 빠르기 벌 (99-20) 은 다리를 들고 가만히 있으면 0 이라 이것을 못 잡는다.
# ─────────────────────────────────────────────────────────────
_STILL_AIR_SAID = [False]


def stand_still_feet_air(env, command_name: str, sensor_cfg: SceneEntityCfg, threshold: float = 0.05,
                         force: float = 1.0) -> torch.Tensor:
    """|명령 (앞 · 옆)| + |회전 명령| < threshold 인 개의 땅에 안 닿은 발 (접촉 힘 < force N) 의 수 · 나머지 개는 0 (99-22)."""
    cmd = env.command_manager.get_command(command_name)
    still = (torch.norm(cmd[:, :2], dim=1) + torch.abs(cmd[:, 2])) < threshold
    sensor = env.scene.sensors[sensor_cfg.name]
    f = sensor.data.net_forces_w
    f = f.torch if hasattr(f, "torch") else f
    f = f[:, sensor_cfg.body_ids, :]
    air = torch.norm(f, dim=-1) < force
    if not _STILL_AIR_SAID[0]:
        _STILL_AIR_SAID[0] = True
        print(f"[서기 발 디딤 벌] stand_still_feet_air · 명령 {threshold:g} 아래인 개의 안 닿은 발 (힘 {force:g} N 아래) 의 수 · 발 {f.shape[1]}개 · "
              f"지금 그런 개 {int(still.sum())} / {still.numel()} (README 99-22)", flush=True)
    return still.float() * air.float().sum(dim=1)


# ─────────────────────────────────────────────────────────────
#  99-55: 서 있기 몸통 벌 — 명령이 거의 0 인 개의 몸통 수평 빠르기 (m/s · 몸 좌표 · 97-1 의 stand_still_speed 와 같은 셈 · 줄 이름만 다름).
#  왜 (99-54): 99W5b 는 일곱 가운데 꼼지락 (4) 하나만 못 지남 (가운데 4.6 cm · 기준 3.0) — 멈추기까지 간 거리 2.9 · 멈춘 뒤 움직임 2.0 cm.
#      꼼지락 자가 재는 것 (기다리는 동안 몸이 움직인 거리) 을 그대로 벌함 · 97 (무게 −1 · 판 전체 −0.01) 보다 훨씬 세게 (flat_env_cfg 의 STILL_V_W).
#      줄 이름을 "[서기 몸통 벌]" 로 따로 둔 것은 train99.ps1 이 "[가만히 서기]" (97 · 2600 계보) 줄을 99 에서 없어야 할 줄로 보기 때문.
# ─────────────────────────────────────────────────────────────
_STILL_V_SAID = [False]


def stand_still_body_speed(env, command_name: str, threshold: float = 0.05,
                           asset_cfg: SceneEntityCfg = SceneEntityCfg("robot")) -> torch.Tensor:
    """|명령 (앞 · 옆)| + |회전 명령| < threshold 인 개의 몸통 수평 빠르기 (몸 좌표 · m/s) · 나머지 개는 0 (99-55)."""
    asset = env.scene[asset_cfg.name]
    cmd = env.command_manager.get_command(command_name)
    still = (torch.norm(cmd[:, :2], dim=1) + torch.abs(cmd[:, 2])) < threshold
    v = asset.data.root_lin_vel_b
    v = v.torch if hasattr(v, "torch") else v
    v = torch.norm(v[:, :2], dim=1)
    if not _STILL_V_SAID[0]:
        _STILL_V_SAID[0] = True
        print(f"[서기 몸통 벌] stand_still_body_speed · 명령 {threshold:g} 아래인 개의 몸통 수평 빠르기 (m/s) · "
              f"지금 그런 개 {int(still.sum())} / {still.numel()} (README 99-55)", flush=True)
    return still.float() * v


# ─────────────────────────────────────────────────────────────
#  99-61: 멈추는 순간 벌 — 명령이 걷기 → 거의 0 으로 바뀐 뒤 window 초 동안만 몸통 수평 빠르기 (m/s · 몸 좌표).
#  왜 (99-57 · 59 · 60): 99Y 의 꼼지락은 "멈추는 순간 아래로 3 cm 남짓" 이 정하고, 99Y5c 는 내려가다 참에 막 들어서 서라는 말에 밀리다 뒤집힘.
#      99X 의 서 있기 몸통 벌 (−10 · 서 있는 내내) 은 멈추는 거리를 줄이지 못함 → 멈추는 순간에만 더 세게 (flat_env_cfg 의 STOP_V_W).
#  개마다 "거의 0 이 된 뒤 지난 초" 를 이 함수가 셈 (판 처음 · 이미 서 있던 개는 셈하지 않음).
# ─────────────────────────────────────────────────────────────
_STOPT = {"t": None, "prev": None, "said": False}


def stop_transient_speed(env, command_name: str, threshold: float = 0.05, window: float = 1.0,
                         asset_cfg: SceneEntityCfg = SceneEntityCfg("robot")) -> torch.Tensor:
    """명령 (|앞 · 옆| + |회전|) 이 threshold 아래로 막 내려온 뒤 window 초 동안인 개의 몸통 수평 빠르기 · 나머지 개는 0 (99-61)."""
    asset = env.scene[asset_cfg.name]
    cmd = env.command_manager.get_command(command_name)
    still = (torch.norm(cmd[:, :2], dim=1) + torch.abs(cmd[:, 2])) < threshold
    n = still.numel()
    st = _STOPT
    if st["t"] is None or st["t"].numel() != n:
        st["t"] = torch.full((n,), 1e3, device=still.device)
        st["prev"] = torch.ones(n, dtype=torch.bool, device=still.device)
    dt = float(env.step_dt)
    eb = env.episode_length_buf
    eb = eb.torch if hasattr(eb, "torch") else eb
    fresh = eb <= 1                                            # 판 처음 — 걷다가 멈춘 것이 아님
    new = still & ~st["prev"] & ~fresh
    st["t"] = torch.where(new, torch.zeros_like(st["t"]), st["t"] + dt)
    st["t"] = torch.where(fresh, torch.full_like(st["t"], 1e3), st["t"])
    st["prev"] = still.clone()
    on = still & (st["t"] < window)
    v = asset.data.root_lin_vel_b
    v = v.torch if hasattr(v, "torch") else v
    v = torch.norm(v[:, :2], dim=1)
    if not st["said"]:
        st["said"] = True
        print(f"[멈추는 순간 벌] stop_transient_speed · 명령이 {threshold:g} 아래로 막 내려온 뒤 {window:g}초 동안의 몸통 수평 빠르기 (m/s) · "
              f"지금 그런 개 {int(on.sum())} / {n} (README 99-61)", flush=True)
    return on.float() * v


# ─────────────────────────────────────────────────────────────
#  99-98: 뒷무릎 펴짐 벌 — 뒷다리 (RL · RR) 의 종아리 관절이 threshold (rad) 보다 펴진 만큼의 합 (rad · 0 아래는 0).
#  Go2 의 종아리 관절은 −2.72 (가장 굽힘) ~ −0.84 (가장 폄) · 무릎 안쪽 각 = 180° + 관절각 → −1.05 rad ≈ 120°.
#  왜 (99-97): 99No5c · 99Eo5c 가 2층 층 계단참 들머리에서 굳은 여섯 판 모두 RR 이 한 칸 아래에 남아 종아리 관절이 끝 (132°) 까지 펴진 채
#      발을 한 번 들었다 앞면에 막힌 뒤 다시 안 듦. 보통의 가 오르기에서도 RR 은 120° 넘게 펴는 때가 3.6 % (RL 0.2 %) — 7b (뒤 무릎 좌우 차) 와 같은 쏠림.
#      걷는 개 · 서 있는 개 모두 셈 (기다리는 동안 펴진 다리로 서 있는 것도 같은 자세).
# ─────────────────────────────────────────────────────────────
_REARK_SAID = [False]


def rear_knee_straight(env, threshold: float = -1.05, asset_cfg: SceneEntityCfg = SceneEntityCfg("robot")) -> torch.Tensor:
    """asset_cfg.joint_ids (뒤 종아리 관절 둘) 의 관절각이 threshold 보다 큰 (= 더 펴진) 만큼의 합 (rad) (99-98)."""
    asset = env.scene[asset_cfg.name]
    q = asset.data.joint_pos
    q = q.torch if hasattr(q, "torch") else q
    q = q[:, asset_cfg.joint_ids]
    ex = torch.clamp(q - threshold, min=0.0)
    if not _REARK_SAID[0]:
        _REARK_SAID[0] = True
        names = getattr(asset_cfg, "joint_names", None)
        print(f"[뒷무릎 펴짐 벌] rear_knee_straight · 관절 {q.shape[1]}개 ({names}) · 문턱 {threshold:g} rad · "
              f"지금 문턱 넘은 관절 {int((ex > 0).sum())} / {ex.numel()} (README 99-98)", flush=True)
    return ex.sum(dim=1)


# ─────────────────────────────────────────────────────────────
#  99-111: 뒷발 오래 디딤 벌 — 가라는 명령인데 뒷발이 오래 안 떨어지면.
#  왜 (99-110): 99Eok5c 넓은 시험의 멈춘 두 판이 2층 층 계단참 들머리에서 앞은 참 · RR 은 단에 남은 채 섬 ·
#      7a′ 뒤 짝 1.14 (RR 이 덜 걸음).
#  셈: 걷는 개 (|명령 (앞 · 옆)| + |회전 명령| ≥ cmd_threshold) 의 뒷발 둘마다
#      디딘 시간 = min(접촉 센서의 지금 디딘 시간, 가라는 명령이 이어진 시간) — 멈추라는 동안 디딘 시간은 세지 않음 —
#      을 threshold 초 넘은 만큼 (cap 초에서 자름) 의 합. 서 있는 개는 0.
#  접촉 센서의 track_air_time 이 켜져 있어야 함 (feet_air_time 상이 이미 씀).
# ─────────────────────────────────────────────────────────────
_RSTANCE_SAID = [False]


def rear_stance_long(env, command_name: str, sensor_cfg: SceneEntityCfg, threshold: float = 1.0,
                     cap: float = 1.0, cmd_threshold: float = 0.1) -> torch.Tensor:
    """걷는 개의 뒷발 (sensor_cfg.body_ids) 이 threshold 초 넘게 디딘 만큼 (cap 에서 자름 · 멈추라는 동안은 안 셈) 의 합 (99-111)."""
    cmd = env.command_manager.get_command(command_name)
    moving = (torch.norm(cmd[:, :2], dim=1) + torch.abs(cmd[:, 2])) >= cmd_threshold
    mt = getattr(env, "_rstance_move_t", None)
    if mt is None or mt.shape[0] != moving.shape[0]:
        mt = torch.zeros(moving.shape[0], device=moving.device)
    mt = torch.where(moving, mt + env.step_dt, torch.zeros_like(mt))
    env._rstance_move_t = mt
    sensor = env.scene.sensors[sensor_cfg.name]
    ct = sensor.data.current_contact_time
    if ct is None:
        raise ValueError("[뒷발 오래 디딤 벌] ✖ 접촉 센서에 current_contact_time 이 없습니다 — track_air_time=True 가 필요 (README 99-111)")
    ct = ct.torch if hasattr(ct, "torch") else ct
    ct = ct[:, sensor_cfg.body_ids]
    st = torch.minimum(ct, mt.unsqueeze(1))
    ex = torch.clamp(st - threshold, min=0.0, max=cap)
    if not _RSTANCE_SAID[0]:
        _RSTANCE_SAID[0] = True
        names = getattr(sensor_cfg, "body_names", None)
        print(f"[뒷발 오래 디딤 벌] rear_stance_long · 발 {ct.shape[1]}개 ({names}) · 문턱 {threshold:g}초 · 자름 {cap:g}초 · "
              f"걷는 개 (명령 {cmd_threshold:g} 넘음) {int(moving.sum())} / {moving.numel()} (README 99-111)", flush=True)
    return moving.float() * ex.sum(dim=1)


# ─────────────────────────────────────────────────────────────
#  99-31: 걸음 고르기 벌 — 네 발의 "지난번 공중에 있던 시간" · "지난번 디뎌 있던 시간" 이 서로 다른 만큼 (분산 · 0.5초에서 자름).
#  Isaac Lab 의 Spot 레시피 (air_time_variance_penalty) 와 같은 셈 + **걷는 개만** (명령이 threshold 넘는 개 · 서 있는 개는 발 디딤 벌이 맡음).
#  왜 (99-28 · 99-30): 99U 의 세 씨앗 모두 7a (걸음 수의 쏠림) 에서 걸림 — 어느 다리만 잔걸음을 더 함 (a 앞 좌우 · c 뒤 좌우 · 셋 다 뒤 > 앞).
#  접촉 센서의 track_air_time 이 켜져 있어야 함 (feet_air_time 상이 이미 씀).
# ─────────────────────────────────────────────────────────────
_AIRVAR_SAID = [False]


def feet_air_time_variance(env, command_name: str, sensor_cfg: SceneEntityCfg, threshold: float = 0.05,
                           clip: float = 0.5) -> torch.Tensor:
    """걷는 개 (|명령 (앞 · 옆)| + |회전 명령| ≥ threshold) 의 var(지난 공중 시간) + var(지난 디딘 시간) · 나머지 개는 0 (99-31)."""
    cmd = env.command_manager.get_command(command_name)
    moving = (torch.norm(cmd[:, :2], dim=1) + torch.abs(cmd[:, 2])) >= threshold
    sensor = env.scene.sensors[sensor_cfg.name]
    la, lc = sensor.data.last_air_time, sensor.data.last_contact_time
    if la is None or lc is None:
        raise ValueError("[걸음 고르기 벌] ✖ 접촉 센서에 last_air_time / last_contact_time 이 없습니다 — track_air_time=True 가 필요 (README 99-31)")
    la = la.torch if hasattr(la, "torch") else la
    lc = lc.torch if hasattr(lc, "torch") else lc
    la = torch.clamp(la[:, sensor_cfg.body_ids], max=clip)
    lc = torch.clamp(lc[:, sensor_cfg.body_ids], max=clip)
    v = torch.var(la, dim=1) + torch.var(lc, dim=1)
    if not _AIRVAR_SAID[0]:
        _AIRVAR_SAID[0] = True
        print(f"[걸음 고르기 벌] feet_air_time_variance · 걷는 개 (명령 {threshold:g} 넘음) 의 네 발 공중 · 디딘 시간 분산 ({clip:g}초에서 자름) · "
              f"발 {la.shape[1]}개 · 지금 걷는 개 {int(moving.sum())} / {moving.numel()} (README 99-31)", flush=True)
    return moving.float() * v


# ─────────────────────────────────────────────────────────────
#  82-4: 강등 멈추기 — 이 판에 뒤로 · 거의 0 명령을 한 번이라도 뽑은 개는 줄 (난이도) 을 안 바꿈 (승급도 강등도 없음).
#  왜 (82-3): 뒤로 개는 계단 끝에서 서면 중심에서 1~1.5 m — 강등선 (|명령| × 20초 × 0.5 = 약 2 m) 보다 짧아 늘 강등되고,
#      높은 계단에서 뒤로를 연습할 일이 준다. 나머지 개는 terrain_levels_vel (velocity/mdp/curriculums.py) 그대로.
#  판 끝 (_reset_idx) 에서 커리큘럼은 명령을 다시 뽑기 **전에** 불리므로, 끝난 판의 mix_ever 를 읽을 수 있다.
#  읽은 뒤 지우고, 곧 다시 뽑히는 명령이 새 판의 값을 채운다.
# ─────────────────────────────────────────────────────────────
_HOLD_SAID = [False]


def terrain_levels_vel_hold_mix(env, env_ids, asset_cfg: SceneEntityCfg = SceneEntityCfg("robot")) -> torch.Tensor:
    """terrain_levels_vel 과 같되 mix_ever 인 개는 move_up · move_down 을 모두 끔 (82-4)."""
    asset = env.scene[asset_cfg.name]
    terrain = env.scene.terrain
    command = env.command_manager.get_command("base_velocity")
    distance = torch.linalg.norm(asset.data.root_pos_w.torch[env_ids, :2] - env.scene.env_origins[env_ids, :2], dim=1)
    move_up = distance > terrain.cfg.terrain_generator.size[0] / 2
    move_down = distance < torch.linalg.norm(command[env_ids, :2], dim=1) * env.max_episode_length_s * 0.5
    move_down *= ~move_up
    term = env.command_manager.get_term("base_velocity")
    ever = getattr(term, "mix_ever", None)
    hold = None
    if ever is not None:
        hold = ever[env_ids]
        move_up = move_up & ~hold
        move_down = move_down & ~hold
        ever[env_ids] = False
    if not _HOLD_SAID[0]:
        _HOLD_SAID[0] = True
        _n = int(move_up.numel())
        print(f"[강등 멈추기] terrain_levels_vel_hold_mix · 명령 클래스 {type(term).__name__} · mix_ever "
              + (f"있음 · 이번에 끝난 개 {_n} 중 줄을 안 바꾼 개 {int(hold.sum())}" if ever is not None else "없음 (✖ 모두 원래대로)"), flush=True)
    terrain.update_env_origins(env_ids, move_up, move_down)
    return torch.mean(terrain.terrain_levels.float())


# ─────────────────────────────────────────────────────────────
#  83-1: 꺾인 계단 조각 (switch_terrain.py · flat_env_cfg.py 의 SWITCH_STAIRS) 위의 개를 위한 길잡이 · 커리큘럼
#  놓인 자리 (env_origins = 바닥참 가운데) 에서 본 길: 처음 단 쪽으로 +x → 가운데 참에서 건너편으로 (±y) → 건너편 단을 −x.
#  rig 의 길잡이 (sim_go2.py · 68 · 79) 처럼: 방향은 길의 방향 · 옆 명령 = −2 × (줄에서 왼쪽으로 벗어난 양) (±0.2 에서 자름) ·
#  꺾는 곳 0.3 m 앞에서 다음 줄로 (SB_SWITCH). 앞 · 뒤 명령 (빠르기 · 뒤로 · 거의 0) 은 뽑힌 그대로.
#  지형 조각의 승급 · 강등은 곧은 거리 대신 **길 따라 간 거리 s** 로 (꺾인 계단은 처음과 끝이 1.65 m 밖에 안 떨어짐).
# ─────────────────────────────────────────────────────────────
SWITCH_K_LANE, SWITCH_VY_MAX, SWITCH_PRE = 2.0, 0.2, 0.30
SWITCH_PROMOTE_S, SWITCH_DEMOTE_CAP = 5.0, 2.5
_SW_SAID = [False]


def _switch_state(env):
    """꺾인 계단 조각 위의 개 (번호 · dy · u_mid) — 한 번 셈해 명령 항에 걸어 둠. 없으면 None."""
    term = env.command_manager.get_term("base_velocity")
    st = getattr(term, "_sw_state", None)
    if st is not None:
        return st if st["ids"].numel() > 0 else None
    import numpy as _np
    terrain = env.scene.terrain
    tg = getattr(terrain.cfg, "terrain_generator", None)
    ids = torch.zeros(0, dtype=torch.long, device=env.device)
    st = {"ids": ids}
    if tg is not None and getattr(terrain, "terrain_types", None) is not None:
        names = list(tg.sub_terrains.keys())
        if any(n.startswith("switch_") for n in names):
            pr = _np.array([c.proportion for c in tg.sub_terrains.values()], dtype=float)
            pr /= pr.sum()
            col_kind = [names[int(_np.min(_np.where(i / tg.num_cols + 0.001 < _np.cumsum(pr))[0]))] for i in range(tg.num_cols)]
            from .switch_terrain import switch_offsets
            dy_col = torch.zeros(tg.num_cols, device=env.device)
            u_mid = None
            for i, k in enumerate(col_kind):
                if k.startswith("switch_"):
                    off = switch_offsets(tg.sub_terrains[k])
                    dy_col[i] = off["dy"]
                    u_mid = off["u_mid"]
            types = terrain.terrain_types.to(env.device).long()
            sw = dy_col[types] != 0.0
            ids = sw.nonzero(as_tuple=False).flatten()
            st = {"ids": ids, "dy": dy_col[types][ids], "u_mid": float(u_mid or 0.0)}
            if not _SW_SAID[0]:
                _SW_SAID[0] = True
                print(f"[꺾인 계단] " + " · ".join(f"{n} {col_kind.count(n)}열" for n in names if n.startswith("switch_"))
                      + f" · 그 위의 개 {int(ids.numel())} / {env.num_envs} · 가운데 참까지 {st['u_mid']:.2f} m · 건너편 {float(dy_col.abs().max()):.2f} m"
                      + " · 길잡이 (방향 · 옆 되돌림) · 길 따라 승급 " + f"{SWITCH_PROMOTE_S:.1f} m", flush=True)
    term._sw_state = st
    return st if st["ids"].numel() > 0 else None


def switch_path(p, o, dy, u_mid):
    """길잡이의 셈 (텐서) — p · o: (n, 2) 개 · 놓인 자리 / dy: (n,) 건너편 줄까지 (부호 있음).
    돌려줌: heading (world) · e_left (길의 왼쪽으로 벗어난 양) · s (길 따라 간 거리)."""
    u = p[:, 0] - o[:, 0]
    sg = torch.sign(dy)
    D = dy.abs()
    v = (p[:, 1] - o[:, 1]) * sg
    phase0 = (v < 0.5 * D) & (u < u_mid - SWITCH_PRE)
    phase2 = (~phase0) & (v >= D - SWITCH_PRE)
    phase1 = ~(phase0 | phase2)
    pi = torch.full_like(u, 3.141592653589793)
    heading = torch.where(phase0, torch.zeros_like(u), torch.where(phase2, pi, sg * 0.5 * pi))
    e0 = p[:, 1] - o[:, 1]
    e1 = -sg * (u - u_mid)
    e2 = -(p[:, 1] - (o[:, 1] + dy))
    e_left = torch.where(phase0, e0, torch.where(phase2, e2, e1))
    s0 = u
    s1 = (u_mid - SWITCH_PRE) + torch.clamp(v, min=0.0)
    s2 = (u_mid - SWITCH_PRE) + D + (u_mid - u)
    s = torch.where(phase0, s0, torch.where(phase2, s2, s1))
    return heading, e_left, s


def _switch_guide_old(env):
    st = _switch_state(env)
    if st is None:
        return None
    ids = st["ids"]
    p = env.scene["robot"].data.root_pos_w.torch[ids, :2]
    o = env.scene.env_origins[ids, :2]
    heading, e_left, s = switch_path(p, o, st["dy"], st["u_mid"])
    return ids, heading, e_left, s


# ─────────────────────────────────────────────────────────────
#  99-115: 새 두 조각 (switch2 · lobby · switch_terrain.py) 의 길잡이 — 꺾는 점들을 차례로 따라감.
#  개마다 지금 줄 (seg) 을 기억 (판이 새로 시작하면 0) · 줄 끝 SWITCH_PRE 앞에서 다음 줄로 (명령 갱신 때만 넘김 · 커리큘럼은 읽기만).
#  방향 = 지금 줄의 방향 · 옆 명령 = 옛 꺾인 계단과 같은 셈 (−2 × 왼쪽으로 벗어난 양 · ±0.2) · 승급 = 길 따라 간 거리 > 조각마다의 promote.
# ─────────────────────────────────────────────────────────────
_PATH_SAID = [False]


def _path_state(env):
    term = env.command_manager.get_term("base_velocity")
    st = getattr(term, "_path_state", None)
    if st is not None:
        return st if st["ids"].numel() > 0 else None
    import numpy as _np
    terrain = env.scene.terrain
    tg = getattr(terrain.cfg, "terrain_generator", None)
    st = {"ids": torch.zeros(0, dtype=torch.long, device=env.device)}
    if tg is not None and getattr(terrain, "terrain_types", None) is not None:
        from .switch_terrain import path_of, _poly_len
        names = list(tg.sub_terrains.keys())
        paths = {k: path_of(c) for k, c in tg.sub_terrains.items()}
        if any(v is not None for v in paths.values()):
            pr = _np.array([c.proportion for c in tg.sub_terrains.values()], dtype=float)
            pr /= pr.sum()
            col_kind = [names[int(_np.min(_np.where(i / tg.num_cols + 0.001 < _np.cumsum(pr))[0]))] for i in range(tg.num_cols)]
            P = max(len(v["pts"]) for v in paths.values() if v is not None)
            W = torch.zeros(tg.num_cols, P, 2, device=env.device)
            nseg = torch.zeros(tg.num_cols, dtype=torch.long, device=env.device)
            prom = torch.zeros(tg.num_cols, device=env.device)
            for i, k in enumerate(col_kind):
                v = paths[k]
                if v is None:
                    continue
                pts = list(v["pts"]) + [v["pts"][-1]] * (P - len(v["pts"]))
                W[i] = torch.tensor(pts, dtype=torch.float32, device=env.device)
                nseg[i] = len(v["pts"]) - 1
                prom[i] = float(v["promote"])
            types = terrain.terrain_types.to(env.device).long()
            on = nseg[types] > 0
            ids = on.nonzero(as_tuple=False).flatten()
            seglen = torch.linalg.norm(W[:, 1:] - W[:, :-1], dim=2)                       # (cols, P−1)
            cum = torch.cat([torch.zeros(tg.num_cols, 1, device=env.device), torch.cumsum(seglen, dim=1)], dim=1)
            st = {"ids": ids, "W": W[types][ids], "nseg": nseg[types][ids], "prom": prom[types][ids], "cum": cum[types][ids],
                  "seg": torch.zeros(ids.numel(), dtype=torch.long, device=env.device)}
            if not _PATH_SAID[0]:
                _PATH_SAID[0] = True
                print("[길 따라 99-115] " + " · ".join(f"{k} {col_kind.count(k)}열 (꺾는 점 {len(paths[k]['pts'])} · 길 {_poly_len(paths[k]['pts'], len(paths[k]['pts']) - 1):.2f} m · 승급 {paths[k]['promote']:.2f} m = {paths[k]['key']})"
                                                for k in names if paths[k] is not None)
                      + f" · 그 위의 개 {int(ids.numel())} / {env.num_envs} · 줄 끝 {SWITCH_PRE:.2f} m 앞에서 다음 줄로", flush=True)
    term._path_state = st
    return st if st["ids"].numel() > 0 else None


def _path_guide(env, advance=False):
    st = _path_state(env)
    if st is None:
        return None
    ids = st["ids"]
    n = ids.numel()
    ar = torch.arange(n, device=env.device)
    if advance:
        st["seg"][env.episode_length_buf[ids] == 0] = 0                                    # 판이 새로 시작한 개는 첫 줄부터
    p = env.scene["robot"].data.root_pos_w.torch[ids, :2] - env.scene.env_origins[ids, :2]
    for _ in range(2 if advance else 1):
        k = st["seg"]
        A, B = st["W"][ar, k], st["W"][ar, k + 1]
        d = B - A
        L = torch.linalg.norm(d, dim=1).clamp(min=1e-6)
        t = d / L[:, None]
        rel = p - A
        along = (rel * t).sum(dim=1)
        if not advance:
            break
        nxt = (along > L - SWITCH_PRE) & (k < st["nseg"] - 1)
        if not nxt.any():
            break
        st["seg"] = torch.where(nxt, k + 1, k)
    heading = torch.atan2(t[:, 1], t[:, 0])
    e_left = t[:, 0] * rel[:, 1] - t[:, 1] * rel[:, 0]
    s = st["cum"][ar, k] + torch.clamp(along, min=0.0)
    return ids, heading, e_left, s, st["prom"]


def _switch_guide(env, advance=False):
    """옛 꺾인 계단 (switch_up · down) 과 새 두 조각 (99-115) 의 길잡이를 이어 붙임 — (ids · heading · e_left · s)."""
    a = _switch_guide_old(env)
    b = _path_guide(env, advance=advance)
    if b is None:
        return a
    if a is None:
        return b[:4]
    return tuple(torch.cat([x, y]) for x, y in zip(a, b[:4]))


def _switch_promote(env):
    """_switch_guide 의 ids 와 같은 차례로 개마다 승급 거리 (옛 꺾인 계단은 SWITCH_PROMOTE_S)."""
    a = _switch_guide_old(env)
    b = _path_guide(env)
    parts = []
    if a is not None:
        parts.append(torch.full((a[0].numel(),), SWITCH_PROMOTE_S, device=env.device))
    if b is not None:
        parts.append(b[4])
    return torch.cat(parts) if parts else None


def _switch_side(env):
    """_switch_guide 의 ids 와 같은 차례로 바깥쪽 옆 비키기의 부호 (옛: −sign(dy) · 새 조각: 0 = 안 비킴)."""
    parts = []
    st = _switch_state(env)
    if st is not None:
        parts.append(-torch.sign(st["dy"]))
    ps = _path_state(env)
    if ps is not None:
        parts.append(torch.zeros(ps["ids"].numel(), device=env.device))
    return torch.cat(parts) if parts else None


def path_progress(env, env_ids):
    """눈금자 (보기만 · 99-115): 이번에 끝난 판 가운데 새 두 조각 위의 개가 길 따라 간 거리의 평균 m (terrain_levels 가 원점을 옮기기 전에 셈해 둔 것)."""
    term = env.command_manager.get_term("base_velocity")
    v = getattr(term, "_path_stat", None)
    return torch.tensor(float(v[0]) if v else 0.0, device=env.device)


def path_pass(env, env_ids):
    """눈금자 (보기만 · 99-115): 이번에 끝난 판 가운데 새 두 조각 위의 개 중 승급 거리 (겨냥한 꺾는 곳 지남) 를 넘은 몫."""
    term = env.command_manager.get_term("base_velocity")
    v = getattr(term, "_path_stat", None)
    return torch.tensor(float(v[1]) if v else 0.0, device=env.device)


def path_level(env, env_ids):
    """눈금자 (보기만 · 99-115): 새 두 조각 위의 개 모두의 지형 단계 평균."""
    st = _path_state(env)
    if st is None:
        return torch.zeros((), device=env.device)
    return torch.mean(env.scene.terrain.terrain_levels[st["ids"]].float())


def switch_progress(env, env_ids):
    """눈금자 (보기만): 판이 끝난 개 가운데 꺾인 계단 위의 개가 길 따라 간 거리의 평균 (없으면 0). terrain_levels 보다 먼저."""
    g = _switch_guide(env)
    if g is None:
        return torch.zeros((), device=env.device)
    ids, _h, _e, s = g
    full = torch.full((env.num_envs,), float("nan"), device=env.device)
    full[ids] = s
    sel = full[torch.as_tensor(env_ids, device=env.device, dtype=torch.long)]
    sel = sel[~torch.isnan(sel)]
    return sel.mean() if sel.numel() > 0 else torch.zeros((), device=env.device)


def terrain_levels_vel_hold_mix_switch(env, env_ids, asset_cfg: SceneEntityCfg = SceneEntityCfg("robot")) -> torch.Tensor:
    """terrain_levels_vel_hold_mix 와 같되, 꺾인 계단 위의 개는 곧은 거리 대신 길 따라 간 거리 s 로
    (승급 s > 5.0 m · 강등 s < min(|명령| × 판 길이 × 0.5, 2.5 m)) — 83-1. 섞인 개는 그대로 줄을 안 바꿈 (82-4)."""
    asset = env.scene[asset_cfg.name]
    terrain = env.scene.terrain
    command = env.command_manager.get_command("base_velocity")
    eids = torch.as_tensor(env_ids, device=env.device, dtype=torch.long).flatten() if not isinstance(env_ids, slice) \
        else torch.arange(env.num_envs, device=env.device)[env_ids]
    distance = torch.linalg.norm(asset.data.root_pos_w.torch[eids, :2] - env.scene.env_origins[eids, :2], dim=1)
    cmdn = torch.linalg.norm(command[eids, :2], dim=1)
    move_up = distance > terrain.cfg.terrain_generator.size[0] / 2
    move_down = distance < cmdn * env.max_episode_length_s * 0.5
    g = _switch_guide(env)
    if g is not None:
        ids, _h, _e, s = g
        full = torch.full((env.num_envs,), float("nan"), device=env.device)
        full[ids] = s
        fprom = torch.full((env.num_envs,), SWITCH_PROMOTE_S, device=env.device)
        fprom[ids] = _switch_promote(env)                                               # 99-115: 조각마다의 승급 거리
        se = full[eids]
        sw = ~torch.isnan(se)
        se0 = torch.nan_to_num(se, nan=0.0)
        move_up = torch.where(sw, se0 > fprom[eids], move_up)
        pg = _path_guide(env)                                                           # 99-115: 눈금자용 — 원점을 옮기기 전에 셈해 둠
        if pg is not None:
            fp = torch.zeros(env.num_envs, dtype=torch.bool, device=env.device)
            fp[pg[0]] = True
            fs = torch.zeros(env.num_envs, device=env.device)
            fs[pg[0]] = pg[3]
            fpr = torch.zeros(env.num_envs, device=env.device)
            fpr[pg[0]] = pg[4]
            sel = fp[eids]
            if sel.any():
                env.command_manager.get_term("base_velocity")._path_stat = (float(fs[eids][sel].mean()), float((fs[eids][sel] > fpr[eids][sel]).float().mean()))
        move_down = torch.where(sw, se0 < torch.clamp(cmdn * env.max_episode_length_s * 0.5, max=SWITCH_DEMOTE_CAP), move_down)
    move_down = move_down & ~move_up
    term = env.command_manager.get_term("base_velocity")
    ever = getattr(term, "mix_ever", None)
    if ever is not None:
        hold = ever[eids]
        move_up = move_up & ~hold
        move_down = move_down & ~hold
        ever[eids] = False
    terrain.update_env_origins(eids, move_up, move_down)
    return torch.mean(terrain.terrain_levels.float())
