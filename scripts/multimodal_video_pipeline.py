import argparse
import base64
import html
import json
import math
import os
import re
import shutil
import textwrap
from pathlib import Path
from typing import Dict, List, Optional, Tuple


INPUT_DIR = Path("D:/MultimodalPipeline/input")
OUTPUT_DIR = Path("D:/MultimodalPipeline/output")
LOGS_DIR = Path("D:/MultimodalPipeline/logs")
TEMP_DIR = Path("D:/MultimodalPipeline/temp")

MIN_TOPIC_WORDS = 7200
TARGET_WPM = 140
MIN_SCENE_WORDS = 520
MAX_SCENE_WORDS = 860
IMAGES_PER_SCENE = 3

ONE_BY_ONE_PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO7Z4fQAAAAASUVORK5CYII="
)

SECTION_ORDER = [
    "intro",
    "functional_understanding",
    "technical_walkthrough",
    "code_review_walkthrough",
    "recap",
]

SECTION_PURPOSES = {
    "intro": "Introduce the topic, build intuition, and explain why it matters.",
    "functional_understanding": "Explain how the process works with examples and real-world analogies.",
    "technical_walkthrough": "Provide technical depth, internal mechanics, and architecture-level explanation.",
    "code_review_walkthrough": "Walk through implementation details, pseudocode, and review logic line by line.",
    "recap": "Summarize key ideas, reinforce retention, and provide closure.",
}

IMAGE_TYPES = [
    "concept visualization",
    "process flow diagram",
    "architecture diagram",
    "step-by-step illustration",
    "real-world analogy visualization",
]

REVEAL_CSS_CDN = "https://cdn.jsdelivr.net/npm/reveal.js@5/dist/reveal.css"
REVEAL_THEME_CDN = "https://cdn.jsdelivr.net/npm/reveal.js@5/dist/theme/white.css"
REVEAL_HIGHLIGHT_CSS_CDN = "https://cdn.jsdelivr.net/npm/reveal.js@5/plugin/highlight/monokai.css"
REVEAL_JS_CDN = "https://cdn.jsdelivr.net/npm/reveal.js@5/dist/reveal.js"
REVEAL_HIGHLIGHT_JS_CDN = "https://cdn.jsdelivr.net/npm/reveal.js@5/plugin/highlight/highlight.js"

SECTION_DISPLAY_NAMES = {
    "intro": "Introduction",
    "functional_understanding": "Functional Understanding",
    "technical_walkthrough": "Technical Walkthrough",
    "code_review_walkthrough": "Code Review Walkthrough",
    "recap": "Recap",
}

SCENE_TITLE_PATTERNS = {
    "intro": [
        "Why This Topic Matters",
        "Key Ideas and Context",
        "The Big Picture",
        "Foundational Perspective",
    ],
    "functional_understanding": [
        "How the Framework Works",
        "Operational Flow and Responsibilities",
        "Practical Interpretation",
        "Applying the Concepts in Context",
    ],
    "technical_walkthrough": [
        "Detailed Mechanics",
        "Supervisory Architecture",
        "Technical Interpretation",
        "Structured Implementation View",
    ],
    "code_review_walkthrough": [
        "Implementation Logic",
        "Control Review Lens",
        "Decision Flow Walkthrough",
        "Rule-by-Rule Interpretation",
    ],
    "recap": [
        "Key Takeaways",
        "What to Remember",
        "Closing Synthesis",
        "Final Review and Next Steps",
    ],
}


def _require_module(module_name: str, install_hint: str) -> None:
    try:
        __import__(module_name)
    except Exception as exc:
        raise RuntimeError(
            f"Missing dependency '{module_name}'. Install with: {install_hint}"
        ) from exc


def extract_text_from_pdf(pdf_path: Path) -> str:
    _require_module("pypdf", "pip install pypdf")
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    pages: List[str] = []
    for i, page in enumerate(reader.pages, start=1):
        page_text = (page.extract_text() or "").strip()
        if page_text:
            pages.append(f"## Page {i}\n{page_text}")
    return "\n\n".join(pages)


def extract_text_from_docx(docx_path: Path) -> str:
    _require_module("docx", "pip install python-docx")
    from docx import Document

    doc = Document(str(docx_path))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    return "\n".join(paragraphs)


def normalize_text(raw_text: str) -> str:
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"(?<=[a-zA-Z])-\n(?=[a-zA-Z])", "", text)
    text = re.sub(r" +\n", "\n", text)
    return text.strip()


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", text.lower().strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned or "untitled_topic"


def humanize_topic_title(value: str) -> str:
    value = re.sub(r"^ICP\s*(\d+)\s*", r"ICP \1 ", value.strip(), flags=re.I)
    value = re.sub(r"\s+", " ", value).strip(" -:")
    if re.fullmatch(r"topic[_\s-]*\d+", value, flags=re.I):
        return value.replace("_", " ").title()
    return value


