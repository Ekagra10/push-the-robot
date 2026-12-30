"""Record one run in Python. parity.test.mjs replays it in JavaScript."""
import json
from pathlib import Path

from train.env import PipEnv, World
from train.evaluate import JsonPolicy

root = Path(__file__).resolve().parents[1]
CASES = [
    dict(brain="messy", world=dict(load_kg=0.0, grip=1.0, motor=1.0, delay_steps=0, noise=0.0), push=(3.0, 0.3)),
    dict(brain="messy", world=dict(load_kg=2.0, grip=0.4, motor=0.7, delay_steps=2, noise=0.0), push=(3.0, 3.4)),
    dict(brain="perfect", world=dict(load_kg=0.0, grip=1.0, motor=1.0, delay_steps=0, noise=0.0), push=(2.0, 0.0)),
]


def run(case, steps=150):
    env, policy = PipEnv(), JsonPolicy(root / f"web/assets/{case['brain']}.json")
    env.set_world(World(**case["world"]))
    obs, path = env.reset(tilt=0.05), []
    for t in range(steps):
        if t == 50:
            env.push(*case["push"])
        obs, _, _ = env.step(policy(obs))
        path.append([float(env.data.qpos[0]), float(env.pitch_yaw()[0])])
    return path


if __name__ == "__main__":
    out = [{**c, "path": run(c)} for c in CASES]
    (root / "tests/parity.json").write_text(json.dumps(out))
    print("saved tests/parity.json")
