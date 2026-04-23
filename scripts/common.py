import html
import json
import re
import shutil
from pathlib import Path
from typing import Dict, List


SECTION_PURPOSES = {
    "intro": "Introduce the topic, build intuition, and explain why it matters.",
    "functional_understanding": "Explain how the process works with examples and real-world analogies.",
    "technical_walkthrough": "Provide technical depth, internal mechanics, and architecture-level explanation.",
    "code_review_walkthrough": "Walk through implementation details, pseudocode, and review logic line by line.",
    "recap": "Summarize key ideas, reinforce retention, and provide closure.",
}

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
        "Core Context and Motivation",
        "The Big Picture",
        "Building the Foundation",
    ],
    "functional_understanding": [
        "How the Framework Works",
        "Operational Responsibilities",
        "Practical Interpretation",
        "How It Plays Out in Practice",
    ],
    "technical_walkthrough": [
        "Detailed Mechanics",
        "Supervisory Architecture",
        "Technical Interpretation",
        "Implementation Detail",
    ],
    "code_review_walkthrough": [
        "Implementation Logic",
        "Control Review Lens",
        "Rule-by-Rule Walkthrough",
        "Decision Flow Analysis",
    ],
    "recap": [
        "Key Takeaways",
        "What to Remember",
        "Closing Synthesis",
        "Final Review and Next Steps",
    ],
}


def ensure_dirs(paths: List[Path]) -> None:
    for path in paths:
        path.mkdir(parents=True, exist_ok=True)


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", text.lower().strip())
    return re.sub(r"_+", "_", cleaned).strip("_") or "untitled_topic"


def compact_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def short_text(value: str, max_len: int = 170) -> str:
    compact = compact_text(value)
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3].rstrip() + "..."


def clean_source_excerpt(text: str, max_sentences: int = 6) -> str:
    text = re.sub(r"##\s*Page\s+\d+", " ", text, flags=re.I)
    text = re.sub(r"\bwww\.[^\s]+", "the official website", text, flags=re.I)
    text = re.sub(r"\bhttps?://[^\s]+", "the official website", text, flags=re.I)
    text = re.sub(r"\b[a-zA-Z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "the listed contact address", text)
    text = re.sub(r"\bTel\.\s*[:+]?\s*[\d\-\+\s]+\b", "the listed contact number", text, flags=re.I)
    text = re.sub(r"©\s*\d{4}[^\.]*\.", " ", text)
    text = compact_text(text)
    sentences = chunk_sentences(text)
    if sentences:
        return " ".join(sentences[:max_sentences])
    return short_text(text, 700)


def chunk_sentences(text: str) -> List[str]:
    return [s.strip() for s in re.split(r"(?<=[\.\!\?])\s+", text) if s.strip()]


def chunk_sentences_by_word_budget(sentences: List[str], min_words: int, max_words: int) -> List[List[str]]:
    chunks: List[List[str]] = []
    current: List[str] = []
    current_words = 0
    for sentence in sentences:
        words = len(sentence.split())
        if current and current_words + words > max_words:
            chunks.append(current)
            current = []
            current_words = 0
        current.append(sentence)
        current_words += words
        if current_words >= min_words:
            chunks.append(current)
            current = []
            current_words = 0
    if current:
        chunks.append(current)
    return chunks


def extract_bullets(text: str, max_items: int = 5) -> List[str]:
    items: List[str] = []
    for sentence in chunk_sentences(text):
        cleaned = short_text(sentence, 180)
        if len(cleaned) < 28:
            continue
        lowered = cleaned.lower()
        if lowered.startswith("extended deep dive:"):
            continue
        if "scene opens" in lowered:
            continue
        items.append(cleaned)
        if len(items) >= max_items:
            break
    if not items:
        fallback = short_text(text, 150)
        items = [fallback or "Key concept overview."]
    return items


def sentence_title(text: str, fallback: str) -> str:
    sentences = chunk_sentences(text)
    if not sentences:
        return fallback
    candidate = re.sub(r"^[^A-Za-z0-9]+", "", sentences[0]).strip()
    candidate = re.sub(r"[:;,-]\s.*$", "", candidate).strip()
    if re.search(r"\.{3,}|\bpage\b|^\d+\b", candidate, flags=re.I):
        return fallback
    candidate = short_text(candidate, 68)
    return candidate if len(candidate) >= 12 else fallback


def humanize_topic_title(value: str) -> str:
    value = re.sub(r"^ICP\s*(\d+)\s*", r"ICP \1 ", value.strip(), flags=re.I)
    value = re.sub(r"\s+", " ", value).strip(" -:")
    if re.fullmatch(r"topic[_\s-]*\d+", value, flags=re.I):
        return value.replace("_", " ").title()
    return value


def fallback_topic_title(keywords: List[str], default_value: str) -> str:
    selected = [word.replace("-", " ").title() for word in keywords[:3]]
    if selected:
        if len(selected) == 1:
            return selected[0]
        if len(selected) == 2:
            return f"{selected[0]} and {selected[1]}"
        return f"{selected[0]}, {selected[1]}, and {selected[2]}"
    return humanize_topic_title(default_value)


def humanize_section_name(section_name: str) -> str:
    return SECTION_DISPLAY_NAMES.get(section_name, section_name.replace("_", " ").title())


def derive_scene_title(topic_title: str, section_name: str, scene_in_section: int, keywords: List[str]) -> str:
    patterns = SCENE_TITLE_PATTERNS.get(section_name, ["Guided Walkthrough"])
    prefix = patterns[(scene_in_section - 1) % len(patterns)]
    keyword_bits = [w.replace("-", " ").title() for w in keywords[:2] if len(w) > 3]
    if keyword_bits:
        return f"{prefix}: {' and '.join(keyword_bits)}"
    return f"{prefix}: {humanize_topic_title(topic_title)}"


def extract_keywords(text: str, limit: int = 12) -> List[str]:
    words = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    stop = {
        "this", "that", "with", "from", "into", "about", "there", "their", "where", "which",
        "because", "these", "those", "have", "been", "will", "your", "they", "them", "when",
        "what", "why", "how", "would", "could", "should", "under", "within", "shall", "must",
    }
    freq: Dict[str, int] = {}
    for word in words:
        if word in stop:
            continue
        freq[word] = freq.get(word, 0) + 1
    ranked = sorted(freq.items(), key=lambda item: (-item[1], item[0]))
    return [word for word, _ in ranked[:limit]]


def write_json(path: Path, payload: Dict) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def read_json(path: Path) -> Dict:
    return json.loads(path.read_text(encoding="utf-8"))


def escape(value: str) -> str:
    return html.escape(value)


def command_exists(command_name: str) -> bool:
    return shutil.which(command_name) is not None
