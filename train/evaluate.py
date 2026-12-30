"""Test the trained robots and save every number used in the README.

    python -m train.evaluate

Each trial lasts 10 seconds with two pushes. "Survived" means the robot was
still standing at the end. Both robots face exactly the same trials.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from .env import PERFECT, PipEnv, World, messy_world

STEPS = 500


class JsonPolicy:
    """Runs the exported network with plain numpy, the same maths the browser uses."""

    def __init__(self, path):
        self.layers = [(np.array(l["w"]), np.array(l["b"])) for l in json.loads(Path(path).read_text())["layers"]]

    def __call__(self, obs):
        x = np.asarray(obs, dtype=float)
        for i, (w, b) in enumerate(self.layers):
            x = w @ x + b
            if i < len(self.layers) - 1:
                x = np.tanh(x)
        return np.clip(x, -1, 1)


def trial(env, policy, world, rng, push=3.0):
    env.set_world(world)
    obs = env.reset(tilt=rng.uniform(-0.05, 0.05))
    when = {100, 300}
    for t in range(STEPS):
        if t in when:
            env.push(push, rng.choice([0, np.pi]) + rng.uniform(-0.5, 0.5))
        obs, _, fell = env.step(policy(obs))
        if fell:
            return False
    return True


# One thing changed at a time, then everything at once.
TESTS = {
    "Perfect world": lambda r: PERFECT,
    "Heavy load (3 kg)": lambda r: World(load_kg=3.0),
    "Slippery floor (0.25 grip)": lambda r: World(grip=0.25),
    "Weak motors (60%)": lambda r: World(motor=0.6),
    "Late commands (60 ms)": lambda r: World(delay_steps=3),
    "Everything mixed": lambda r: messy_world(r),
    "Harder than practice": lambda r: World(load_kg=r.uniform(3, 4), grip=r.uniform(0.2, 0.3), motor=r.uniform(0.5, 0.65), delay_steps=int(r.integers(2, 5)), noise=1.0),
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--policies", default="policies")
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--trials", type=int, default=200)
    p.add_argument("--out", default="results/survival.csv")
    a = p.parse_args()
    env, rows = PipEnv(), []
    for test, make in TESTS.items():
        for world in ("perfect", "messy"):
            for seed in a.seeds:
                policy = JsonPolicy(f"{a.policies}/{world}_seed{seed}.json")
                rng = np.random.default_rng(1000)          # same trials for everyone
                env.rng = np.random.default_rng(2000)
                ok = sum(trial(env, policy, make(rng), rng) for _ in range(a.trials))
                rows.append({"test": test, "trained_in": world, "seed": seed, "trials": a.trials, "survived": ok})
        line = {w: 100 * sum(r["survived"] for r in rows if r["test"] == test and r["trained_in"] == w) / (a.trials * len(a.seeds)) for w in ("perfect", "messy")}
        print(f"{test:28s} perfect-sim robot {line['perfect']:5.1f}%   messy-sim robot {line['messy']:5.1f}%", flush=True)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main()