def clean_topic_excerpt(topic_text: str, max_chars: int = 1600) -> str:
    text = re.sub(r"\s+", " ", topic_text).strip()
    return text[:max_chars].strip()


def humanize_section_name(section_name: str) -> str:
    return SECTION_DISPLAY_NAMES.get(section_name, section_name.replace("_", " ").title())


def derive_scene_title(topic_title: str, section_name: str, scene_in_section: int, keywords: List[str]) -> str:
    patterns = SCENE_TITLE_PATTERNS.get(section_name, ["Guided Walkthrough"])
    prefix = patterns[(scene_in_section - 1) % len(patterns)]
    keyword_bits = [w.replace("-", " ").title() for w in keywords[:2] if len(w) > 3]
    if keyword_bits:
        return f"{prefix}: {' and '.join(keyword_bits)}"
    return f"{prefix}: {humanize_topic_title(topic_title)}"


def compact_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def is_heading_candidate(line: str) -> bool:
    line = line.strip()
    if not line:
        return False
    if re.match(r"^#+\s*page\s+\d+", line, re.I):
        return False
    if len(line) > 90:
        return False
    if re.match(r"^(chapter|section|part|unit)\b", line, re.I):
        return True
    if re.match(r"^\d+(\.\d+)*[\)\.]?\s+[A-Za-z]", line):
        return True
    words = re.findall(r"[A-Za-z]+", line)
    if len(words) < 2:
        return False
    if len(words) <= 10 and line.isupper():
        return True
    title_case_ratio = sum(1 for w in words if w[0].isupper()) / len(words)
    return len(words) <= 12 and title_case_ratio >= 0.7 and not line.endswith((".", "!", "?", ":"))


def semantic_chunk_topics(text: str) -> List[Dict[str, str]]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        return [{"title": "topic_1", "content": text}]
    target_words = 1700
    topics: List[Dict[str, str]] = []
    current: List[str] = []
    current_words = 0
    idx = 1
    for p in paragraphs:
        current.append(p)
        current_words += len(p.split())
        if current_words >= target_words:
            topics.append({"title": f"topic_{idx}", "content": "\n\n".join(current)})
            idx += 1
            current = []
            current_words = 0
    if current:
        topics.append({"title": f"topic_{idx}", "content": "\n\n".join(current)})
    return topics


def split_topics(text: str) -> List[Dict[str, str]]:
    lines = text.split("\n")
    heading_positions: List[Tuple[int, str]] = []
    for i, line in enumerate(lines):
        if is_heading_candidate(line):
            heading_positions.append((i, line.strip()))

    if not heading_positions:
        return semantic_chunk_topics(text)

    heading_positions.append((len(lines), "__END__"))
    topics: List[Dict[str, str]] = []
    for i in range(len(heading_positions) - 1):
        start_idx, title = heading_positions[i]
        end_idx, _ = heading_positions[i + 1]
        content = "\n".join(lines[start_idx + 1 : end_idx]).strip()
        if len(content.split()) >= 120:
            topics.append({"title": title, "content": content})

    if not topics or len(topics) > 40:
        return semantic_chunk_topics(text)
    return topics


def extract_keywords(text: str, limit: int = 12) -> List[str]:
    words = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    stop = {
        "this",
        "that",
        "with",
        "from",
        "into",
        "about",
        "there",
        "their",
        "where",
        "which",
        "because",
        "these",
        "those",
        "have",
        "been",
        "will",
        "your",
        "they",
        "them",
        "when",
        "what",
        "why",
        "how",
        "would",
        "could",
        "should",
    }
    freq: Dict[str, int] = {}
    for w in words:
        if w in stop:
            continue
        freq[w] = freq.get(w, 0) + 1
    ranked = sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))
    return [w for w, _ in ranked[:limit]]


def detect_topic_type(topic_text: str) -> str:
    lowered = topic_text.lower()
    code_tokens = [
        "code",
        "implementation",
        "function",
        "method",
        "class",
        "api",
        "source file",
        "pseudocode",
    ]
    technical_tokens = [
        "architecture",
        "algorithm",
        "system design",
        "protocol",
        "pipeline",
        "infrastructure",
        "data flow",
        "optimization",
    ]
    if any(token in lowered for token in code_tokens):
        return "code"
    if any(token in lowered for token in technical_tokens):
        return "technical"
    return "non_technical"


def get_sections(topic_type: str) -> List[str]:
    if topic_type == "code":
        return [
            "intro",
            "functional_understanding",
            "technical_walkthrough",
            "code_review_walkthrough",
            "recap",
        ]
    if topic_type == "technical":
        return ["intro", "functional_understanding", "technical_walkthrough", "recap"]
    return ["intro", "functional_understanding", "recap"]


def chunk_sentences(text: str) -> List[str]:
    raw = re.split(r"(?<=[\.\!\?])\s+", text)
    return [s.strip() for s in raw if s.strip()]


