from pathlib import Path
from typing import Dict, Tuple

from scripts.common import escape, extract_bullets, humanize_section_name, humanize_topic_title
from scripts.image_handler import stage_presentation_images, valid_image_block

REVEAL_CSS_CDN = "https://cdn.jsdelivr.net/npm/reveal.js@5/dist/reveal.css"
REVEAL_THEME_CDN = "https://cdn.jsdelivr.net/npm/reveal.js@5/dist/theme/white.css"
REVEAL_HIGHLIGHT_CSS_CDN = "https://cdn.jsdelivr.net/npm/reveal.js@5/plugin/highlight/monokai.css"
REVEAL_JS_CDN = "https://cdn.jsdelivr.net/npm/reveal.js@5/dist/reveal.js"
REVEAL_HIGHLIGHT_JS_CDN = "https://cdn.jsdelivr.net/npm/reveal.js@5/plugin/highlight/highlight.js"


GRADIENTS = [
    "linear-gradient(135deg, #f7fbff 0%, #dceeff 100%)",
    "linear-gradient(135deg, #fffaf4 0%, #ffe0cc 100%)",
    "linear-gradient(135deg, #f5fff8 0%, #d5f5e3 100%)",
    "linear-gradient(135deg, #fff7fc 0%, #f8d7e8 100%)",
]


def scene_slide_html(scene: Dict, section_name: str, slide: Dict, image_map: Dict[Tuple[str, str, str], str], slide_index: int) -> str:
    bullets = extract_bullets(slide["content_text"], max_items=5)
    bullet_html = "\n".join([f"<li>{escape(item)}</li>" for item in bullets])
    notes = extract_bullets(slide["speech_text"], max_items=2)
    notes_html = "\n".join([f"<li>{escape(item)}</li>" for item in notes])
    visuals = valid_image_block(scene, section_name, image_map)
    audio_tag = ""
    if slide.get("audio_path"):
        audio_tag = f"<audio class=\"scene-audio\" preload=\"auto\" src=\"../{escape(slide['audio_path'])}\"></audio>"
    layout_class = "with-visuals" if visuals else "text-only"
    gradient = GRADIENTS[slide_index % len(GRADIENTS)]
    return "\n".join(
        [
            f"<section data-audio-duration=\"{slide.get('audio_duration_seconds', slide.get('duration_seconds', 3))}\" style=\"background:{gradient};\">",
            audio_tag,
            f"<p class=\"eyebrow\">{escape(humanize_section_name(section_name))}</p>",
            f"<h3>{escape(slide['slide_title'])}</h3>",
            f"<div class=\"slide-grid {layout_class}\">",
            f"<div><ul class=\"scene-points\">{bullet_html}</ul></div>",
            visuals or "",
            "</div>",
            f"<ul class=\"scene-notes\">{notes_html}</ul>" if notes_html else "",
            "</section>",
        ]
    )


