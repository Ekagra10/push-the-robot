import numpy as np
import pytest

from train.env import OBS_SIZE, PERFECT, PipEnv, World, messy_world
from train.evaluate import JsonPolicy, trial


def test_robot_falls_without_a_brain():
    env = PipEnv()
    env.reset(tilt=0.05)
    assert any(env.step(np.zeros(2))[2] for _ in range(200))


@pytest.mark.parametrize("brain", ["perfect", "messy"])
def test_trained_robots_stand_in_a_perfect_world(brain):
    env, policy = PipEnv(), JsonPolicy(f"web/assets/{brain}.json")
    assert policy.layers[0][0].shape[1] == OBS_SIZE
    assert all(trial(env, policy, PERFECT, np.random.default_rng(i)) for i in range(5))


def test_delay_really_delays():
    env = PipEnv()
    env.set_world(World(delay_steps=2)); env.reset()
    seen = []
    for a in (1.0, 0.0, 0.0):
        env.step(np.array([a, a])); seen.append(float(env.data.ctrl[0]))
    assert seen == [0.0, 0.0, 3.0]


def test_messy_worlds_stay_in_range():
    rng = np.random.default_rng(0)
    for w in (messy_world(rng) for _ in range(500)):
        assert 0 <= w.load_kg <= 3 and 0.25 <= w.grip <= 1.1 and 0.6 <= w.motor <= 1 and 0 <= w.delay_steps <= 3


def test_load_changes_the_mass():
    env = PipEnv(); before = env.model.body_mass.sum()
    env.set_world(World(load_kg=3.0))
    assert env.model.body_mass.sum() == pytest.approx(before + 3.0, abs=0.01)
