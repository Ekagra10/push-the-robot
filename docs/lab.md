# Hands-on lab: break it, then fix it

**Time:** 40 minutes. **Level:** some Python, no robotics needed. **You need:** any laptop with Python 3.11 or newer. Part 5 also needs an NVIDIA GPU, and a free cloud notebook works.

By the end you can explain why robots train in messy simulations, and show it with your own numbers.

## Before the session

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                                    # should end with "6 passed"
```

## Part 1. Play first (5 min)

Run `python demo.py`. Find the smallest single change that makes the left robot fall. Write it down. You will check your guess in Part 4.

## Part 2. Read the one function that matters (5 min)

Open `train/env.py` and find `messy_world`. It draws a new load, grip, motor strength, delay and sensor noise for every training run of the robot. That is the whole trick. Its technical name is domain randomization.

**Question:** which of these five do you think matters most? Vote before you go on.

## Part 3. Train your own robot (10 min)

```bash
python -m train.ppo --world perfect --steps 400000 --seed 7 --out lab_policies &
python -m train.ppo --world messy   --steps 400000 --seed 7 --out lab_policies
wait
python -m train.evaluate --policies lab_policies --seeds 7 --trials 60 --out lab_policies/survival.csv
```

This takes about a minute per robot. While it runs, watch `falls` go down. Three runs of ours, averaged:

```
Perfect world                perfect-sim robot 100%   messy-sim robot 100%
Heavy load (3 kg)            perfect-sim robot 100%   messy-sim robot 100%
Slippery floor (0.25 grip)   perfect-sim robot  26%   messy-sim robot 100%
Weak motors (60%)            perfect-sim robot 100%   messy-sim robot 100%
Late commands (60 ms)        perfect-sim robot   7%   messy-sim robot  33%
Everything mixed             perfect-sim robot  53%   messy-sim robot  96%
Harder than practice         perfect-sim robot   0%   messy-sim robot  77%
```

Yours will differ. One short run is a small sample, and that matters in the next part.

## Part 4. Take one kind of mess away (15 min)

Now test the vote. In `messy_world`, change the delay line to:

```python
        delay_steps=0,
```

Train the messy robot again into a new folder and test it:

```bash
python -m train.ppo --world messy --steps 400000 --seed 7 --out lab_no_delay
cp lab_policies/perfect_seed7.json lab_no_delay/
python -m train.evaluate --policies lab_no_delay --seeds 7 --trials 60 --out lab_no_delay/survival.csv
```

Compare with Part 3. We did this with three seeds each:

| Test | With delay in training | Without delay in training |
|---|---|---|
| Late commands (60 ms) | 25%, 52%, 27% | 37%, 25%, 22% |
| Everything mixed | 88%, 100%, 97% | 87%, 92%, 80% |
| Harder than practice | 90%, 50%, 92% | 35%, 70%, 35% |

**Discuss:** most people expect the "Late commands" line to drop the most. It barely moved. The clearest drop was in "Harder than practice". Look at the spread too: if you had run only one seed, you could have reached the opposite conclusion. How many runs would you want before telling your team?

Put the line back when you finish.

## Part 5. A crowd of robots on NVIDIA Warp (5 min, needs a GPU)

```bash
pip install -r requirements-gpu.txt
python -m gpu.crowd --robots 4096
```

Same robot file, same brain, but thousands of robots at once, each in a different world. This is how large training runs get enough practice. No GPU on your laptop? Open `gpu/crowd_on_gpu.ipynb` in a free Colab notebook, or use `--robots 64` to see that it works on a CPU.

## Check yourself

1. Why did both robots get the same pushes during training?
2. Why is it not enough to test each problem alone?
3. What would you randomize next if you had a real Pip?

<details><summary>Answers</summary>

1. So the only difference is the world. If only one robot had been pushed, we would not know which change helped.
2. Problems add up. See the results table: single changes and mixed changes give very different numbers.
3. Open question. Good answers name something you would measure on the real robot first, such as battery level, wheel wear or an uneven floor.

</details>
