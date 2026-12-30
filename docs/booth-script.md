# Booth script

## The 30 second version

> "These two robots have the same brain and trained for the same amount of time. This one trained in a perfect simulation. That one trained in a messy simulation, where the floor, the parcel and the motors kept changing. Go ahead, push them."

Let the visitor press **Push both** on **Lab day**. Both stay up.

> "Now someone has mopped the floor."

Press **Wet floor** and hand over the button. The left robot usually goes down within a push or two. The right one stays up.

> "That is why robots train in messy simulations. The real world is never perfect, so the practice should not be either."

## The 3 minute version

| Time | Do | Say |
|---|---|---|
| 0:00 | Lab day, push twice | "Everything here matches the simulation, so both are fine." |
| 0:30 | Drag only **Parcel** to 3 kg, push | "A heavy parcel alone is fine for both. It is not about strength." |
| 1:00 | **Wet floor**, push twice | "One thing changed, the floor. The left robot never trained on a floor like this." |
| 1:30 | **Worst day**, do not push yet | "Heavy parcel, wet floor, tired motors, late commands. The left one cannot even stand still." |
| 1:50 | Push three times | "And the right one is still working." |
| 2:15 | Let the visitor build their own bad day | "Can you beat the right one?" (They can. That is the point of the next line.) |
| 2:45 | | "Messy training widens what a robot can handle. It does not make it unbeatable." |

## Questions people ask

**Is this a video?** No. The physics runs live in the browser, 200 steps a second for each robot.

**Is the right robot simply trained longer?** No. Same network size, same rewards, same pushes, same number of practice steps. Only the training world is different.

**What is the technical name?** Domain randomization. The worlds are drawn in one short function, `messy_world` in `train/env.py`.

**Does this work on real robots?** The method is widely used to move robots from simulation to reality. This demo itself is simulation only. I have not built a real Pip.

**Why does the messy robot still fall sometimes?** You found something outside what it trained for. See the results table in the README.

## Do not say

- That the messy robot never falls.
- That this proves it would work on real hardware.
