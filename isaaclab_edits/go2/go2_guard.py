# go2_guard.py — 99-27: 보상 지킴 — rsl_rl PPO 가 한 걸음의 보상을 받을 때 무한대 · NaN 을 0 으로, 지나치게 큰 값을 ±LIM 으로 자름.
#   왜 (99-26): 99U5b 의 3164번째에 returns 에 무한대가 들어가 (물리가 한 판에서 터진 것으로 짐작) 학습이 무너지고 대칭이 깨진 채 굳었다.
#   NaN 감시 (ppo.py · 2026-09 고침) 는 그 갱신을 버렸지만, 그 직후의 큰 (유한) 값들로 한 번 크게 잘못 갱신됐다.
#   한 걸음의 보상은 보통 ±0.1 안팎 (dt 0.02 를 곱한 값) — LIM = 10 은 그 100배라 보통의 학습에는 손대지 않는다.
#   일이 생길 때마다 "[보상 지킴] …" 줄을 찍음 (처음 20번 · 그 뒤 100번마다). flat_env_cfg.py 의 REW_GUARD 가 켜졌을 때만 · 그 학습 과정 안에서만.
import torch

LIM = 10.0
_N = {"bad": 0, "big": 0, "calls": 0, "said": 0}


def install():
    import rsl_rl.algorithms.ppo as _ppo
    if getattr(_ppo, "_robotdog_guard99", False):
        return
    _orig = _ppo.PPO.process_env_step

    def _guarded(self, obs, rewards, dones, extras):
        _N["calls"] += 1
        bad = ~torch.isfinite(rewards)
        nb = int(bad.sum())
        if nb:
            rewards = torch.where(bad, torch.zeros_like(rewards), rewards)
        big = rewards.abs() > LIM
        ng = int(big.sum())
        if ng:
            rewards = rewards.clamp(-LIM, LIM)
        if nb or ng:
            _N["bad"] += nb
            _N["big"] += ng
            _N["said"] += 1
            if _N["said"] <= 20 or _N["said"] % 100 == 0:
                print(f"[보상 지킴] 걸음 {_N['calls']} (약 {_N['calls'] // 24}번째) · 무한대 · NaN {nb} 개 → 0 · ±{LIM:g} 넘는 값 {ng} 개 → 자름"
                      f" · 지금까지 {_N['bad']} · {_N['big']} (README 99-27)", flush=True)
        return _orig(self, obs, rewards, dones, extras)

    _ppo.PPO.process_env_step = _guarded
    _ppo._robotdog_guard99 = True
    print(f"[보상 지킴] 켬 — 한 걸음의 보상에서 무한대 · NaN → 0 · ±{LIM:g} 넘으면 자름 (README 99-27)", flush=True)


# ─────────────────────────────────────────────────────────────
#  99-93: 관측 지킴 — 한 마리의 물리가 터져 관측이 아주 커지거나 무한대 · NaN 이 되면, 가치 망이 폭주해 학습이 무너짐
#      (99U5b 3164 · 99P5a 4185 · 99N5c 2349 · 4802 — 보상 지킴 (위) 은 보상만 자르고 관측은 못 막음 · 99-91).
#  하는 일 (이 학습 과정 안에서만 · flat_env_cfg.py 의 OBS_GUARD 가 켜졌을 때만):
#    1. PPO.act 가 받는 관측 — 무한대 · NaN → 0 · ±OBS_LIM 넘으면 자름 (정책 · 가치 망 · 저장되는 경험 모두 자른 값을 씀).
#    2. PPO.process_env_step — 다음 관측도 같이 자르고, 관측이나 보상이 비정상인 마리 (이번 걸음 · 직전 act 때) 는
#       보상 0 · 끝난 판 (done) 으로 표시 → 그 마리의 경험이 가치 망의 부트스트랩을 타고 퍼지지 않음.
#  보통의 관측은 ±10 안 (높이 스캔 · 비례 맞춘 속도 · 관절) — OBS_LIM = 100 은 그 10배라 보통의 학습에는 손대지 않음.
#  일이 생길 때마다 "[관측 지킴] …" 줄 (처음 20번 · 그 뒤 100번마다) · 가장 큰 |관측| 과 어느 칸인지 적음.
# ─────────────────────────────────────────────────────────────
OBS_LIM = 100.0
_O = {"calls": 0, "acts": 0, "bad_rows": 0, "said": 0, "prev": None}


