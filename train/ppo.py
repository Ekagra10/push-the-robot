"""Train Pip with PPO, a standard reinforcement learning method.

    python -m train.ppo --world perfect
    python -m train.ppo --world messy

Both robots get the same network, the same rewards, the same random pushes and
the same amount of training. The only difference is the world they train in.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from .env import FRAME_SIZE, FRAMES, OBS_SIZE, PERFECT, PipEnv, messy_world

EPISODE_STEPS = 500     # 10 seconds
MAX_PUSH = 4.0          # newton seconds


class Policy(nn.Module):
    def __init__(self, hidden=64):
        super().__init__()
        def net(out, gain):
            layers = [nn.Linear(OBS_SIZE, hidden), nn.Tanh(), nn.Linear(hidden, hidden), nn.Tanh(), nn.Linear(hidden, out)]
            for i, l in enumerate(layers):
                if isinstance(l, nn.Linear):
                    nn.init.orthogonal_(l.weight, gain if i == 4 else 2**0.5)
                    nn.init.zeros_(l.bias)
            return nn.Sequential(*layers)
        self.actor, self.critic = net(2, 0.01), net(1, 1.0)
        self.log_std = nn.Parameter(torch.full((2,), -0.5))

    def dist(self, obs):
        return torch.distributions.Normal(self.actor(obs), self.log_std.clamp(-3, 0.5).exp())


class PracticeYard:
    """Many robots training at once, each pushed at random moments."""

    def __init__(self, n, messy, seed):
        self.rng = np.random.default_rng(seed)
        self.messy = messy
        self.envs = [PipEnv(seed + i) for i in range(n)]
        self.t = self.rng.integers(0, EPISODE_STEPS, n)
        self.obs = np.stack([self._new(e) for e in self.envs])

    def _new(self, env):
        env.set_world(messy_world(self.rng) if self.messy else PERFECT)
        return env.reset(tilt=self.rng.uniform(-0.15, 0.15), pitch_rate=self.rng.uniform(-0.5, 0.5))

    def step(self, actions):
        n = len(self.envs)
        rew, done, cut = np.zeros(n, np.float32), np.zeros(n, bool), np.zeros(n, bool)
        last_obs = np.zeros_like(self.obs)
        for i, env in enumerate(self.envs):
            if self.rng.random() < 0.01:        # about one push every 2 seconds
                angle = self.rng.choice([0, np.pi]) + self.rng.uniform(-0.6, 0.6)
                env.push(self.rng.uniform(0, MAX_PUSH), angle)
            obs, rew[i], done[i] = env.step(actions[i])
            last_obs[i] = obs
            self.t[i] += 1
            cut[i] = self.t[i] >= EPISODE_STEPS
            if done[i] or cut[i]:
                self.t[i] = 0
                obs = self._new(env)
            self.obs[i] = obs
        return self.obs.copy(), rew, done, cut & ~done, last_obs


def export(policy, path, info):
    layers = [m for m in policy.actor if isinstance(m, nn.Linear)]
    path.write_text(json.dumps({
        **info, "frames": FRAMES, "frame_size": FRAME_SIZE,
        "layers": [{"w": np.round(l.weight.detach().numpy(), 5).tolist(), "b": np.round(l.bias.detach().numpy(), 5).tolist()} for l in layers],
    }))


def train(world, steps, seed, n_envs=64, horizon=128, out="policies"):
    torch.manual_seed(seed); torch.set_num_threads(1)
    yard, policy = PracticeYard(n_envs, world == "messy", seed), Policy()
    opt = torch.optim.Adam(policy.parameters(), lr=3e-4, eps=1e-5)
    gamma, lam, clip = 0.99, 0.95, 0.2
    updates, log, start = steps // (n_envs * horizon), [], time.time()
    obs = torch.as_tensor(yard.obs)
    for u in range(updates):
        for g in opt.param_groups: g["lr"] = 3e-4 * (1 - u / updates) + 1e-5
        O, A, L, R, D, V, N = [], [], [], [], [], [], []
        with torch.no_grad():
            for _ in range(horizon):
                d = policy.dist(obs); a = d.sample()
                nxt, r, done, cut, last = yard.step(a.numpy())
                next_value = policy.critic(torch.as_tensor(last))[:, 0] * torch.as_tensor(~done)
                O.append(obs); A.append(a); L.append(d.log_prob(a).sum(-1)); V.append(policy.critic(obs)[:, 0])
                R.append(torch.as_tensor(r)); D.append(torch.as_tensor(done | cut)); N.append(next_value)
                obs = torch.as_tensor(nxt)
            adv, last_adv = [], torch.zeros(n_envs)
            for t in reversed(range(horizon)):
                delta = R[t] + gamma * N[t] - V[t]
                last_adv = delta + gamma * lam * last_adv * (~D[t])
                adv.insert(0, last_adv)
        O, A, L, V, adv = (torch.cat(x) for x in (O, A, L, V, adv))
        ret = adv + V
        for _ in range(6):
            for idx in torch.randperm(len(O)).split(1024):
                d = policy.dist(O[idx]); lp = d.log_prob(A[idx]).sum(-1)
                ratio = (lp - L[idx]).exp(); ad = adv[idx]; ad = (ad - ad.mean()) / (ad.std() + 1e-8)
                loss = -torch.min(ratio * ad, ratio.clamp(1 - clip, 1 + clip) * ad).mean()
                loss = loss + 0.5 * (policy.critic(O[idx])[:, 0] - ret[idx]).pow(2).mean() - 0.002 * d.entropy().sum(-1).mean()
                opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(policy.parameters(), 0.5); opt.step()
        falls = int((torch.stack(N) == 0).sum())
        log.append({"steps": (u + 1) * n_envs * horizon, "reward": float(torch.stack(R).mean()), "falls": falls})
        if u % 20 == 0 or u == updates - 1:
            print(f"{world:8s} step {log[-1]['steps']:>8,}  reward {log[-1]['reward']:+.3f}  falls {falls:4d}  {time.time() - start:5.0f}s", flush=True)
    Path(out).mkdir(exist_ok=True)
    name = f"{world}_seed{seed}"
    torch.save(policy.state_dict(), f"{out}/{name}.pt")
    export(policy, Path(out) / f"{name}.json", {"world": world, "seed": seed, "steps": log[-1]["steps"]})
    (Path(out) / f"{name}_log.json").write_text(json.dumps(log))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--world", choices=["perfect", "messy"], required=True)
    p.add_argument("--steps", type=int, default=3_000_000)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out", default="policies")
    a = p.parse_args()
    train(a.world, a.steps, a.seed, out=a.out)
