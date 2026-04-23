from pathlib import Path
from typing import Dict

from scripts.common import escape, humanize_topic_title


def generate_presentations_index(manifest: Dict, output_root: Path) -> Path:
    cards = []
    for idx, topic in enumerate(manifest.get("topics", []), start=1):
        topic_title = humanize_topic_title(topic.get("topic_title", topic.get("topic_name", f"topic_{idx}")))
        topic_href = topic.get("presentation_file_path", "").replace("\\", "/")
        duration = topic.get("total_estimated_duration_minutes", 50)
        topic_type = topic.get("topic_type", "non_technical").replace("_", " ").title()
        section_count = len(topic.get("sections", []))
        scene_count = sum(len(section.get("scenes", [])) for section in topic.get("sections", []))
        slide_count = topic.get("slide_count", 0)
        cards.append(
            "\n".join(
                [
                    f"<a class=\"topic-card\" href=\"{escape(topic_href)}\" target=\"_blank\">",
                    f"<p class=\"card-index\">Topic {idx}</p>",
                    f"<h2>{escape(topic_title)}</h2>",
                    f"<p class=\"card-meta\">{duration} min • {escape(topic_type)}</p>",
                    f"<p class=\"card-meta\">{section_count} sections • {scene_count} scenes • {slide_count} slides</p>",
                    "<span class=\"card-link\">Open presentation</span>",
                    "</a>",
                ]
            )
        )

    html_content = "\n".join(
        [
            "<!DOCTYPE html>",
            "<html lang=\"en\">",
            "<head>",
            "<meta charset=\"utf-8\" />",
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />",
            "<title>All Topic Presentations</title>",
            "<style>",
            "  :root { --bg: #f3f7fb; --card: rgba(255,255,255,0.92); --ink: #10233a; --muted: #607389; --line: #d7e3ef; --accent: #1769aa; }",
            "  * { box-sizing: border-box; }",
            "  body { margin: 0; font-family: 'Segoe UI', sans-serif; color: var(--ink); background: linear-gradient(180deg, #f8fbff 0%, #eef4fa 100%); }",
            "  main { max-width: 1180px; margin: 0 auto; padding: 48px 28px 64px; }",
            "  h1 { font-size: 2.4rem; margin-bottom: 12px; }",
            "  .lede { color: var(--muted); max-width: 920px; line-height: 1.6; margin-bottom: 32px; }",
            "  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 20px; }",
            "  .topic-card { display: block; text-decoration: none; color: inherit; padding: 22px; border-radius: 20px; border: 1px solid var(--line); background: var(--card); box-shadow: 0 16px 35px rgba(16,35,58,0.08); }",
            "  .card-index { color: var(--accent); font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; font-size: 0.78rem; }",
            "  .topic-card h2 { font-size: 1.2rem; margin: 10px 0 14px; line-height: 1.35; }",
            "  .card-meta { color: var(--muted); margin: 6px 0; }",
            "  .card-link { display: inline-block; margin-top: 16px; color: var(--accent); font-weight: 700; }",
            "</style>",
            "</head><body><main>",
            "<h1>All Topic Presentations</h1>",
            f"<p class=\"lede\">Source document: {escape(Path(manifest.get('source_document', 'Unknown source')).name)}. "
            f"Total topics: {len(manifest.get('topics', []))}. Open any card below to launch the synced Reveal.js presentation.</p>",
            "<div class=\"grid\">",
            "\n".join(cards),
            "</div></main></body></html>",
        ]
    )
    index_path = output_root / "reveal_index.html"
    index_path.write_text(html_content, encoding="utf-8")
    return index_path
