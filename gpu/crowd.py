"""A crowd of Pips on NVIDIA Warp: thousands of robots, each in its own messy world.

    python -m gpu.crowd --robots 4096          on a computer with an NVIDIA GPU
    python -m gpu.crowd --robots 64            also works on a normal CPU, slowly

This uses MuJoCo Warp, the version of MuJoCo written in NVIDIA Warp. The robot
file and the trained brain are exactly the ones in the browser demo. Every robot
gets a different load, grip, motor strength and delay, plus two pushes. The
script prints how many are still standing and how fast the simulation ran.
"""
import argparse
import time

import mujoco
import mujoco_warp as mjw
import numpy as np
import warp as wp

from train.env import FALL_ANGLE, FRAMES, FRAME_SIZE, MAX_TORQUE, NOISE_SCALE, PUSH_STEPS, PipEnv, SUBSTEPS, messy_world
from train.evaluate import JsonPolicy

VARIED = ["body_mass", "body_inertia", "body_subtreemass", "body_invweight0", "dof_invweight0", "geom_friction"]


def rotation(q):
    """Quaternions (n, 4) to the parts of the rotation matrix we need."""
    w, x, y, z = q.T
    return 1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--robots", type=int, default=4096)
    p.add_argument("--brain", choices=["perfect", "messy"], default="messy")
    p.add_argument("--seconds", type=float, default=10)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    wp.config.log_level = wp.LOG_WARNING      # hide the long compile messages
    n, rng = a.robots, np.random.default_rng(a.seed)
    policy = JsonPolicy(f"web/assets/{a.brain}.json")

    # Each robot needs its own physics numbers. Build up to 256 different worlds and share them out.
    env, worlds = PipEnv(), [messy_world(rng) for _ in range(min(n, 256))]
    fields = {k: [] for k in VARIED}
    for w in worlds:
        env.set_world(w)
        for k in VARIED:
            fields[k].append(np.array(getattr(env.model, k), dtype=np.float32))
    pick = np.arange(n) % len(worlds)
    motor = np.array([w.motor for w in worlds])[pick, None]
    delay = np.array([w.delay_steps for w in worlds])[pick]
    noise = np.array([w.noise for w in worlds])[pick, None]

    env.reset()
    model = mjw.put_model(env.model)
    data = mjw.make_data(env.model, nworld=n)
    for k in VARIED:
        old = getattr(model, k)
        setattr(model, k, wp.array(np.stack(fields[k])[pick], dtype=old.dtype))
    data.qpos.assign(np.tile(env.data.qpos, (n, 1)).astype(np.float32))

    graph = None
    if wp.get_device().is_cuda:                      # record the physics once, replay it fast
        with wp.ScopedCapture() as cap:
            for _ in range(SUBSTEPS):
                mjw.step(model, data)
        graph = cap.graph

    last, queue = np.zeros((n, 2)), np.zeros((5, n, 2))
    standing, steps = np.ones(n, bool), int(a.seconds * 50)
    push_at, force = {100, 300}, np.zeros((n, 6), np.float32)
    push_left, frames, physics = 0, None, 0.0
    layers = policy.layers

    for t in range(steps + 1):
        q, v = data.qpos.numpy(), data.qvel.numpy()
        r00, r10, r02, r12, r22 = rotation(q[:, 3:7])
        yaw = np.arctan2(r10, r00); c, s = np.cos(yaw), np.sin(yaw)
        pitch = np.arctan2(r02 * c + r12 * s, r22)
        standing &= (np.abs(pitch) < FALL_ANGLE) & (r22 > np.cos(FALL_ANGLE))
        if t == steps:
            break
        frame = np.stack([pitch, v[:, 4] * .2, c * v[:, 0] + s * v[:, 1], np.clip(c * q[:, 0] + s * q[:, 1], -1.5, 1.5),
                          np.clip(yaw, -1.5, 1.5), v[:, 5] * .2, last[:, 0], last[:, 1]], 1)
        frame += noise * NOISE_SCALE * rng.standard_normal((n, FRAME_SIZE))
        frames = [frame] * FRAMES if frames is None else frames[1:] + [frame]

        x = np.concatenate(frames, 1)
        for i, (w, b) in enumerate(layers):
            x = x @ w.T + b
            if i < len(layers) - 1:
                x = np.tanh(x)
        last = np.clip(x, -1, 1) * standing[:, None]
        queue = np.roll(queue, 1, axis=0); queue[0] = last
        data.ctrl.assign((queue[delay, np.arange(n)] * motor * MAX_TORQUE).astype(np.float32))

        if t in push_at:
            angle = rng.choice([0, np.pi], n) + rng.uniform(-0.5, 0.5, n)
            size = 3.0 / (PUSH_STEPS * SUBSTEPS * env.model.opt.timestep)
            force[:, 0], force[:, 1] = size * np.cos(angle), size * np.sin(angle)
            push_left = PUSH_STEPS
        xfrc = np.zeros((n, env.model.nbody, 6), np.float32)
        if push_left:
            arm = 0.35 * np.stack([r02, r12, r22], 1) - (data.xipos.numpy()[:, env.chassis] - data.xpos.numpy()[:, env.chassis])
            xfrc[:, env.chassis, :3] = force[:, :3]; xfrc[:, env.chassis, 3:] = np.cross(arm, force[:, :3])
            push_left -= 1
        data.xfrc_applied.assign(xfrc)

        start = time.perf_counter()
        if graph:
            wp.capture_launch(graph)
        else:
            for _ in range(SUBSTEPS):
                mjw.step(model, data)
        wp.synchronize()
        if t > 0:                                    # the first step includes compiling
            physics += time.perf_counter() - start

    rate = n * SUBSTEPS * (steps - 1) / physics
    print(f"\nDevice               {wp.get_device().name}")
    print(f"Robots               {n:,} in {len(worlds)} different worlds ({a.brain}-sim brain)")
    print(f"Still standing       {standing.sum():,} ({100 * standing.mean():.1f}%) after {a.seconds:.0f} seconds and two pushes")
    print(f"Physics speed        {rate:,.0f} robot steps per second")


if __name__ == "__main__":
    main()
