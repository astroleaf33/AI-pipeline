from pathlib import Path
from typing import Dict, Tuple

from scripts.common import compact_text


def stage_presentation_images(topic_record: Dict, topic_dir: Path, presentation_dir: Path) -> Dict[Tuple[str, str, str], str]:
    images_dir = presentation_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    mapping: Dict[Tuple[str, str, str], str] = {}
    staged_index = 1
    for section in topic_record["sections"]:
        for scene in section["scenes"]:
            for image in scene["images"]:
                source = topic_dir / section["section_name"] / scene["scene_id"] / "images" / f"{image['image_id']}.png"
                if source.exists() and source.stat().st_size > 512:
                    staged_name = f"image_{staged_index}.png"
                    target = images_dir / staged_name
                    target.write_bytes(source.read_bytes())
                    mapping[(section["section_name"], scene["scene_id"], image["image_id"])] = f"images/{staged_name}"
                    staged_index += 1
    return mapping


def valid_image_block(scene: Dict, section_name: str, image_map: Dict[Tuple[str, str, str], str]) -> str:
    cards = []
    for image in scene["images"]:
        rel = image_map.get((section_name, scene["scene_id"], image["image_id"]))
        if not rel:
            continue
        cards.append(
            "\n".join(
                [
                    "<div class=\"image-card\">",
                    f"<img src=\"{rel}\" alt=\"{image['image_description']}\" />",
                    f"<p><strong>{image['purpose'].title()}</strong></p>",
                    f"<p><em>Anchor:</em> {compact_text(image['narration_anchor'])}</p>",
                    "</div>",
                ]
            )
        )
    if not cards:
        return ""
    return "<div class=\"image-grid\">" + "\n".join(cards) + "</div>"
