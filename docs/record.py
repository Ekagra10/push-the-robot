"""Film the demo for the README. Needs playwright, Chrome and ffmpeg.

    python demo.py --no-browser   (in another terminal)
    python docs/record.py
"""
import subprocess
import tempfile

from playwright.sync_api import sync_playwright

FPS, PLAN = 20, [("wet", 0.8), ("push", 3.0), ("push", 3.4), ("worst", 3.0), ("push", 3.0)]

with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
    browser = p.chromium.launch(channel="chrome", args=["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width": 1200, "height": 675})
    page.goto("http://localhost:8000")
    page.wait_for_function("window.demo && demo.ready")
    page.evaluate("demo.paused = true")
    n = 0
    for action, seconds in PLAN:
        page.click("#shove" if action == "push" else f"[data-day={action}]")
        for _ in range(int(seconds * FPS)):
            page.evaluate(f"demo.advance({1 / FPS})")
            page.screenshot(path=f"{tmp}/{n:04d}.png")
            n += 1
    browser.close()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{tmp}/%04d.png", "-vf",
                    "fps=12,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4", "docs/demo.gif"], check=True)
    print(n, "frames saved to docs/demo.gif")
