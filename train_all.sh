#!/bin/sh
# Trains both robots three times each. Took about 25 minutes on two CPU cores.
set -e
for seed in 0 1 2; do
  python -m train.ppo --world perfect --seed $seed &
  python -m train.ppo --world messy --seed $seed
  wait
done
