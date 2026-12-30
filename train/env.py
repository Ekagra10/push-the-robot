"""Pip, a two-wheel balancing robot, simulated in MuJoCo.

One World holds one robot. The World settings are the things a real robot never
gets exactly right: how heavy the load is, how grippy the floor is, how strong
the motors are, and how late the commands arrive.
"""
from dataclasses import dataclass, asdict
from pathlib import Path

import mujoco
import numpy as np

ROBOT_XML = Path(__file__).resolve().parents[1] / "robot" / "robot.xml"

SUBSTEPS = 4            # physics runs at 200 Hz, the policy at 50 Hz
MAX_TORQUE = 3.0        # newton metres per wheel at full motor strength
WHEEL_RADIUS = 0.10
FRAMES = 4              # the policy sees the last 4 moments, not just one
FRAME_SIZE = 8
OBS_SIZE = FRAMES * FRAME_SIZE
LOAD_HALF_SIZE = 0.055
FALL_ANGLE = 0.9        # radians, about 52 degrees
PUSH_STEPS = 5          # a push lasts 0.1 seconds


@dataclass
class World:
    load_kg: float = 0.0
    grip: float = 1.0
    motor: float = 1.0
    delay_steps: int = 0        # 1 step = 20 ms
    noise: float = 0.0

    def as_dict(self):
        return asdict(self)


PERFECT = World()


def messy_world(rng: np.random.Generator) -> World:
    """Draw a new imperfect world. This one function is domain randomization."""
    return World(
        load_kg=float(rng.uniform(0.0, 3.0)),
        grip=float(rng.uniform(0.25, 1.1)),
        motor=float(rng.uniform(0.6, 1.0)),
        delay_steps=int(rng.integers(0, 4)),
        noise=float(rng.uniform(0.0, 1.0)),
    )


NOISE_SCALE = np.array([0.01, 0.08, 0.03, 0.01, 0.01, 0.08, 0.0, 0.0])


class PipEnv:
    def __init__(self, seed: int = 0):
        self.model = mujoco.MjModel.from_xml_path(str(ROBOT_XML))
        self.data = mujoco.MjData(self.model)
        self.rng = np.random.default_rng(seed)
        geom = lambda n: mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_GEOM, n)
        body = lambda n: mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, n)
        self.grip_geoms = [geom("floor"), geom("left_wheel"), geom("right_wheel")]
        self.load_body, self.chassis = body("load"), body("chassis")
        self.set_world(PERFECT)
        self.reset()

    # ---- world settings -------------------------------------------------
    def set_world(self, world: World):
        self.world = world
        mass = max(world.load_kg, 0.001)
        side = 2 * LOAD_HALF_SIZE
        self.model.body_mass[self.load_body] = mass
        self.model.body_inertia[self.load_body] = mass * side**2 / 6
        for g in self.grip_geoms:
            self.model.geom_friction[g, 0] = world.grip
        mujoco.mj_setConst(self.model, self.data)

    # ---- episode --------------------------------------------------------
    def reset(self, tilt: float = 0.0, pitch_rate: float = 0.0):
        mujoco.mj_resetData(self.model, self.data)
        self.data.qpos[3:7] = [np.cos(tilt / 2), 0, np.sin(tilt / 2), 0]
        self.data.qvel[4] = pitch_rate
        mujoco.mj_forward(self.model, self.data)
        self.last_action = np.zeros(2)
        self.queue = [np.zeros(2) for _ in range(self.world.delay_steps)]
        self.push_left, self.push_force = 0, np.zeros(3)
        frame = self._frame()
        self.frames = [frame] * FRAMES
        return self._obs()

    def push(self, newton_seconds: float, angle: float = 0.0):
        """Shove the robot at chest height. angle 0 pushes it straight ahead."""
        force = newton_seconds / (PUSH_STEPS * SUBSTEPS * self.model.opt.timestep)
        self.push_force = np.array([force * np.cos(angle), force * np.sin(angle), 0.0])
        self.push_left = PUSH_STEPS

    def _apply_push(self):
        xfrc = self.data.xfrc_applied[self.chassis]
        xfrc[:] = 0
        if self.push_left > 0:
            point = self.data.xpos[self.chassis] + 0.35 * self.up()
            arm = point - self.data.xipos[self.chassis]
            xfrc[:3] = self.push_force
            xfrc[3:] = np.cross(arm, self.push_force)
            self.push_left -= 1

    # ---- what the robot can sense ---------------------------------------
    def up(self):
        return self.data.xmat[self.chassis].reshape(3, 3)[:, 2]

    def pitch_yaw(self):
        r = self.data.xmat[self.chassis].reshape(3, 3)
        yaw = np.arctan2(r[1, 0], r[0, 0])
        lean = r[0, 2] * np.cos(yaw) + r[1, 2] * np.sin(yaw)
        return np.arctan2(lean, r[2, 2]), yaw

    def _frame(self):
        pitch, yaw = self.pitch_yaw()
        q, v = self.data.qpos, self.data.qvel
        c, s = np.cos(yaw), np.sin(yaw)
        frame = np.array([
            pitch,
            v[4] * 0.2,                                    # pitch rate
            c * v[0] + s * v[1],                           # forward speed
            np.clip(c * q[0] + s * q[1], -1.5, 1.5),       # distance from home
            np.clip(yaw, -1.5, 1.5),
            v[5] * 0.2,                                    # turn rate
            self.last_action[0], self.last_action[1],
        ])
        if self.world.noise:
            frame += self.world.noise * NOISE_SCALE * self.rng.standard_normal(FRAME_SIZE)
        return frame

    def _obs(self):
        return np.concatenate(self.frames).astype(np.float32)

    # ---- one 20 ms control step -----------------------------------------
    def step(self, action):
        action = np.clip(action, -1, 1)
        self.queue.append(action)
        late = self.queue.pop(0)
        self.data.ctrl[:] = late * self.world.motor * MAX_TORQUE
        self._apply_push()
        mujoco.mj_step(self.model, self.data, SUBSTEPS)

        change = action - self.last_action
        self.last_action = np.array(action, dtype=float)
        self.frames = self.frames[1:] + [self._frame()]

        pitch, yaw = self.pitch_yaw()
        q, v = self.data.qpos, self.data.qvel
        fell = abs(pitch) > FALL_ANGLE or self.up()[2] < np.cos(FALL_ANGLE)
        dist = float(np.hypot(q[0], q[1]))
        reward = (
            1.0
            - 0.5 * min(dist, 1.5)
            - 0.2 * abs(yaw)
            - 0.5 * pitch**2
            - 0.05 * float(v[0] ** 2 + v[1] ** 2)
            - 0.05 * float(np.mean(np.square(action)))
            - 0.05 * float(np.mean(np.square(change)))
        )
        if fell:
            reward -= 10.0
        return self._obs(), reward, fell
