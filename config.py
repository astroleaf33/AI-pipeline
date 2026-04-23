from pathlib import Path


BASE_DIR = Path("D:/MultimodalPipeline")
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"
TEMP_DIR = BASE_DIR / "temp"
SCRIPTS_DIR = BASE_DIR / "scripts"

ENABLE_AUDIO = True
ENABLE_VIDEO = True
ENABLE_IMAGES = True
ENABLE_QUIZ = True

MIN_TOPIC_WORDS = 7200
TARGET_WPM = 140
MIN_SCENE_WORDS = 520
MAX_SCENE_WORDS = 860
IMAGES_PER_SCENE = 3
MAX_SCENES_PER_TOPIC = 20
MIN_SCENES_PER_TOPIC = 10
TARGET_SLIDE_SECONDS = 42
MIN_SLIDE_SECONDS = 30
MAX_SLIDE_SECONDS = 60
MIN_SLIDE_WORDS = 70
MAX_SLIDE_WORDS = 130
QUIZ_BANK_COUNTS = {
    "easy": 40,
    "medium": 40,
    "hard": 20,
}
QUIZ_RUNTIME_COUNTS = {
    "easy": 7,
    "medium": 7,
    "hard": 1,
}

MODEL_SETTINGS = {
    "provider": "rule_based",
    "fallback_provider": "local",
    "speech_voice_priority": [
        "elevenlabs",
        "coqui",
        "pyttsx3",
        "gtts",
    ],
    "slide_theme": "white",
    "semantic_mode": "heuristic_explanatory",
}
