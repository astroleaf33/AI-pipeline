from pathlib import Path
from typing import Dict, List

from scripts.common import read_json


def validate_slide_units(topic_record: Dict) -> List[str]:
    errors: List[str] = []
    for section in topic_record.get("sections", []):
        for scene in section.get("scenes", []):
            for slide in scene.get("slides", []):
                bullet_count = len(slide.get("content_text", "").split(". "))
                if bullet_count > 8:
                    errors.append(f"{topic_record.get('topic_name')}/{scene.get('scene_id')}/{slide.get('slide_id')} has too many content segments.")
                if len(slide.get("content_text", "")) > 1800:
                    errors.append(f"{topic_record.get('topic_name')}/{scene.get('scene_id')}/{slide.get('slide_id')} content may overflow.")
    return errors


def validate_audio_files(topic_dir: Path, topic_record: Dict) -> List[str]:
    errors: List[str] = []
    for section in topic_record.get("sections", []):
        for scene in section.get("scenes", []):
            for rel in [scene.get("audio_path", "")] + [slide.get("audio_path", "") for slide in scene.get("slides", [])]:
                if not rel:
                    continue
                path = topic_dir / rel
                if not path.exists() or path.stat().st_size <= 0:
                    errors.append(f"Missing or empty audio file: {rel}")
    return errors


def validate_quiz_assets(topic_dir: Path) -> List[str]:
    errors: List[str] = []
    bank_path = topic_dir / "quiz" / "question_bank.json"
    runtime_path = topic_dir / "quiz" / "quiz_runtime.json"
    if not bank_path.exists():
        return ["Question bank is missing."]
    bank = read_json(bank_path)
    questions = bank.get("questions", [])
    if len(questions) != 100:
        errors.append(f"Expected 100 quiz questions, found {len(questions)}.")
    counts = {"easy": 0, "medium": 0, "hard": 0}
    for question in questions:
        counts[question["difficulty"]] = counts.get(question["difficulty"], 0) + 1
    if counts != {"easy": 40, "medium": 40, "hard": 20}:
        errors.append(f"Unexpected quiz difficulty distribution: {counts}")
    if runtime_path.exists():
        runtime = read_json(runtime_path)
        if len(runtime.get("questions", [])) != 15:
            errors.append("Runtime quiz does not contain 15 questions.")
    else:
        errors.append("Runtime quiz is missing.")
    return errors


def validate_video_asset(topic_dir: Path, topic_record: Dict) -> List[str]:
    errors: List[str] = []
    rel = topic_record.get("video_path")
    if rel:
        path = topic_dir / rel
        if not path.exists() or path.stat().st_size <= 0:
            errors.append(f"Video path declared but file missing: {rel}")
    return errors


def validate_topic_output(topic_dir: Path, topic_record: Dict) -> Dict[str, List[str]]:
    return {
        "slide_errors": validate_slide_units(topic_record),
        "audio_errors": validate_audio_files(topic_dir, topic_record),
        "quiz_errors": validate_quiz_assets(topic_dir),
        "video_errors": validate_video_asset(topic_dir, topic_record),
    }
