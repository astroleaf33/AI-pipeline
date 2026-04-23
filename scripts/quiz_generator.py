import random
from pathlib import Path
from typing import Dict, List

from config import QUIZ_BANK_COUNTS, QUIZ_RUNTIME_COUNTS
from scripts.common import write_json


def _build_question(
    difficulty: str,
    prompt: str,
    correct: str,
    distractors: List[str],
    explanation: str,
) -> Dict:
    options = [correct] + distractors[:3]
    random.Random(prompt).shuffle(options)
    return {
        "difficulty": difficulty,
        "question": prompt,
        "options": options,
        "correct_answer": correct,
        "explanation": explanation,
    }


def _concepts(topic_record: Dict) -> List[str]:
    concepts = topic_record.get("semantic_map", {}).get("concepts", [])
    names = [entry["concept"] for entry in concepts]
    return names or [topic_record.get("topic_title", "the topic")]


def _relationships(topic_record: Dict) -> List[Dict]:
    return topic_record.get("semantic_map", {}).get("relationships", [])


def build_question_bank(topic_record: Dict) -> List[Dict]:
    topic_title = topic_record.get("topic_title", "this topic")
    concepts = _concepts(topic_record)
    relationships = _relationships(topic_record)
    questions: List[Dict] = []

    for idx in range(QUIZ_BANK_COUNTS["easy"]):
        concept = concepts[idx % len(concepts)]
        distractors = [c for c in concepts if c != concept][:3] or [f"{concept} metrics", f"{concept} avoidance", f"{concept} exception"]
        questions.append(
            _build_question(
                "easy",
                f"Which option best describes why {concept} matters within {topic_title}?",
                f"It shapes how the topic is interpreted and applied in practice.",
                [
                    f"It only appears as a glossary term without decision impact.",
                    f"It replaces every other concept in the framework.",
                    f"It matters only when the document discusses historical background.",
                ],
                f"{concept} is included because it helps the learner understand purpose, interpretation, and application instead of memorising isolated wording.",
            )
        )

    for idx in range(QUIZ_BANK_COUNTS["medium"]):
        relation = relationships[idx % len(relationships)] if relationships else {
            "from": concepts[idx % len(concepts)],
            "to": concepts[(idx + 1) % len(concepts)],
            "type": "interaction",
        }
        questions.append(
            _build_question(
                "medium",
                f"A team is strong in {relation['from'].title()} but weak in {relation['to'].title()}. What is the most likely supervisory concern?",
                f"The relationship between the two concepts will break down in practice, weakening effective execution.",
                [
                    f"No concern, because each concept can be assessed in complete isolation.",
                    f"The issue is purely cosmetic and has no bearing on outcomes.",
                    f"The framework would treat the weakness as irrelevant if documentation exists.",
                ],
                f"Medium questions test application. The learner must understand that {relation['from']} and {relation['to']} influence each other when decisions, controls, or supervision are evaluated.",
            )
        )

    for idx in range(QUIZ_BANK_COUNTS["hard"]):
        concept = concepts[idx % len(concepts)]
        relation = relationships[idx % len(relationships)] if relationships else {
            "from": concept,
            "to": concepts[(idx + 1) % len(concepts)],
            "type": "requirement",
        }
        questions.append(
            _build_question(
                "hard",
                f"Which scenario best demonstrates deep understanding of {topic_title} when balancing {relation['from'].title()} and {relation['to'].title()}?",
                f"A reviewer tests intent, implementation quality, and evidence trails before concluding that the framework is operating effectively.",
                [
                    f"A reviewer accepts policy wording alone as proof that the framework works.",
                    f"A reviewer ignores relationships between concepts and scores each statement independently.",
                    f"A reviewer focuses only on memorised definitions instead of operational evidence.",
                ],
                f"Hard questions ask for reasoning. The best answer demonstrates concept relationships, supervisory judgment, and evidence-based application rather than literal recall.",
            )
        )

    return questions


def build_runtime_quiz(question_bank: List[Dict]) -> List[Dict]:
    rng = random.Random(42)
    quiz: List[Dict] = []
    for difficulty, count in QUIZ_RUNTIME_COUNTS.items():
        pool = [question for question in question_bank if question["difficulty"] == difficulty]
        quiz.extend(rng.sample(pool, min(count, len(pool))))
    return quiz


def write_topic_quiz_assets(topic_record: Dict, topic_dir: Path) -> Dict[str, str]:
    quiz_dir = topic_dir / "quiz"
    quiz_dir.mkdir(parents=True, exist_ok=True)
    question_bank = build_question_bank(topic_record)
    runtime_quiz = build_runtime_quiz(question_bank)
    question_bank_path = quiz_dir / "question_bank.json"
    runtime_path = quiz_dir / "quiz_runtime.json"
    write_json(question_bank_path, {"topic": topic_record.get("topic_title", ""), "questions": question_bank})
    write_json(runtime_path, {"topic": topic_record.get("topic_title", ""), "questions": runtime_quiz})
    helper_script = quiz_dir / "quiz_generator.py"
    helper_script.write_text(
        "\n".join(
            [
                "import json, random",
                "from pathlib import Path",
                "",
                "quiz_dir = Path(__file__).parent",
                "bank = json.loads((quiz_dir / 'question_bank.json').read_text(encoding='utf-8'))['questions']",
                "random.seed(42)",
                "quiz = []",
                "for difficulty, count in [('easy', 7), ('medium', 7), ('hard', 1)]:",
                "    pool = [q for q in bank if q['difficulty'] == difficulty]",
                "    quiz.extend(random.sample(pool, min(count, len(pool))))",
                "(quiz_dir / 'quiz_runtime.json').write_text(json.dumps({'questions': quiz}, indent=2), encoding='utf-8')",
                "print('quiz_runtime.json updated')",
            ]
        ),
        encoding="utf-8",
    )
    return {
        "question_bank_path": str(question_bank_path.relative_to(topic_dir)).replace("\\", "/"),
        "quiz_runtime_path": str(runtime_path.relative_to(topic_dir)).replace("\\", "/"),
    }