def generate_topic_presentation(topic_record: Dict, topic_dir: Path) -> Path:
    presentation_dir = topic_dir / "presentation"
    presentation_dir.mkdir(parents=True, exist_ok=True)
    image_map = stage_presentation_images(topic_record, topic_dir, presentation_dir)
    topic_title = humanize_topic_title(topic_record.get("topic_title", topic_record["topic_name"]))
    topic_file = presentation_dir / f"topic_{topic_record['topic_name']}.html"

    slides = [
        "\n".join(
            [
                "<section class=\"title-slide\">",
                f"<h1>{escape(topic_title)}</h1>",
                "</section>",
            ]
        )
    ]

    slide_counter = 1
    for section in topic_record["sections"]:
        slides.append(
            "\n".join(
                [
                    f"<section style=\"background:{GRADIENTS[slide_counter % len(GRADIENTS)]};\">",
                    "<p class=\"eyebrow\">Section</p>",
                    f"<h2>{escape(humanize_section_name(section['section_name']))}</h2>",
                    "</section>",
                ]
            )
        )
        slide_counter += 1
        for scene in section["scenes"]:
            for slide in scene.get("slides", []):
                slide["presentation_index"] = slide_counter
                slides.append(scene_slide_html(scene, section["section_name"], slide, image_map, slide_counter))
                slide_counter += 1

    html_content = "\n".join(
        [
            "<!DOCTYPE html>",
            "<html lang=\"en\">",
            "<head>",
            "<meta charset=\"utf-8\" />",
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />",
            f"<title>{escape(topic_title)}</title>",
            f"<link rel=\"stylesheet\" href=\"{REVEAL_CSS_CDN}\" />",
            f"<link rel=\"stylesheet\" href=\"{REVEAL_THEME_CDN}\" />",
            f"<link rel=\"stylesheet\" href=\"{REVEAL_HIGHLIGHT_CSS_CDN}\" />",
            "<style>",
            "  :root { --bg: #f4f7fb; --card: rgba(255,255,255,0.86); --ink: #10233a; --muted: #5f7086; --line: rgba(16,35,58,0.08); --accent: #1769aa; }",
            "  body { background: #f4f7fb; }",
            "  .reveal { color: var(--ink); }",
            "  .reveal section { text-align: left; }",
            "  .reveal .slides section { padding: 32px 34px; }",
            "  .reveal h1, .reveal h2, .reveal h3 { text-transform: none; }",
            "  .title-slide { display:flex !important; align-items:center; justify-content:center; text-align:center !important; }",
            "  .title-slide h1 { font-size: 2.2em; letter-spacing: -0.03em; animation: floatIn 900ms ease both; }",
            "  .eyebrow { font-size: 0.42em; letter-spacing: 0.18em; text-transform: uppercase; color: var(--accent); font-weight: 700; margin-bottom: 12px; }",
            "  .slide-grid { display: grid; gap: 22px; align-items: start; }",
            "  .slide-grid.with-visuals { grid-template-columns: minmax(0, 1.1fr) minmax(300px, 0.9fr); }",
            "  .slide-grid.text-only { grid-template-columns: 1fr; }",
            "  .scene-points, .scene-notes { font-size: 0.58em; line-height: 1.45; }",
            "  .scene-points li, .scene-notes li { margin-bottom: 0.45em; }",
            "  .scene-notes { margin-top: 18px; color: var(--muted); }",
            "  .image-grid { display: grid; grid-template-columns: 1fr; gap: 14px; }",
            "  .image-card { border: 1px solid var(--line); border-radius: 18px; padding: 14px; background: var(--card); box-shadow: 0 14px 30px rgba(16,35,58,0.08); }",
            "  .image-card img { width: 100%; max-height: 220px; object-fit: contain; background: #fff; border-radius: 12px; }",
            "  .image-card p { font-size: 0.44em; margin: 8px 0 0; color: var(--muted); }",
            "  .reveal h3 { max-width: 1100px; line-height: 1.15; }",
            "  .reveal ul { margin-top: 8px; }",
            "  @keyframes floatIn { from { opacity: 0; transform: translateY(18px); } to { opacity: 1; transform: translateY(0); } }",
            "  @media (max-width: 900px) { .slide-grid.with-visuals { grid-template-columns: 1fr; } }",
            "</style>",
            "</head>",
            "<body>",
            "<div class=\"reveal\"><div class=\"slides\">",
            "\n".join(slides),
            "</div></div>",
            f"<script src=\"{REVEAL_JS_CDN}\"></script>",
            f"<script src=\"{REVEAL_HIGHLIGHT_JS_CDN}\"></script>",
            "<script>",
            "  Reveal.initialize({ hash: true, controls: true, progress: true, transition: 'slide', autoPlayMedia: true, plugins: [ RevealHighlight ] });",
            "  const stopAllAudio = () => document.querySelectorAll('.scene-audio').forEach((audio) => { audio.pause(); audio.currentTime = 0; });",
            "  const playSlideAudio = (slide) => {",
            "    stopAllAudio();",
            "    const audio = slide ? slide.querySelector('.scene-audio') : null;",
            "    if (!audio) { return; }",
            "    audio.onended = () => { if (Reveal.getCurrentSlide() === slide) { Reveal.next(); } };",
            "    const promise = audio.play();",
            "    if (promise && typeof promise.catch === 'function') { promise.catch(() => {}); }",
            "  };",
            "  Reveal.on('ready', (event) => playSlideAudio(event.currentSlide));",
            "  Reveal.on('slidechanged', (event) => playSlideAudio(event.currentSlide));",
            "</script>",
            "</body></html>",
        ]
    )
    topic_file.write_text(html_content, encoding="utf-8")
    return topic_file
