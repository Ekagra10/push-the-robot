"""Copy the seed 0 robots into the web demo. Seed 0 was chosen before testing."""
import shutil
from pathlib import Path

root = Path(__file__).resolve().parents[1]
for world in ("perfect", "messy"):
    shutil.copy(root / f"policies/{world}_seed0.json", root / f"web/assets/{world}.json")
shutil.copy(root / "robot/robot.xml", root / "web/assets/robot.xml")
print("web demo now uses the seed 0 robots")
