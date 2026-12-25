# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright>=1.48","imageio-ffmpeg>=0.5"]
# ///
"""Optional silent MP4 capture of the default offline replay. Run from the repo root."""

import os
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

FPS = 15


def record(page, pipe):
    page.goto(Path("output/replay.html").resolve().as_uri())
    page.add_style_tag(content="#agent{transition:none}")
    assert page.evaluate("data.mode==='offline' && data.runs[0].seed===1"), (
        "Run the default demo first"
    )

    def hold(seconds):
        image = page.screenshot()
        for _ in range(round(FPS * seconds)):
            pipe.write(image)

    def select(language, policy):
        page.evaluate(
            """([language,policy])=>{
            el('lang').value=language;
            el('policy').value=policy;
            selectRun(false);
            el('play').textContent='Pause'
        }""",
            [language, policy],
        )

    def caption(title, note):
        page.evaluate(
            "([a,b])=>{el('phase').textContent=a;el('note').textContent=b}",
            [title, note],
        )

    for policy in ["guess", "clarify"]:
        select("Hinglish", policy)
        if policy == "guess":
            caption(
                "Indic-RLVR  /  Gymnasium SDK",
                "The user asks for milk. Two products match. Which one should the robot pick?",
            )
            hold(3)
        else:
            hold(1.7)
        actions = page.evaluate("current.frames.map(f=>f.action)")
        for i, action in enumerate(actions[1:], 1):
            if action in ("LEFT", "RIGHT", "UP", "DOWN"):
                for frame in range(1, 8):
                    page.evaluate("([n,t])=>show(n,t)", [i, frame / 7])
                    hold(1 / FPS)
            else:
                page.evaluate("n=>show(n)", i)
                if action == "ASK":
                    page.evaluate("el('reply').style.visibility='hidden'")
                    hold(1.25)
                    page.evaluate("el('reply').style.visibility='visible'")
                    hold(1.8)
                elif action == "DROP":
                    page.evaluate("el('play').textContent='Replay'")
                    hold(2.6)
                else:
                    hold(1)
    for language in ["Hindi", "Bengali", "Tamil", "English"]:
        select(language, "clarify")
        page.evaluate("show(current.frames.length-1);el('play').textContent='Replay'")
        caption(
            "Paired evaluation",
            "Same hidden goal, same layout, different language. The simulator checks the delivered item.",
        )
        hold(1.8)


if __name__ == "__main__":
    ffmpeg = os.getenv("FFMPEG")
    if not ffmpeg:
        from imageio_ffmpeg import get_ffmpeg_exe

        ffmpeg = get_ffmpeg_exe()
    with sync_playwright() as pw:
        path = os.getenv("CHROME_PATH")
        browser = (
            pw.chromium.launch(executable_path=path)
            if path
            else pw.chromium.launch(channel="msedge")
        )
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        with subprocess.Popen(
            [
                ffmpeg,
                "-loglevel",
                "error",
                "-y",
                "-f",
                "image2pipe",
                "-framerate",
                str(FPS),
                "-vcodec",
                "png",
                "-i",
                "-",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "17",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "output/Indic-RLVR.mp4",
            ],
            stdin=subprocess.PIPE,
        ) as process:
            record(page, process.stdin)
        browser.close()
        if process.returncode:
            raise SystemExit(process.returncode)