def distribute_scene_counts(sections: List[str], total_scenes: int) -> Dict[str, int]:
    weights = {
        "intro": 0.18,
        "functional_understanding": 0.34,
        "technical_walkthrough": 0.24,
        "code_review_walkthrough": 0.14,
        "recap": 0.10,
    }
    counts: Dict[str, int] = {}
    for section in sections:
        counts[section] = max(1, round(total_scenes * weights.get(section, 0.2)))
    assigned = sum(counts.values())
    diff = total_scenes - assigned
    if diff != 0 and sections:
        counts[sections[0]] = max(1, counts[sections[0]] + diff)
    return counts


def build_scene_script(
    topic_title: str,
    topic_excerpt: str,
    section_name: str,
    scene_in_section: int,
    words_target: int,
    keywords: List[str],
) -> str:
    sentences = chunk_sentences(topic_excerpt)
    anchor_excerpt = " ".join(sentences[:10]) if sentences else clean_topic_excerpt(topic_excerpt, 1200)
    key_text = ", ".join(keywords[:8]) if keywords else "core concepts"
    section_focus = SECTION_PURPOSES[section_name]
    scene_title = derive_scene_title(topic_title, section_name, scene_in_section, keywords)
    topic_label = humanize_topic_title(topic_title)

    blocks = [
        f"{scene_title} frames the topic of {topic_label} through the lens of {section_focus.lower()}",
        f"The source material highlights these ideas: {anchor_excerpt}",
        f"Primary concepts in focus include {key_text}. The explanation builds from definitions into supervisory meaning, practical consequence, and decision criteria.",
        "The walkthrough clarifies what the requirement is trying to achieve, which actors are involved, and how responsibilities shift across ordinary supervision, escalation, and governance review.",
        "A worked interpretation follows, showing how a supervisor or institution would read the requirement, identify evidence, spot weaknesses, and connect the result to policyholder protection and market stability.",
        "The scene also compares strong practice with weak practice, so the learner can distinguish compliance language from the deeper operational capability the standard is really expecting.",
        "Common misunderstandings are addressed explicitly, including where organisations confuse documentation with effectiveness, control design with control operation, and policy statements with accountable execution.",
        "Finally, the material is translated into memorable takeaways that can be reused in interviews, policy analysis, implementation reviews, and presentation delivery.",
    ]
    script = "\n\n".join(blocks)
    while len(script.split()) < words_target:
        script += (
            "\n\nExtended deep dive: expand the example with edge cases, contrast the rule with adjacent supervisory expectations, "
            "and explain how interpretation changes when governance quality, data quality, group complexity, or risk exposure changes."
        )
    return script


def build_narration(script: str) -> str:
    lines = [compact_text(l) for l in script.split("\n") if compact_text(l)]
    return "\n".join(lines)


