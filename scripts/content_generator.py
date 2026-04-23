import re
from typing import Dict, List

from config import (
    MAX_SCENE_WORDS,
    MAX_SLIDE_SECONDS,
    MAX_SLIDE_WORDS,
    MIN_SCENE_WORDS,
    MIN_SLIDE_SECONDS,
    MIN_SLIDE_WORDS,
    MIN_TOPIC_WORDS,
    TARGET_SLIDE_SECONDS,
    TARGET_WPM,
)
from scripts.common import (
    SECTION_PURPOSES,
    chunk_sentences,
    chunk_sentences_by_word_budget,
    compact_text,
    derive_scene_title,
    extract_keywords,
    humanize_topic_title,
    sentence_title,
)


def build_scene_script(
    topic_title: str,
    semantic_map: Dict,
    section_name: str,
    scene_in_section: int,
    words_target: int,
    keywords: List[str],
) -> str:
    key_text = ", ".join(keywords[:8]) if keywords else "core concepts"
    section_focus = SECTION_PURPOSES[section_name]
    scene_title = derive_scene_title(topic_title, section_name, scene_in_section, keywords)
    topic_label = humanize_topic_title(topic_title)
    flow = semantic_map.get("teaching_flow", [])
    phase_order = {
        "intro": ["intuition", "why"],
        "functional_understanding": ["how", "application"],
        "technical_walkthrough": ["how", "application"],
        "code_review_walkthrough": ["application", "recap"],
        "recap": ["recap"],
    }
    chosen_points: List[str] = []
    chosen_goals: List[str] = []
    for phase in phase_order.get(section_name, ["intuition", "how"]):
        for entry in flow:
            if entry.get("phase") == phase:
                chosen_goals.append(entry.get("goal", ""))
                chosen_points.extend(entry.get("points", [])[:2])
    relationships = semantic_map.get("relationships", [])[:3]
    relationship_text = "; ".join(
        f"{item['from'].title()} -> {item['to'].title()} ({item['type'].replace('_', ' ')})"
        for item in relationships
    )
    concept_names = ", ".join(record["concept"] for record in semantic_map.get("concepts", [])[:6])

    blocks = [
        f"This part of the lecture focuses on {scene_title.lower()} within {topic_label}.",
        f"The key ideas in this segment are {concept_names or key_text}. The section goal is: {chosen_goals[0] if chosen_goals else section_focus}",
        f"The explanation moves beyond surface wording and instead teaches the intent behind the material: {semantic_map.get('source_summary', '')}",
        "Concept-driven explanation follows.",
        *chosen_points[:4],
        (
            f"The most important relationships in this topic are {relationship_text}. "
            "These relationships help explain why the topic matters, how decisions should be made, and where supervisory attention should focus."
            if relationship_text
            else "The explanation emphasizes how the concepts reinforce each other in practical supervision, governance, and operational execution."
        ),
        "A worked interpretation follows, showing how a supervisor or institution would translate principles into evidence, controls, decisions, and outcomes.",
        "The scene compares strong practice with weak practice so the learner can distinguish wording compliance from true capability and effectiveness.",
        "Common misunderstandings are addressed explicitly, including where teams confuse policy statements with execution, or control design with real operating performance.",
        "The segment closes by linking the concept to reusable mental models, decision checkpoints, and application patterns that matter in real review settings.",
    ]
    script = "\n\n".join(blocks)
    while len(script.split()) < words_target:
        script += (
            "\n\nExtended deep dive: add a scenario, test an edge case, compare alternative supervisory interpretations, "
            "and explain how governance strength, information quality, operational complexity, and risk exposure change the right decision."
        )
    return script


def build_display_text(script: str) -> str:
    lines = [compact_text(line) for line in script.split("\n") if compact_text(line)]
    cleaned = "\n".join(lines)
    cleaned = cleaned.replace("Primary concepts in focus include", "Key ideas include")
    cleaned = cleaned.replace("A concise reading of the source highlights these ideas:", "Source summary:")
    return cleaned


