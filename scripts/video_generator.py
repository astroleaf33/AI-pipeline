import subprocess
from pathlib import Path
from typing import List, Optional

from config import SCRIPTS_DIR, TEMP_DIR
from scripts.common import command_exists


PUPPETEER_CAPTURE_SCRIPT = """\
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer');

async function main() {
  const [presentationPath, manifestPath, framesDir] = process.argv.slice(2);
  const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf-8'));
  const browser = await puppeteer.launch({ headless: true, defaultViewport: { width: 1600, height: 900 } });
  const page = await browser.newPage();
  await page.goto('file:///' + presentationPath.replace(/\\\\/g, '/'), { waitUntil: 'networkidle0' });
  await page.waitForTimeout(1200);
  for (let i = 0; i < manifest.slides.length; i++) {
    await page.evaluate((index) => {
      if (window.Reveal) { window.Reveal.slide(index); }
    }, i);
    await page.waitForTimeout(700);
    const framePath = path.join(framesDir, manifest.slides[i].frame_name);
    const reveal = await page.$('.reveal');
    await reveal.screenshot({ path: framePath });
  }
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
"""


def _write_capture_script() -> Path:
    script_path = SCRIPTS_DIR / "record_presentation.js"
    if not script_path.exists():
        script_path.write_text(PUPPETEER_CAPTURE_SCRIPT, encoding="utf-8")
    return script_path


def _build_video_manifest(topic_record: dict, topic_dir: Path, presentation_file: Path) -> List[dict]:
    slides: List[dict] = []
    index = 1
    for section in topic_record.get("sections", []):
        for scene in section.get("scenes", []):
            for slide in scene.get("slides", []):
                audio_path = slide.get("audio_path", "")
                if not audio_path:
                    continue
                slides.append(
                    {
                        "index": slide.get("presentation_index", index),
                        "frame_name": f"frame_{index:04d}.png",
                        "audio_path": str((topic_dir / audio_path).resolve()),
                        "duration_seconds": slide.get("audio_duration_seconds", slide.get("duration_seconds", 5)),
                        "slide_title": slide.get("slide_title", f"Slide {index}"),
                    }
                )
                index += 1
    return slides


def _render_frames(presentation_file: Path, manifest_path: Path, frames_dir: Path) -> bool:
    if not command_exists("node"):
        return False
    capture_script = _write_capture_script()
    result = subprocess.run(
        ["node", str(capture_script), str(presentation_file.resolve()), str(manifest_path), str(frames_dir)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def _compose_training_video(slides: List[dict], frames_dir: Path, output_path: Path) -> bool:
    if not command_exists("ffmpeg"):
        return False
    parts_dir = frames_dir / "parts"
    parts_dir.mkdir(parents=True, exist_ok=True)
    concat_manifest = parts_dir / "concat.txt"
    part_paths: List[Path] = []
    for idx, slide in enumerate(slides, start=1):
        frame_path = frames_dir / slide["frame_name"]
        audio_path = Path(slide["audio_path"])
        if not frame_path.exists() or not audio_path.exists():
            continue
        part_path = parts_dir / f"part_{idx:04d}.mp4"
        cmd = [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(frame_path),
            "-i",
            str(audio_path),
            "-c:v",
            "libx264",
            "-tune",
            "stillimage",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-pix_fmt",
            "yuv420p",
            "-shortest",
            str(part_path),
        ]
        if subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False).returncode == 0:
            part_paths.append(part_path)
    if not part_paths:
        return False
    concat_manifest.write_text(
        "\n".join([f"file '{path.as_posix()}'" for path in part_paths]),
        encoding="utf-8",
    )
    concat_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_manifest),
        "-c",
        "copy",
        str(output_path),
    ]
    return subprocess.run(concat_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False).returncode == 0


def generate_training_video(topic_record: dict, topic_dir: Path, presentation_file: Path, enable_video: bool) -> Optional[str]:
    if not enable_video or not command_exists("node") or not command_exists("ffmpeg"):
        return None
    node_modules = topic_dir.parents[2] / "node_modules"
    if not node_modules.exists():
        return None
    slides = _build_video_manifest(topic_record, topic_dir, presentation_file)
    if not slides:
        return None
    video_dir = topic_dir / "video"
    video_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = TEMP_DIR / f"{topic_record.get('topic_name', 'topic')}_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = frames_dir / "video_manifest.json"
    manifest_path.write_text(
        __import__("json").dumps({"slides": slides}, indent=2),
        encoding="utf-8",
    )
    if not _render_frames(presentation_file, manifest_path, frames_dir):
        return None
    output_path = video_dir / "training_video.mp4"
    if _compose_training_video(slides, frames_dir, output_path):
        return str(output_path.relative_to(topic_dir)).replace("\\", "/")
    return None