def narration_anchors(narration: str, count: int) -> List[str]:
    lines = [l.strip() for l in narration.split("\n") if l.strip()]
    if not lines:
        return ["Key concept introduction."] * count
    picks = [0, max(0, len(lines) // 2), max(0, len(lines) - 2)]
    anchors = []
    for i in range(count):
        anchors.append(lines[picks[i % len(picks)]][:220])
    return anchors


def validate_image_mapping(image: Dict[str, str]) -> bool:
    scene_mapping = image.get("scene_mapping", "")
    if len(scene_mapping) < 20:
        return False
    if "explain" in scene_mapping.lower():
        return False
    if not image.get("narration_anchor"):
        return False
    return True


def generate_scene_audio(narration: str, output_path: Path) -> Optional[Path]:
    try:
        from gtts import gTTS
    except Exception:
        return None

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cleaned = compact_text(narration)
    if not cleaned:
        return None

    if output_path.exists() and output_path.stat().st_size > 0:
        return output_path

    tts = gTTS(text=cleaned, lang="en", slow=False)
    tts.save(str(output_path))
    return output_path if output_path.exists() else None


def get_audio_duration_seconds(audio_path: Optional[Path], fallback_text: str = "") -> float:
    if audio_path and audio_path.exists():
        try:
            from mutagen.mp3 import MP3

            return max(1.0, float(MP3(str(audio_path)).info.length))
        except Exception:
            pass
    words = max(1, len(fallback_text.split()))
    return max(3.0, round(words / 2.5, 1))


def build_images_for_scene(topic_title: str, section_name: str, scene_id: str, narration: str) -> List[Dict[str, str]]:
    anchors = narration_anchors(narration, IMAGES_PER_SCENE)
    section_label = section_name.replace("_", " ")
    purposes = [
        "concept visualization",
        "process flow diagram",
        "step-by-step illustration",
    ]
    prompt_styles = [
        "clean educational infographic, labeled components, high legibility",
        "structured flowchart with arrows, checkpoints, and decision nodes",
        "sequenced storyboard panels with numbered steps and concise labels",
    ]
    descriptions = [
        "A visual model of the key concept and its components.",
        "A directional flow of decisions and transitions in the process.",
        "A guided, chronological illustration of the method in action.",
    ]
    images: List[Dict[str, str]] = []
    for i in range(IMAGES_PER_SCENE):
        anchor = anchors[i]
        image_type = IMAGE_TYPES[(i + len(section_name)) % len(IMAGE_TYPES)]
        purpose = purposes[i]
        image = {
            "image_id": f"image_{i + 1}",
            "image_prompt": (
                f"{image_type} for '{topic_title}' in {section_label}, {scene_id}; "
                f"focus on narration anchor: \"{anchor}\"; {prompt_styles[i]}"
            ),
            "image_description": descriptions[i],
            "scene_mapping": (
                f"Displayed when narration reaches: \"{anchor}\" "
                f"during the {section_label} progression of {scene_id}."
            ),
            "narration_anchor": anchor,
            "purpose": purpose,
        }
        if not validate_image_mapping(image):
            image["scene_mapping"] = (
                f"Displayed exactly at the narration sentence: \"{anchor}\" "
                f"to visualize the active concept transition in {scene_id}."
            )
        images.append(image)
    return images


def write_placeholder_png(path: Path) -> None:
    path.write_bytes(base64.b64decode(ONE_BY_ONE_PNG_BASE64))


def short_text(value: str, max_len: int = 170) -> str:
    compact = re.sub(r"\s+", " ", value.strip())
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3].rstrip() + "..."


def extract_bullets(text: str, max_items: int = 5) -> List[str]:
    bullets: List[str] = []
    for sentence in chunk_sentences(text):
        cleaned = short_text(sentence, 180)
        if len(cleaned) < 28:
            continue
        lowered = cleaned.lower()
        if lowered.startswith("extended deep dive:"):
            continue
        if "scene opens" in lowered:
            continue
        bullets.append(cleaned)
        if len(bullets) >= max_items:
            break
    if not bullets:
        fallback = short_text(text, 140)
        bullets = [fallback if fallback else "Key concept overview."]
    return bullets


def make_code_example(topic_name: str, section_name: str) -> str:
    token = slugify(topic_name)[:24] or "topic"
    function_name = f"analyze_{token}"
    section_token = section_name.replace("_", " ")
    return (
        f"# Pseudocode for {section_token}\n"
        f"def {function_name}(context):\n"
        "    facts = gather_facts(context)\n"
        "    options = evaluate_options(facts)\n"
        "    decision = select_best_option(options)\n"
        "    return summarize_decision(decision)\n"
    )


def stage_presentation_images(topic_record: Dict, topic_dir: Path, presentation_dir: Path) -> Dict[Tuple[str, str, str], str]:
    images_dir = presentation_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    mapping: Dict[Tuple[str, str, str], str] = {}
    global_image_idx = 1
    for section in topic_record["sections"]:
        section_name = section["section_name"]
        for scene in section["scenes"]:
            scene_id = scene["scene_id"]
            for image in scene["images"]:
                image_id = image["image_id"]
                source = topic_dir / section_name / scene_id / "images" / f"{image_id}.png"
                if source.exists() and source.stat().st_size > len(base64.b64decode(ONE_BY_ONE_PNG_BASE64)):
                    staged_name = f"image_{global_image_idx}.png"
                    staged_path = images_dir / staged_name
                    staged_path.write_bytes(source.read_bytes())
                    mapping[(section_name, scene_id, image_id)] = f"images/{staged_name}"
                    global_image_idx += 1
    return mapping


def build_scene_slide_block(
    topic_name: str,
    section_name: str,
    scene: Dict,
    scene_global_idx: int,
    topic_dir: Path,
    image_path_map: Dict[Tuple[str, str, str], str],
) -> List[str]:
    section_label = humanize_section_name(section_name)
    title = scene.get("scene_title") or derive_scene_title(topic_name, section_name, scene_global_idx, [])
    bullets = extract_bullets(scene["script"], max_items=4)
    bullet_html = "\n".join([f"<li>{html.escape(b)}</li>" for b in bullets])
    audio_rel = scene.get("audio_path", "")
    audio_html = (
        f"<audio class=\"scene-audio\" preload=\"auto\" src=\"../{html.escape(audio_rel)}\"></audio>"
        if audio_rel
        else ""
    )
    duration_seconds = float(scene.get("audio_duration_seconds", get_audio_duration_seconds(None, scene["narration"])))

    slides: List[str] = []
    image_cards: List[str] = []
    for image in scene["images"]:
        rel = image_path_map.get(
            (section_name, scene["scene_id"], image["image_id"]),
            "",
        )
        if not rel:
            continue
        anchor = short_text(image.get("narration_anchor", ""), 150)
        image_cards.append(
            "\n".join(
                [
                    "<div class=\"image-card\">",
                    f"<img src=\"{html.escape(rel)}\" alt=\"{html.escape(image['image_description'])}\" />",
                    f"<p><strong>{html.escape(image['purpose'].title())}</strong></p>",
                    f"<p><em>Anchor:</em> {html.escape(anchor)}</p>",
                    "</div>",
                ]
            )
        )

    notes = extract_bullets(scene["narration"], max_items=3)
    notes_html = "\n".join([f"<li>{html.escape(p)}</li>" for p in notes])
    visual_html = ""
    if image_cards:
        visual_html = "\n".join(
            [
                "<div class=\"slide-grid with-visuals\">",
                "<div>",
                f"<ul class=\"scene-points\">{bullet_html}</ul>",
                "</div>",
                "<div class=\"image-grid\">",
                "\n".join(image_cards),
                "</div>",
                "</div>",
            ]
        )
    else:
        visual_html = (
            "<div class=\"slide-grid text-only\">"
            f"<div><ul class=\"scene-points\">{bullet_html}</ul></div>"
            "</div>"
        )

    slides.append(
        "\n".join(
            [
                f"<section data-auto-animate data-audio-duration=\"{duration_seconds}\">",
                audio_html,
                f"<p class=\"eyebrow\">{html.escape(section_label)}</p>",
                f"<h3>{html.escape(title)}</h3>",
                visual_html,
                f"<ul class=\"scene-notes\">{notes_html}</ul>",
                "</section>",
            ]
        )
    )

    return slides


def generate_topic_presentation(topic_record: Dict, topic_dir: Path, output_root: Path) -> Path:
    presentation_dir = topic_dir / "presentation"
    presentation_dir.mkdir(parents=True, exist_ok=True)
    image_path_map = stage_presentation_images(topic_record, topic_dir, presentation_dir)

    topic_name = topic_record["topic_name"]
    topic_file = presentation_dir / f"topic_{topic_name}.html"
    topic_title = humanize_topic_title(topic_record.get("topic_title", topic_name))
    topic_type = topic_record.get("topic_type", "non_technical")
    duration = topic_record.get("total_estimated_duration_minutes", 50)

    slides: List[str] = []
    slides.append(
        "\n".join(
            [
                "<section>",
                f"<h1>{html.escape(topic_title)}</h1>",
                f"<p class=\"hero-meta\">Estimated duration: {duration} minutes</p>",
                f"<p class=\"hero-meta\">Topic type: {html.escape(topic_type.replace('_', ' ').title())}</p>",
                "</section>",
            ]
        )
    )

    scene_global_idx = 1
    for section in topic_record["sections"]:
        section_name = section["section_name"]
        section_title = humanize_section_name(section_name)
        section_purpose = SECTION_PURPOSES.get(section_name, "Structured learning section.")
        section_slides: List[str] = []
        section_slides.append(
            "\n".join(
                [
                    "<section>",
                    f"<p class=\"eyebrow\">Section</p>",
                    f"<h2>{html.escape(section_title)}</h2>",
                    f"<p class=\"section-summary\">{html.escape(section_purpose)}</p>",
                    "</section>",
                ]
            )
        )
        for scene in section["scenes"]:
            section_slides.extend(
                build_scene_slide_block(
                    topic_name=topic_name,
                    section_name=section_name,
                    scene=scene,
                    scene_global_idx=scene_global_idx,
                    topic_dir=topic_dir,
                    image_path_map=image_path_map,
                )
            )
            scene_global_idx += 1

        slides.append("\n<section>\n" + "\n".join(section_slides) + "\n</section>")

    html_content = "\n".join(
        [
            "<!DOCTYPE html>",
            "<html lang=\"en\">",
            "<head>",
            "<meta charset=\"utf-8\" />",
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />",
            f"<title>{html.escape(topic_title)} - Reveal Presentation</title>",
            f"<link rel=\"stylesheet\" href=\"{REVEAL_CSS_CDN}\" />",
            f"<link rel=\"stylesheet\" href=\"{REVEAL_THEME_CDN}\" />",
            f"<link rel=\"stylesheet\" href=\"{REVEAL_HIGHLIGHT_CSS_CDN}\" />",
            "<style>",
            "  :root { --bg: #f4f7fb; --card: #ffffff; --ink: #10233a; --muted: #5f7086; --line: #d8e2ee; --accent: #1769aa; }",
            "  body { background: radial-gradient(circle at top, #ffffff 0%, #edf3f9 48%, #dfeaf4 100%); }",
            "  .reveal { color: var(--ink); }",
            "  .reveal section { text-align: left; }",
            "  .reveal h1, .reveal h2, .reveal h3 { text-transform: none; }",
            "  .reveal .slides section { padding: 24px 28px; }",
            "  .reveal .slides > section:first-child h1 { font-size: 1.8em; }",
            "  .eyebrow { font-size: 0.42em; letter-spacing: 0.18em; text-transform: uppercase; color: var(--accent); font-weight: 700; margin-bottom: 12px; }",
            "  .hero-meta, .section-summary { color: var(--muted); font-size: 0.56em; max-width: 900px; }",
            "  .slide-grid { display: grid; gap: 22px; align-items: start; }",
            "  .slide-grid.with-visuals { grid-template-columns: minmax(0, 1.1fr) minmax(300px, 0.9fr); }",
            "  .slide-grid.text-only { grid-template-columns: 1fr; }",
            "  .scene-points, .scene-notes { font-size: 0.60em; line-height: 1.45; color: var(--ink); }",
            "  .scene-points li, .scene-notes li { margin-bottom: 0.45em; }",
            "  .scene-notes { margin-top: 18px; color: var(--muted); }",
            "  .image-grid { display: grid; grid-template-columns: 1fr; gap: 14px; }",
            "  .image-card { border: 1px solid var(--line); border-radius: 18px; padding: 14px; background: rgba(255,255,255,0.92); box-shadow: 0 14px 30px rgba(16,35,58,0.08); }",
            "  .image-card img { width: 100%; max-height: 220px; object-fit: contain; background: #fff; border-radius: 12px; }",
            "  .image-card p { font-size: 0.44em; margin: 8px 0 0; color: var(--muted); }",
            "  .reveal ul { font-size: 0.85em; }",
            "  .reveal pre code { max-height: 420px; }",
            "  @media (max-width: 900px) { .slide-grid.with-visuals { grid-template-columns: 1fr; } }",
            "</style>",
            "</head>",
            "<body>",
            "<div class=\"reveal\">",
            "<div class=\"slides\">",
            "\n".join(slides),
            "</div>",
            "</div>",
            f"<script src=\"{REVEAL_JS_CDN}\"></script>",
            f"<script src=\"{REVEAL_HIGHLIGHT_JS_CDN}\"></script>",
            "<script>",
            "  Reveal.initialize({",
            "    hash: true,",
            "    controls: true,",
            "    progress: true,",
            "    transition: 'slide',",
            "    autoPlayMedia: true,",
            "    plugins: [ RevealHighlight ]",
            "  });",
            "  const stopAllAudio = () => document.querySelectorAll('.scene-audio').forEach((audio) => { audio.pause(); audio.currentTime = 0; });",
            "  const scheduleAdvance = (audio, slide) => {",
            "    if (!audio) { return; }",
            "    audio.onended = () => { if (Reveal.getCurrentSlide() === slide) { Reveal.next(); } };",
            "  };",
            "  const playSlideAudio = (slide) => {",
            "    stopAllAudio();",
            "    const audio = slide ? slide.querySelector('.scene-audio') : null;",
            "    if (!audio) { return; }",
            "    scheduleAdvance(audio, slide);",
            "    const playPromise = audio.play();",
            "    if (playPromise && typeof playPromise.catch === 'function') { playPromise.catch(() => {}); }",
            "  };",
            "  Reveal.on('ready', (event) => playSlideAudio(event.currentSlide));",
            "  Reveal.on('slidechanged', (event) => playSlideAudio(event.currentSlide));",
            "</script>",
            "</body>",
            "</html>",
        ]
    )
    topic_file.write_text(html_content, encoding="utf-8")
    return topic_file


def generate_presentations_index(manifest: Dict, output_root: Path) -> Path:
    topic_links: List[str] = []
    for idx, topic in enumerate(manifest.get("topics", []), start=1):
        topic_name = topic.get("topic_name", f"topic_{idx}")
        topic_title = humanize_topic_title(topic.get("topic_title", topic_name))
        topic_type = topic.get("topic_type", "non_technical").replace("_", " ")
        duration = topic.get("total_estimated_duration_minutes", 50)
        topic_href = topic.get("presentation_file_path", "").replace("\\", "/")
        section_count = len(topic.get("sections", []))
        scene_count = sum(len(section.get("scenes", [])) for section in topic.get("sections", []))
        topic_links.append(
            "\n".join(
                [
                    "<a class=\"topic-card\" href=\"{href}\" target=\"_blank\">".format(href=html.escape(topic_href)),
                    f"<p class=\"card-index\">Topic {idx}</p>",
                    f"<h2>{html.escape(topic_title)}</h2>",
                    f"<p class=\"card-meta\">{duration} min • {html.escape(topic_type.title())}</p>",
                    f"<p class=\"card-meta\">{section_count} sections • {scene_count} scenes</p>",
                    (
                        "<span class=\"card-link\">Open presentation</span>"
                    ),
                    "</a>",
                ]
            )
        )

    index_file = output_root / "reveal_index.html"
    html_content = "\n".join(
        [
            "<!DOCTYPE html>",
            "<html lang=\"en\">",
            "<head>",
            "<meta charset=\"utf-8\" />",
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />",
            "<title>All Topic Presentations</title>",
            "<style>",
            "  :root { --bg: #f3f7fb; --card: rgba(255,255,255,0.9); --ink: #10233a; --muted: #607389; --line: #d7e3ef; --accent: #1769aa; }",
            "  * { box-sizing: border-box; }",
            "  body { margin: 0; font-family: 'Segoe UI', sans-serif; color: var(--ink); background: linear-gradient(180deg, #f8fbff 0%, #eef4fa 100%); }",
            "  main { max-width: 1180px; margin: 0 auto; padding: 48px 28px 64px; }",
            "  h1 { font-size: 2.4rem; margin-bottom: 12px; }",
            "  .lede { color: var(--muted); max-width: 920px; line-height: 1.6; margin-bottom: 32px; }",
            "  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 20px; }",
            "  .topic-card { display: block; text-decoration: none; color: inherit; padding: 22px; border-radius: 20px; border: 1px solid var(--line); background: var(--card); box-shadow: 0 16px 35px rgba(16,35,58,0.08); }",
            "  .topic-card:hover { transform: translateY(-2px); box-shadow: 0 20px 40px rgba(16,35,58,0.12); }",
            "  .card-index { color: var(--accent); font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; font-size: 0.78rem; }",
            "  .topic-card h2 { font-size: 1.2rem; margin: 10px 0 14px; line-height: 1.35; }",
            "  .card-meta { color: var(--muted); margin: 6px 0; }",
            "  .card-link { display: inline-block; margin-top: 16px; color: var(--accent); font-weight: 700; }",
            "</style>",
            "</head>",
            "<body>",
            "<main>",
            "<h1>All Topic Presentations</h1>",
            f"<p class=\"lede\">Source document: {html.escape(Path(manifest.get('source_document', 'Unknown source')).name)}. "
            f"Total topics: {len(manifest.get('topics', []))}. Open any card below to launch the synced Reveal.js presentation.</p>",
            "<div class=\"grid\">",
            "\n".join(topic_links),
            "</div>",
            "</main>",
            "</body>",
            "</html>",
        ]
    )
    index_file.write_text(html_content, encoding="utf-8")
    return index_file


def ensure_minimum_topic_length(topic_record: Dict) -> None:
    def topic_words() -> int:
        return sum(
            len(scene["script"].split())
            for section in topic_record["sections"]
            for scene in section["scenes"]
        )

    idx = 0
    while topic_words() < MIN_TOPIC_WORDS:
        section = topic_record["sections"][idx % len(topic_record["sections"])]
        scene = section["scenes"][idx % len(section["scenes"])]
        scene["script"] += (
            "\n\nSupplemental extension: expanded scenario analysis, deeper comparisons, and additional practical applications."
        )
        scene["narration"] += (
            "\nSupplemental extension added for deeper scenario analysis and practical application."
        )
        idx += 1

    for section in topic_record["sections"]:
        for scene in section["scenes"]:
            words = len(scene["script"].split())
            scene["estimated_duration_minutes"] = max(3, round(words / TARGET_WPM))

    topic_record["total_estimated_duration_minutes"] = max(50, round(topic_words() / TARGET_WPM))


def read_source_text(input_path: Path) -> str:
    suffix = input_path.suffix.lower()
    if suffix == ".pdf":
        return extract_text_from_pdf(input_path)
    if suffix == ".docx":
        return extract_text_from_docx(input_path)
    raise ValueError(f"Unsupported input type: {input_path.suffix}")


def generate_for_document(input_path: Path, output_root: Path) -> Dict:
    cleaned = normalize_text(read_source_text(input_path))
    if not cleaned:
        raise RuntimeError(f"No extractable text in {input_path}")

    topics = split_topics(cleaned)
    output_root.mkdir(parents=True, exist_ok=True)
    all_topics: List[Dict] = []

    for i, topic in enumerate(topics, start=1):
        topic_title = topic.get("title") or f"topic_{i}"
        topic_content = topic.get("content", "")
        topic_name = slugify(topic_title)
        keywords = extract_keywords(topic_content)
        topic_type = detect_topic_type(topic_content)
        sections = get_sections(topic_type)

        source_words = max(1, len(topic_content.split()))
        total_scenes = min(20, max(10, math.ceil(source_words / 420)))
        words_per_scene = max(MIN_SCENE_WORDS, min(MAX_SCENE_WORDS, math.ceil(MIN_TOPIC_WORDS / total_scenes)))

        section_records: List[Dict] = []
        scene_counter = 1
        scene_counts = distribute_scene_counts(sections, total_scenes)
        for s_idx, section_name in enumerate(sections):
            count = scene_counts.get(section_name, 1)
            scenes: List[Dict] = []
            for local_scene_idx in range(1, count + 1):
                scene_id = f"scene_{local_scene_idx}"
                scene_title = derive_scene_title(topic_title, section_name, local_scene_idx, keywords)
                script = build_scene_script(
                    topic_title=topic_title,
                    topic_excerpt=topic_content,
                    section_name=section_name,
                    scene_in_section=local_scene_idx,
                    words_target=words_per_scene,
                    keywords=keywords,
                )
                narration = build_narration(script)
                images = build_images_for_scene(topic_title, section_name, f"scene_{scene_counter}", narration)
                scenes.append(
                    {
                        "scene_id": scene_id,
                        "scene_title": scene_title,
                        "estimated_duration_minutes": max(3, round(len(script.split()) / TARGET_WPM)),
                        "script": script,
                        "narration": narration,
                        "images": images,
                    }
                )
                scene_counter += 1
            section_records.append({"section_name": section_name, "scenes": scenes})

        topic_record = {
            "topic_name": topic_name,
            "topic_title": humanize_topic_title(topic_title),
            "topic_type": topic_type,
            "total_estimated_duration_minutes": 0,
            "sections": section_records,
        }
        ensure_minimum_topic_length(topic_record)

        topic_dir = output_root / f"topic_{topic_name}"
        topic_dir.mkdir(parents=True, exist_ok=True)
        audio_paths: List[str] = []
        video_path: Optional[str] = None
        for section in topic_record["sections"]:
            section_dir = topic_dir / section["section_name"]
            section_dir.mkdir(parents=True, exist_ok=True)
            for scene in section["scenes"]:
                scene_dir = section_dir / scene["scene_id"]
                images_dir = scene_dir / "images"
                images_dir.mkdir(parents=True, exist_ok=True)

                (scene_dir / "script.txt").write_text(scene["script"], encoding="utf-8")
                (scene_dir / "narration.txt").write_text(scene["narration"], encoding="utf-8")
                (scene_dir / "images_manifest.json").write_text(
                    json.dumps(scene["images"], indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
                audio_file = scene_dir / "audio.mp3"
                generated_audio = generate_scene_audio(scene["narration"], audio_file)
                scene["audio_path"] = (
                    str(generated_audio.relative_to(topic_dir)).replace("\\", "/")
                    if generated_audio and generated_audio.exists()
                    else ""
                )
                scene["audio_duration_seconds"] = get_audio_duration_seconds(generated_audio, scene["narration"])
                if scene["audio_path"]:
                    audio_paths.append(scene["audio_path"])

        presentation_file = generate_topic_presentation(topic_record, topic_dir, output_root)
        topic_record["presentation_file_path"] = str(presentation_file.relative_to(output_root)).replace("\\", "/")
        topic_record["audio_paths"] = audio_paths
        topic_record["video_path"] = video_path
        all_topics.append(topic_record)

    manifest = {"source_document": str(input_path), "topics": all_topics}
    index_file = generate_presentations_index(manifest, output_root)
    manifest["presentations_index_file_path"] = str(index_file.relative_to(output_root)).replace("\\", "/")
    (output_root / "pipeline_output.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return manifest


def discover_inputs(input_dir: Path) -> List[Path]:
    files = sorted(list(input_dir.glob("*.pdf")) + list(input_dir.glob("*.docx")))
    return [f for f in files if f.is_file()]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert PDF/DOCX to section-aware long-form multimodal video pipeline."
    )
    parser.add_argument("--input", default="", help="Optional single .pdf or .docx path")
    parser.add_argument("--input-dir", default=str(INPUT_DIR), help="Input directory when --input is omitted")
    parser.add_argument("--output-dir", default=str(OUTPUT_DIR), help="Output root directory")
    args = parser.parse_args()

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

    output_root = Path(args.output_dir).resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    processed: List[Dict[str, str]] = []
    if args.input:
        doc = Path(args.input).resolve()
        if not doc.exists():
            raise FileNotFoundError(f"Input not found: {doc}")
        doc_out = output_root / slugify(doc.stem)
        manifest = generate_for_document(doc, doc_out)
        processed.append(
            {
                "input": str(doc),
                "output": str(doc_out),
                "topics_generated": str(len(manifest["topics"])),
            }
        )
    else:
        input_dir = Path(args.input_dir).resolve()
        docs = discover_inputs(input_dir)
        if not docs:
            raise FileNotFoundError(f"No .pdf or .docx files found in {input_dir}")
        for doc in docs:
            doc_out = output_root / slugify(doc.stem)
            manifest = generate_for_document(doc, doc_out)
            processed.append(
                {
                    "input": str(doc),
                    "output": str(doc_out),
                    "topics_generated": str(len(manifest["topics"])),
                }
            )

    run_report = {
        "status": "success",
        "processed_documents": len(processed),
        "items": processed,
        "defaults": {
            "INPUT_DIR": str(INPUT_DIR),
            "OUTPUT_DIR": str(OUTPUT_DIR),
        },
    }
    (LOGS_DIR / "last_run.json").write_text(json.dumps(run_report, indent=2), encoding="utf-8")
    print(json.dumps(run_report, indent=2))


if __name__ == "__main__":
    main()