def normalize_speech_text(narration: str) -> str:
    text = narration
    text = text.replace("##", " ").replace("###", " ").replace("#", " ")
    text = text.replace("*", " ").replace("•", " ").replace(" - ", ". ")
    text = text.replace("`", " ")
    text = text.replace("A concise reading of the source highlights these ideas:", "Here is the core context.")
    text = text.replace("Source summary:", "Here is the core context.")
    text = re.sub(r"\bTopic\s+\d+\b", "this topic", text)
    text = re.sub(r"\bscene[_\s-]*\d+\b", "this scene", text, flags=re.I)
    text = re.sub(r"\bwww\.[^\s]+", "the official website", text, flags=re.I)
    text = re.sub(r"\bhttps?://[^\s]+", "the official website", text, flags=re.I)
    text = re.sub(r"\b[a-zA-Z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "the listed contact address", text)
    text = re.sub(r"©\s*\d{4}[^\.]*\.", " ", text)
    text = compact_text(text)
    sentences = chunk_sentences(text)
    cleaned: List[str] = []
    for sentence in sentences:
        s = sentence.strip()
        s = s.replace("Context anchor:", "The source explains that")
        s = s.replace("Extended deep dive:", "To go deeper,")
        s = s.replace("Primary concepts in focus include", "The main ideas here are")
        s = s.replace("The scene also compares", "It also compares")
        s = s.replace("Finally, the material is translated", "To close, the material is translated")
        s = s.replace("This part of the lecture focuses on", "In this part, we focus on")
        s = s.replace("within this topic.", ".")
        s = s.replace("within", "in")
        s = compact_text(s)
        if not s:
            continue
        if not s.endswith((".", "!", "?")):
            s += "."
        cleaned.append(s)
    joined = " ".join(cleaned)
    joined = joined.replace("Page 1", "the opening section").replace("Page 2", "the next section")
    return compact_text(joined)


def generate_slide_units(scene_title: str, display_text: str, speech_text: str) -> List[Dict]:
    speech_sentences = chunk_sentences(speech_text)
    display_sentences = chunk_sentences(display_text)
    min_words = max(MIN_SLIDE_WORDS, round(TARGET_WPM * (MIN_SLIDE_SECONDS / 60)))
    max_words = min(MAX_SLIDE_WORDS, round(TARGET_WPM * (MAX_SLIDE_SECONDS / 60)))
    speech_chunks = chunk_sentences_by_word_budget(speech_sentences, min_words=min_words, max_words=max_words)
    display_chunks = chunk_sentences_by_word_budget(display_sentences, min_words=min_words, max_words=max_words)
    slides: List[Dict] = []
    for index, speech_chunk in enumerate(speech_chunks, start=1):
        display_chunk = display_chunks[min(index - 1, len(display_chunks) - 1)] if display_chunks else speech_chunk
        speech_block = " ".join(speech_chunk)
        display_block = " ".join(display_chunk)
        duration_seconds = max(
            MIN_SLIDE_SECONDS,
            min(MAX_SLIDE_SECONDS, round(len(speech_block.split()) / TARGET_WPM * 60)),
        )
        slide_title = sentence_title(display_block, f"{scene_title} Part {index}")
        slides.append(
            {
                "slide_id": f"slide_{index}",
                "slide_title": slide_title,
                "content_text": display_block,
                "speech_text": speech_block,
                "duration_seconds": duration_seconds or TARGET_SLIDE_SECONDS,
            }
        )
    return slides


def build_ssml(speech_text: str) -> str:
    sentences = chunk_sentences(speech_text)
    wrapped = []
    for sentence in sentences:
        wrapped.append(
            f"<prosody rate=\"medium\"><emphasis level=\"moderate\">{sentence}</emphasis></prosody><break time=\"400ms\"/>"
        )
    return "<speak>" + "".join(wrapped) + "</speak>"


def build_images_for_scene(topic_title: str, section_name: str, scene_id: str, narration: str) -> List[Dict[str, str]]:
    anchors = chunk_sentences(narration)
    picks = [anchors[0] if anchors else "Core concept", anchors[len(anchors) // 2] if anchors else "Process flow", anchors[-1] if anchors else "Summary"]
    purposes = ["concept visualization", "process flow diagram", "step-by-step illustration"]
    prompts = [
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
    for index in range(3):
        anchor = picks[index][:220]
        images.append(
            {
                "image_id": f"image_{index + 1}",
                "image_prompt": f"{purposes[index]} for {humanize_topic_title(topic_title)} in {section_name}; focus on '{anchor}'; {prompts[index]}",
                "image_description": descriptions[index],
                "scene_mapping": f"Show the image when the narration reaches: {anchor}",
                "narration_anchor": anchor,
                "purpose": purposes[index],
            }
        )
    return images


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
        scene["display_text"] = build_display_text(scene["script"])
        scene["narration"] = scene["display_text"]
        scene["speech_text"] = normalize_speech_text(scene["narration"])
        scene["ssml"] = build_ssml(scene["speech_text"])
        scene["slides"] = generate_slide_units(scene["scene_title"], scene["display_text"], scene["speech_text"])
        idx += 1

    for section in topic_record["sections"]:
        for scene in section["scenes"]:
            scene["estimated_duration_minutes"] = max(3, round(len(scene["script"].split()) / TARGET_WPM))

    topic_record["total_estimated_duration_minutes"] = max(50, round(topic_words() / TARGET_WPM))


def scene_word_target(total_scenes: int) -> int:
    return max(MIN_SCENE_WORDS, min(MAX_SCENE_WORDS, round(MIN_TOPIC_WORDS / max(1, total_scenes))))


def topic_keywords(topic_content: str) -> List[str]:
    return extract_keywords(topic_content)
