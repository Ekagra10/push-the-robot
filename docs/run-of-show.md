# Run of show and readiness plan

Copy this page for each event and fill in the names. One owner per line.

## Before the event

| When | Task | Owner | Done when |
|---|---|---|---|
| 14 days | Confirm table size, power, screen and cable type | | Venue replies in writing |
| 10 days | Freeze the demo version | | Tag created, no changes after this without the owner's yes |
| 7 days | Full test on the real event laptop | | `python demo.py --check` says GO |
| 7 days | Copy the folder to a second laptop and a USB stick | | Both start with Wi-Fi turned off |
| 3 days | Rehearse the 30 second and 3 minute scripts out loud | | Two people can each do both |
| 1 day | Pack the list below | | Every box ticked |

## Packing list

- [ ] Main laptop and charger
- [ ] Backup laptop and charger
- [ ] USB stick with this folder
- [ ] Screen, stand, HDMI cable and USB-C adapter
- [ ] Mouse (easier than a trackpad for visitors)
- [ ] Extension lead and tape for cables
- [ ] Printed setup guide and booth script

## On the day

| Time to doors | Task | Go or no go |
|---|---|---|
| 60 min | Power, screen, cables taped down | Nothing to trip over |
| 45 min | `python demo.py`, full screen, sleep turned off | All lines GO |
| 40 min | Wi-Fi off, reload the page | Still works |
| 30 min | Push test: Lab day, Wet floor and Worst day, 3 pushes each | Both robots behave as in the script |
| 15 min | Hand over to the first presenter | Presenter does the 30 second version once |

## If it breaks

1. Reload the page (5 seconds).
2. Stop and start `python demo.py` (15 seconds).
3. Switch to the backup laptop (2 minutes).
4. Write down what happened below. Do not debug in front of visitors.

| Time | What happened | What fixed it | Who follows up |
|---|---|---|---|
| | | | |

## Handover note for the next presenter

- Demo is running: yes / no
- Anything odd today:
- Question I could not answer:
