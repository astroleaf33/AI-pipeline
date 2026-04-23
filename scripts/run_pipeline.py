import argparse
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Optional

from config import (
    ENABLE_AUDIO,
    ENABLE_QUIZ,
    ENABLE_VIDEO,
    INPUT_DIR,
    LOGS_DIR,
    MAX_SCENES_PER_TOPIC,
    MIN_SCENES_PER_TOPIC,
    OUTPUT_DIR,
)
from scripts.audio_generator import audio_duration_seconds, generate_scene_audio
from scripts.common import derive_scene_title, ensure_dirs, extract_keywords, fallback_topic_title, humanize_topic_title, slugify, write_json
from scripts.content_generator import (
    build_display_text,
    build_images_for_scene,
    build_scene_script,
    build_ssml,
    ensure_minimum_topic_length,
    generate_slide_units,
    normalize_speech_text,
    scene_word_target,
)
from scripts.extractor import read_source_text
from scripts.healthcheck import run_health_checks
from scripts.index_builder import generate_presentations_index
from scripts.observability import PipelineObserver
from scripts.presentation_generator import generate_topic_presentation
from scripts.quiz_generator import write_topic_quiz_assets
from scripts.semantic_parser import build_semantic_map
from scripts.topic_detector import detect_topic_type, distribute_scene_counts, estimate_scene_count, get_sections, split_topics
from scripts.validators import validate_topic_output
from scripts.video_generator import generate_training_video


def discover_inputs(input_dir: Path) -> List[Path]:
    return [file for file in sorted(list(input_dir.glob("*.pdf")) + list(input_dir.glob("*.docx"))) if file.is_file()]


def _generate_audio_with_retry(text: str, output_path: Path) -> Optional[Path]:
    return generate_scene_audio(text, output_path) if ENABLE_AUDIO else None


def _generate_topic_audio(topic_record: Dict, topic_dir: Path, observer: PipelineObserver) -> tuple[List[str], List[str]]:
    audio_paths: List[str] = []
    slide_audio_paths: List[str] = []
    tasks = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        for section in topic_record["sections"]:
            for scene in section["scenes"]:
                scene_dir = topic_dir / section["section_name"] / scene["scene_id"]
                tasks.append(
                    (
                        "scene",
                        section["section_name"],
                        scene["scene_id"],
                        None,
                        scene,
                        executor.submit(_generate_audio_with_retry, scene["speech_text"], scene_dir / "audio.mp3"),
                    )
                )
                for slide in scene.get("slides", []):
                    slide_dir = scene_dir / slide["slide_id"]
                    slide_dir.mkdir(parents=True, exist_ok=True)
                    (slide_dir / "content.txt").write_text(slide["content_text"], encoding="utf-8")
                    (slide_dir / "speech.txt").write_text(slide["speech_text"], encoding="utf-8")
                    tasks.append(
                        (
                            "slide",
                            section["section_name"],
                            scene["scene_id"],
                            slide["slide_id"],
                            slide,
                            executor.submit(_generate_audio_with_retry, slide["speech_text"], slide_dir / "audio.mp3"),
                        )
                    )
        for asset_type, section_name, scene_id, slide_id, payload, future in tasks:
            observer.update_status(
                "Generating audio",
                section=section_name,
                scene=scene_id,
                slide=slide_id or "-",
            )
            audio_file = future.result()
            rel = (
                str(audio_file.relative_to(topic_dir)).replace("\\", "/")
                if audio_file and audio_file.exists()
                else ""
            )
            if asset_type == "scene":
                payload["audio_path"] = rel
                payload["audio_duration_seconds"] = audio_duration_seconds(audio_file, payload["speech_text"])
                if rel:
                    audio_paths.append(rel)
            else:
                payload["audio_path"] = rel
                payload["audio_duration_seconds"] = audio_duration_seconds(audio_file, payload["speech_text"])
                if rel:
                    slide_audio_paths.append(rel)
            observer.advance(1)
            observer.add_summary(audio_files=1 if rel else 0)
    return audio_paths, slide_audio_paths


def _build_topic_record(topic: Dict, index: int, observer: PipelineObserver) -> Dict:
    topic_content = topic.get("content", "")
    keywords = extract_keywords(topic_content)
    raw_topic_title = topic.get("title") or f"topic_{index}"
    topic_title = fallback_topic_title(keywords, raw_topic_title) if raw_topic_title.lower().startswith("topic_") else raw_topic_title
    topic_name = slugify(topic_title)
    topic_type = detect_topic_type(topic_content)
    semantic_map = build_semantic_map(topic_title, topic_content, keywords)
    sections = get_sections(topic_type)
    total_scenes = estimate_scene_count(len(topic_content.split()), MIN_SCENES_PER_TOPIC, MAX_SCENES_PER_TOPIC)
    words_target = scene_word_target(total_scenes)
    scene_counts = distribute_scene_counts(sections, total_scenes)

    section_records: List[Dict] = []
    for section_name in sections:
        scenes: List[Dict] = []
        for local_scene_idx in range(1, scene_counts.get(section_name, 1) + 1):
            scene_id = f"scene_{local_scene_idx}"
            scene_title = derive_scene_title(topic_title, section_name, local_scene_idx, keywords)
            observer.update_status("Generating slides", topic=humanize_topic_title(topic_title), section=section_name, scene=scene_id)
            script = build_scene_script(topic_title, semantic_map, section_name, local_scene_idx, words_target, keywords)
            display_text = build_display_text(script)
            narration = display_text
            speech_text = normalize_speech_text(narration)
            ssml = build_ssml(speech_text)
            images = build_images_for_scene(topic_title, section_name, scene_id, narration)
            slides = generate_slide_units(scene_title=scene_title, display_text=display_text, speech_text=speech_text)
            scenes.append(
                {
                    "scene_id": scene_id,
                    "scene_title": scene_title,
                    "estimated_duration_minutes": 0,
                    "script": script,
                    "display_text": display_text,
                    "narration": narration,
                    "speech_text": speech_text,
                    "ssml": ssml,
                    "images": images,
                    "slides": slides,
                }
            )
            observer.advance(1)
        section_records.append({"section_name": section_name, "scenes": scenes})

    topic_record = {
        "topic_name": topic_name,
        "topic_title": humanize_topic_title(topic_title),
        "topic_type": topic_type,
        "total_estimated_duration_minutes": 0,
        "semantic_map": semantic_map,
        "sections": section_records,
    }
    ensure_minimum_topic_length(topic_record)
    topic_record["slide_count"] = sum(len(scene.get("slides", [])) for section in section_records for scene in section["scenes"])
    return topic_record


def process_document(input_path: Path, output_root: Path, observer: PipelineObserver, max_topics: int | None = None) -> Dict:
    observer.update_status("Extracting document", file=input_path.name, topic="-", section="-", scene="-", slide="-")
    with observer.stage("Extracting document", detail=input_path.name):
        text = read_source_text(input_path)
    topics = split_topics(text)
    if max_topics is not None:
        topics = topics[:max_topics]
    output_root.mkdir(parents=True, exist_ok=True)
    all_topics: List[Dict] = []
    topic_errors: List[Dict] = []

    estimated_units = 5 + len(topics) * 8
    observer.set_total(estimated_units)

    for index, topic in enumerate(topics, start=1):
        topic_label = topic.get("title") or f"topic_{index}"
        try:
            with observer.stage("Semantic parsing", detail=topic_label, metadata={"topic_index": index}):
                topic_record = _build_topic_record(topic, index, observer)
            observer.update_status("Writing topic assets", topic=topic_record["topic_title"], section="-", scene="-", slide="-")
            topic_dir = output_root / f"topic_{topic_record['topic_name']}"
            topic_dir.mkdir(parents=True, exist_ok=True)
            (topic_dir / "semantic_map.json").write_text(__import__("json").dumps(topic_record["semantic_map"], indent=2), encoding="utf-8")

            for section in topic_record["sections"]:
                section_dir = topic_dir / section["section_name"]
                section_dir.mkdir(parents=True, exist_ok=True)
                for scene in section["scenes"]:
                    scene_dir = section_dir / scene["scene_id"]
                    scene_dir.mkdir(parents=True, exist_ok=True)
                    (scene_dir / "script.txt").write_text(scene["script"], encoding="utf-8")
                    (scene_dir / "narration.txt").write_text(scene["narration"], encoding="utf-8")
                    (scene_dir / "speech.txt").write_text(scene["speech_text"], encoding="utf-8")
                    (scene_dir / "speech.ssml").write_text(scene["ssml"], encoding="utf-8")
                    write_json(scene_dir / "images_manifest.json", {"images": scene["images"]})

            with observer.stage("Generating audio", detail=topic_record["topic_title"]):
                audio_paths, slide_audio_paths = _generate_topic_audio(topic_record, topic_dir, observer)

            observer.update_status("Building presentation", topic=topic_record["topic_title"], section="-", scene="-", slide="-")
            with observer.stage("Building presentation", detail=topic_record["topic_title"]):
                presentation_file = generate_topic_presentation(topic_record, topic_dir)

            quiz_paths = {}
            if ENABLE_QUIZ:
                observer.update_status("Generating quiz", topic=topic_record["topic_title"])
                with observer.stage("Generating quiz", detail=topic_record["topic_title"]):
                    quiz_paths = write_topic_quiz_assets(topic_record, topic_dir)
                    observer.add_summary(quiz_topics=1)

            observer.update_status("Recording video", topic=topic_record["topic_title"])
            with observer.stage("Recording video", detail=topic_record["topic_title"]):
                video_path = generate_training_video(topic_record, topic_dir, presentation_file, ENABLE_VIDEO)

            validation = validate_topic_output(topic_dir, topic_record)
            topic_record["presentation_file_path"] = str(presentation_file.relative_to(output_root)).replace("\\", "/")
            topic_record["audio_paths"] = audio_paths
            topic_record["slide_audio_paths"] = slide_audio_paths
            topic_record["quiz_paths"] = quiz_paths
            topic_record["video_path"] = video_path
            topic_record["validation"] = validation
            if video_path:
                observer.add_summary(videos_generated=1)
            observer.add_summary(topics_generated=1, total_slides=topic_record["slide_count"])
            observer.advance(2)
            all_topics.append(topic_record)
        except Exception as exc:
            topic_errors.append(
                {
                    "topic": topic_label,
                    "error": str(exc),
                    "traceback": traceback.format_exc(),
                }
            )
            observer.log(f"[WARN] Topic failed but pipeline continued: {topic_label} -> {exc}", style="yellow")

    manifest = {
        "source_document": str(input_path),
        "topics": all_topics,
        "topic_errors": topic_errors,
    }
    manifest["presentations_index_file_path"] = str(generate_presentations_index(manifest, output_root).relative_to(output_root)).replace("\\", "/")
    write_json(output_root / "pipeline_output.json", manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the multimodal document pipeline.")
    parser.add_argument("--input", default="", help="Optional single input file")
    parser.add_argument("--input-dir", default=str(INPUT_DIR), help="Directory to scan when --input is omitted")
    parser.add_argument("--output-dir", default=str(OUTPUT_DIR), help="Output directory root")
    parser.add_argument("--max-topics", type=int, default=None, help="Optional limit for verification runs")
    parser.add_argument("--demo", action="store_true", help="Process a single file and one topic with full progress output")
    args = parser.parse_args()

    ensure_dirs([INPUT_DIR, OUTPUT_DIR, LOGS_DIR])
    observer = PipelineObserver(enabled=True)
    observer.start()
    observer.print_header("AI Learning Pipeline")

    health = run_health_checks()
    for warning in health["warnings"]:
        observer.log(f"[WARN] {warning}", style="yellow")
    if health["missing_python"]:
        observer.log(f"[FAIL] Missing Python dependencies: {', '.join(health['missing_python'])}", style="red")
    else:
        observer.log("[OK] Python dependency health check passed", style="green")
    if health["missing_system"]:
        observer.log(f"[WARN] Missing system dependencies: {', '.join(health['missing_system'])}", style="yellow")
    else:
        observer.log("[OK] System dependency health check passed", style="green")

    output_root = Path(args.output_dir)
    processed = []
    failures = []

    documents = [Path(args.input)] if args.input else discover_inputs(Path(args.input_dir))
    if args.demo and documents:
        documents = documents[:1]
        args.max_topics = 1

    for document in documents:
        if not document.exists():
            failures.append({"input": str(document), "error": "Input file not found"})
            observer.log(f"[FAIL] Input file not found: {document}", style="red")
            continue
        try:
            doc_output = output_root / slugify(document.stem)
            manifest = process_document(document, doc_output, observer, max_topics=args.max_topics)
            topic_durations = [
                {
                    "topic_name": topic.get("topic_name", ""),
                    "topic_title": topic.get("topic_title", ""),
                    "duration_minutes": topic.get("total_estimated_duration_minutes", 0),
                    "slide_count": topic.get("slide_count", 0),
                    "validation": topic.get("validation", {}),
                }
                for topic in manifest.get("topics", [])
            ]
            processed.append(
                {
                    "input": str(document),
                    "output": str(doc_output),
                    "topics_generated": len(manifest.get("topics", [])),
                    "total_estimated_duration_minutes": sum(
                        topic.get("total_estimated_duration_minutes", 0)
                        for topic in manifest.get("topics", [])
                    ),
                    "total_slides": sum(topic.get("slide_count", 0) for topic in manifest.get("topics", [])),
                    "topic_durations": topic_durations,
                    "presentations_index": manifest.get("presentations_index_file_path", ""),
                    "topic_errors": manifest.get("topic_errors", []),
                    "stages": observer.stage_report(),
                }
            )
            observer.add_summary(files_processed=1)
        except Exception as exc:
            failures.append(
                {
                    "input": str(document),
                    "error": str(exc),
                    "traceback": traceback.format_exc(),
                }
            )
            observer.log(f"[FAIL] File failed: {document.name} -> {exc}", style="red")

    log_payload = {
        "status": "success" if not failures else ("partial_success" if processed else "failed"),
        "files_processed": len(processed),
        "files_failed": len(failures),
        "processed": processed,
        "errors": failures,
        "healthcheck": health,
        "summary": observer.summary,
        "stage_report": observer.stage_report(),
    }
    write_json(LOGS_DIR / "run_log.json", log_payload)
    observer.print_run_summary(
        video_success=observer.summary["videos_generated"] > 0,
        quiz_success=observer.summary["quiz_topics"] > 0,
    )
    observer.stop()
    print(log_payload)


if __name__ == "__main__":
    main()