def _clean(obs):
    """TensorDict (또는 텐서) 의 관측을 자르고, 비정상인 줄 (마리) 의 표시 · 가장 큰 |값| · 그 칸 이름을 돌려줌."""
    if isinstance(obs, torch.Tensor):
        items = [("obs", obs)]
    else:
        items = [(k, obs[k]) for k in obs.keys()]
    bad = None
    worst, wk, nf = 0.0, "", 0
    out = {}
    for k, v in items:
        if not torch.is_floating_point(v):
            out[k] = v
            continue
        fin = torch.isfinite(v)
        rb = (~fin) | (v.abs() > OBS_LIM)
        rb = rb.reshape(rb.shape[0], -1).any(1)
        bad = rb if bad is None else (bad | rb)
        if bool(rb.any()):
            m = float(torch.where(fin, v.abs(), torch.zeros_like(v)).max())
            nf += int((~fin).sum())
            if m > worst:
                worst, wk = m, k
            v = torch.nan_to_num(v, nan=0.0, posinf=OBS_LIM, neginf=-OBS_LIM).clamp(-OBS_LIM, OBS_LIM)
        out[k] = v
    if isinstance(obs, torch.Tensor):
        new = out["obs"]
    else:
        new = obs
        for k, v in out.items():
            new[k] = v
    return new, bad, worst, (f"{wk} · 무한대·NaN 칸 {nf}" if nf else wk)


def install_obs():
    import rsl_rl.algorithms.ppo as _ppo
    if getattr(_ppo, "_robotdog_obsguard99", False):
        return
    _orig_act = _ppo.PPO.act
    _orig_step = _ppo.PPO.process_env_step

    def _act(self, obs, *a, **k):
        _O["acts"] += 1
        obs, bad, worst, wk = _clean(obs)
        _O["prev"] = bad
        if bad is not None and bool(bad.any()):
            _say("act", int(bad.sum()), worst, wk)
        return _orig_act(self, obs, *a, **k)

    def _step(self, obs, rewards, dones, extras, *a, **k):
        _O["calls"] += 1
        obs, bad, worst, wk = _clean(obs)
        rbad = (~torch.isfinite(rewards)) | (rewards.abs() > LIM)
        rbad = rbad.reshape(rbad.shape[0], -1).any(1) if rbad.dim() > 1 else rbad
        allbad = rbad if bad is None else (bad | rbad)
        if _O["prev"] is not None and _O["prev"].shape == allbad.shape:
            allbad = allbad | _O["prev"]
        n = int(allbad.sum())
        if n:
            m = allbad.reshape(-1, *([1] * (rewards.dim() - 1))) if rewards.dim() > 1 else allbad
            rewards = torch.where(m, torch.zeros_like(rewards), torch.nan_to_num(rewards, nan=0.0, posinf=0.0, neginf=0.0))
            md = allbad.reshape(-1, *([1] * (dones.dim() - 1))) if dones.dim() > 1 else allbad
            dones = torch.where(md, torch.ones_like(dones), dones)
            _O["bad_rows"] += n
            _say("step", n, worst, wk)
        _O["prev"] = None
        return _orig_step(self, obs, rewards, dones, extras, *a, **k)

    def _say(where, n, worst, wk):
        _O["said"] += 1
        if _O["said"] <= 20 or _O["said"] % 100 == 0:
            print(f"[관측 지킴] 걸음 {_O['calls']} (약 {_O['calls'] // 24}번째) · {where} · 비정상 마리 {n} · 가장 큰 유한 |관측| {worst:.3g} ({wk})"
                  f" → 자름 (±{OBS_LIM:g}) · 그 마리는 보상 0 · 끝난 판으로 · 지금까지 {_O['bad_rows']} 마리·걸음 (README 99-93)", flush=True)

    _ppo.PPO.act = _act
    _ppo.PPO.process_env_step = _step
    _ppo._robotdog_obsguard99 = True
    print(f"[관측 지킴] 켬 — 관측의 무한대 · NaN → 0 · ±{OBS_LIM:g} 넘으면 자름 · 관측이나 보상이 비정상인 마리는 보상 0 · 끝난 판으로 (README 99-93)", flush=True)
