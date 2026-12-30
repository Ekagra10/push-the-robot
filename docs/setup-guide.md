# Setup guide

Written for the person who sets up the table, not the person who wrote the code. Time needed: about 5 minutes.

## What you need

| Item | Minimum | Notes |
|---|---|---|
| Laptop | Any from the last 5 years | No GPU needed for the demo |
| Python | 3.9 or newer | Nothing else to install |
| Browser | Current Chrome, Edge, Safari or Firefox | |
| Screen | 1280 x 720 or larger | A touch screen works too |
| Internet | Not needed | Every file is in this folder |

## Start it

1. Download this repository and open a terminal in its folder.
2. Run `python demo.py` (on some computers it is `python3 demo.py`). On a Mac you can double-click `start_demo.command` instead.
3. Read the GO / NO GO list. Every NO GO line tells you the fix.
4. The browser opens by itself. If not, go to `http://localhost:8000`.
5. Press **F** for full screen.

With Docker instead: `docker compose up --build`, then open `http://localhost:8000`.

## Controls

| Key | What it does |
|---|---|
| Space | Push both robots |
| 1, 2, 3 | Lab day, Wet floor, Worst day |
| R | Start over and clear the score |
| F | Full screen |

If nobody touches it for 45 seconds, the demo plays by itself. Any touch or key gives control back.

## If something goes wrong

| What you see | Why | Fix |
|---|---|---|
| "The demo could not load" | The page was opened by double-clicking the file | Start it with `python demo.py` |
| NO GO on the port | Another program is using it | `python demo.py --port 8001` |
| Robots move in slow jumps | The browser is not using the graphics card | Turn on hardware acceleration in the browser settings, or make the window smaller |
| A robot is lying down | It fell. It stands up again after 2 seconds | Nothing to do |
| Screen goes dark | Laptop power settings | Plug in and turn off sleep before doors open |
