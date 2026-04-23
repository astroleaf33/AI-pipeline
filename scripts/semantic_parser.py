import re
from typing import Dict, List, Tuple

from scripts.common import clean_source_excerpt, chunk_sentences, compact_text, extract_keywords, humanize_topic_title, short_text


def _top_sentences_for_keyword(text: str, keyword: str, limit: int = 3) -> List[str]:
    matches: List[str] = []
    for sentence in chunk_sentences(text):
        if keyword.lower() in sentence.lower():
            matches.append(compact_text(sentence))
        if len(matches) >= limit:
            break
    return matches


def _extract_relationships(sentences: List[str], keywords: List[str], limit: int = 8) -> List[Dict[str, str]]:
    relationships: List[Dict[str, str]] = []
    seen: set[Tuple[str, str]] = set()
    for sentence in sentences:
        lowered = sentence.lower()
        present = [keyword for keyword in keywords[:8] if keyword.lower() in lowered]
        if len(present) < 2:
            continue
        left, right = present[0], present[1]
        pair = tuple(sorted((left, right)))
        if pair in seen:
            continue
        seen.add(pair)
        relation_type = "interaction"
        if any(token in lowered for token in ["because", "therefore", "drives", "leads to"]):
            relation_type = "cause_effect"
        elif any(token in lowered for token in ["requires", "must", "should"]):
            relation_type = "requirement"
        elif any(token in lowered for token in ["supports", "helps", "enables"]):
            relation_type = "support"
        relationships.append(
            {
                "from": left,
                "to": right,
                "type": relation_type,
                "evidence": short_text(sentence, 220),
            }
        )
        if len(relationships) >= limit:
            break
    return relationships


def build_semantic_map(topic_title: str, topic_text: str, keywords: List[str] | None = None) -> Dict:
    topic_label = humanize_topic_title(topic_title)
    keywords = keywords or extract_keywords(topic_text)
    sentences = [compact_text(sentence) for sentence in chunk_sentences(topic_text) if sentence.strip()]
    concept_records: List[Dict[str, str]] = []
    for keyword in keywords[:10]:
        evidence = _top_sentences_for_keyword(topic_text, keyword, limit=2)
        concept_records.append(
            {
                "concept": keyword.replace("-", " ").title(),
                "role": "core concept" if len(concept_records) < 4 else "supporting concept",
                "evidence": evidence,
            }
        )

    intent_candidates = [
        sentence for sentence in sentences
        if any(token in sentence.lower() for token in ["objective", "purpose", "ensure", "promote", "protect", "supervise", "govern"])
    ]
    why_candidates = [
        sentence for sentence in sentences
        if any(token in sentence.lower() for token in ["because", "so that", "in order to", "benefit", "stability", "protection"])
    ]
    how_candidates = [
        sentence for sentence in sentences
        if any(token in sentence.lower() for token in ["process", "framework", "through", "using", "review", "reporting", "assessment"])
    ]
    risk_candidates = [
        sentence for sentence in sentences
        if any(token in sentence.lower() for token in ["risk", "failure", "weakness", "sanction", "capital", "control"])
    ]

    teaching_flow = [
        {
            "phase": "intuition",
            "goal": f"Build intuition for {topic_label} by identifying the main concepts and the context in which they matter.",
            "points": [short_text(item, 220) for item in intent_candidates[:2] or sentences[:2]],
        },
        {
            "phase": "why",
            "goal": f"Explain why {topic_label} matters for policyholders, supervisors, markets, or operational decision making.",
            "points": [short_text(item, 220) for item in why_candidates[:3] or intent_candidates[:3] or sentences[:3]],
        },
        {
            "phase": "how",
            "goal": f"Explain how the framework or mechanism operates in practice.",
            "points": [short_text(item, 220) for item in how_candidates[:3] or sentences[2:5]],
        },
        {
            "phase": "application",
            "goal": f"Show how to apply {topic_label} when evaluating real scenarios, controls, or supervisory judgments.",
            "points": [short_text(item, 220) for item in risk_candidates[:3] or sentences[4:7]],
        },
        {
            "phase": "recap",
            "goal": "Close with the most reusable insights, decisions, and caution points.",
            "points": [record["concept"] for record in concept_records[:5]],
        },
    ]

    return {
        "topic_title": topic_label,
        "concepts": concept_records,
        "relationships": _extract_relationships(sentences, keywords),
        "intent": [short_text(item, 220) for item in intent_candidates[:4] or sentences[:4]],
        "teaching_flow": teaching_flow,
        "source_summary": clean_source_excerpt(" ".join(sentences[:12])),
    }
