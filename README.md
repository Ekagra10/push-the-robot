# Push the robot

**A hands-on demo that shows, in 30 seconds, why robots train in messy simulations.**

![Two balancing robots are pushed. The one trained in a perfect simulation falls. The one trained in a messy simulation recovers.](docs/demo.gif)

Two robots have the same brain size, the same rewards and the same amount of training. One trained in a perfect simulation. The other trained in a messy one, where the floor grip, the parcel, the motors and the signal delay kept changing. Visitors push both and see which one stays up.

**Play it:** download this repository and run `python demo.py`. Nothing else to install.

Everything runs live in the browser with the real MuJoCo physics engine. It works offline, because event Wi-Fi does not.

## Results

Each number is the share of 10-second trials survived, with two pushes per trial. Every robot was trained 3 times from scratch and tested on the same 200 trials.

| Test | Trained in a perfect world | Trained in a messy world | |
|---|---:|---:|---|
| Perfect world | 100% | **100%** | Exactly what the left robot trained in |
| Heavy load (3 kg) | 100% | **100%** | One change |
| Slippery floor (0.25 grip) | 0% | **100%** | One change |
| Weak motors (60%) | 100% | **100%** | One change |
| Late commands (60 ms) | 0% | **48%** | One change, no parcel |
| Everything mixed | 34% | **97%** | A new random world every trial |
| Harder than practice | 0% | **10%** | Worse than anything the right robot trained in |

What this shows:

- **On mixed days the messy robot survived 97% of trials and the perfect one 34%.** Same training time.
- **Not every problem matters.** A heavy parcel or weak motors alone did not bother either robot. A slippery floor took the perfect robot from 100% to 0%.
- **A parcel makes late commands easier.** With a 60 ms delay and an empty tray the messy robot survived about half of its trials. With 1.5 kg or more on the tray it survived all of them. The likely reason is that a top-heavy robot tips over more slowly, the way a broom is easier to balance than a pencil.
- **More training is not always better.** After 400,000 steps the messy robot survived 77% of the "harder than practice" trials. After 3 million steps it survived 10%. It got better at the worlds it knew and worse at the ones it did not. This was not the expected result. Numbers: [`results/short_training.csv`](results/short_training.csv).

Raw numbers: [`results/survival.csv`](results/survival.csv). Repeat the test with `python -m train.evaluate`.

## Run it

```bash
python demo.py
```

That is all. It needs Python 3.9 or newer and nothing else. It checks the computer first and prints GO or NO GO with a fix for each problem. With Docker: `docker compose up --build`.

## What is in here

| For | File |
|---|---|
| The person setting up the table | [Setup guide](docs/setup-guide.md) |
| The person talking to visitors | [Booth script](docs/booth-script.md), 30 second and 3 minute versions |
| The person running the event | [Run of show](docs/run-of-show.md), with owners, packing list and a plan for when it breaks |
| Workshop students | [Hands-on lab](docs/lab.md), 40 minutes |
| Developers | `robot/` the robot, `train/` training and tests, `web/` the demo, `gpu/` the NVIDIA Warp version |

## How it works

1. **Robot.** `robot/robot.xml` describes Pip, a two-wheel balancing robot of 5.3 kg, in MuJoCo.
2. **Training.** `train/ppo.py` trains a small neural network with PPO, a standard reinforcement learning method, for 3 million steps. That took about 8 minutes on two CPU cores.
3. **The mess.** `messy_world` in `train/env.py` draws a new world for every practice run. This is called domain randomization.
4. **The browser.** `web/pip.js` runs the same robot and the same network in JavaScript. A test replays Python runs in the browser code. Over 3 seconds the two stay within a hundredth of a micrometre.
5. **The crowd.** `gpu/crowd.py` runs the same robot on [MuJoCo Warp](https://github.com/google-deepmind/mujoco_warp), built on NVIDIA Warp, with every copy in a different world. On a free Tesla T4 it ran 4,096 robots at 2.1 million steps per second. 98% of the messy robots stayed up and 30% of the perfect ones, close to the table above. [Numbers](results/gpu_t4.md). [Run it on a free GPU in Colab](https://colab.research.google.com/github/Ekagra10/push-the-robot/blob/main/gpu/crowd_on_gpu.ipynb).

## Limits

- Simulation only. No real Pip has been built, so this explains the idea and does not prove it on hardware.
- The messy robot is not unbeatable. The last row of the table is there on purpose.
- The demo uses the first trained pair (seed 0), chosen before testing.

## Tests

The demo runs on Python 3.9. Training and tests need Python 3.11 or newer.

```bash
pip install -r requirements.txt
python -m pytest -q
node --test tests/parity.test.mjs
```

## Credits

Built by Ekagra Garg. Claude assisted with the code. Physics by [MuJoCo](https://github.com/google-deepmind/mujoco) (Apache 2.0), graphics by [three.js](https://github.com/mrdoob/three.js) (MIT). My code is under the MIT license.
