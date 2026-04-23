import math
import re
from typing import Dict, List, Tuple


def is_heading_candidate(line: str) -> bool:
    line = line.strip()
    if not line:
        return False
    if re.match(r"^#+\s*page\s+\d+", line, re.I):
        return False
    if len(line) > 110:
        return False
    if re.match(r"^(chapter|section|part|unit|introduction|acronyms|contents)\b", line, re.I):
        return True
    if re.match(r"^icp\s+\d+\b", line, re.I):
        return True
    if re.match(r"^\d+(\.\d+)*[\)\.]?\s+[A-Za-z]", line):
        return True
    words = re.findall(r"[A-Za-z]+", line)
    if len(words) < 2:
        return False
    if len(words) <= 12 and line.isupper():
        return True
    title_case_ratio = sum(1 for word in words if word[0].isupper()) / len(words)
    return len(words) <= 14 and title_case_ratio >= 0.65 and not line.endswith((".", "!", "?", ":"))


def semantic_chunk_topics(text: str) -> List[Dict[str, str]]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        return [{"title": "topic_1", "content": text}]
    topics: List[Dict[str, str]] = []
    current: List[str] = []
    current_words = 0
    target_words = 2200
    idx = 1
    for paragraph in paragraphs:
        current.append(paragraph)
        current_words += len(paragraph.split())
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
    for index, line in enumerate(lines):
        if is_heading_candidate(line):
            heading_positions.append((index, line.strip()))

    if not heading_positions:
        return semantic_chunk_topics(text)

    heading_positions.append((len(lines), "__END__"))
    topics: List[Dict[str, str]] = []
    for index in range(len(heading_positions) - 1):
        start_idx, title = heading_positions[index]
        end_idx, _ = heading_positions[index + 1]
        content = "\n".join(lines[start_idx + 1 : end_idx]).strip()
        if len(content.split()) >= 140:
            topics.append({"title": title, "content": content})

    if not topics or len(topics) > 100:
        return semantic_chunk_topics(text)
    return topics


def detect_topic_type(topic_text: str) -> str:
    lowered = topic_text.lower()
    code_tokens = ["code", "implementation", "function", "method", "class", "api", "pseudocode"]
    technical_tokens = ["architecture", "algorithm", "framework", "capital", "risk", "governance", "supervision"]
    if any(token in lowered for token in code_tokens):
        return "code"
    if any(token in lowered for token in technical_tokens):
        return "technical"
    return "non_technical"


def get_sections(topic_type: str) -> List[str]:
    if topic_type == "code":
        return ["intro", "functional_understanding", "technical_walkthrough", "code_review_walkthrough", "recap"]
    if topic_type == "technical":
        return ["intro", "functional_understanding", "technical_walkthrough", "recap"]
    return ["intro", "functional_understanding", "recap"]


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
    diff = total_scenes - sum(counts.values())
    if diff != 0 and sections:
        counts[sections[0]] = max(1, counts[sections[0]] + diff)
    return counts


def estimate_scene_count(source_words: int, min_scenes: int, max_scenes: int) -> int:
    return min(max_scenes, max(min_scenes, math.ceil(max(1, source_words) / 420)))
