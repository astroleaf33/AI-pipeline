import os
import subprocess
import time
from pathlib import Path
from typing import List, Optional

from scripts.common import chunk_sentences, command_exists, compact_text


def split_speech_chunks(speech_text: str, sentences_per_chunk: int = 3) -> List[str]:
    sentences = chunk_sentences(speech_text)
    chunks: List[str] = []
    current: List[str] = []
    for sentence in sentences:
        current.append(sentence)
        if len(current) >= sentences_per_chunk:
            chunks.append(" ".join(current))
            current = []
    if current:
        chunks.append(" ".join(current))
    return chunks or [compact_text(speech_text)]


def synthesize_with_elevenlabs(text: str, output_path: Path) -> bool:
    api_key = os.getenv("ELEVENLABS_API_KEY")
    voice_id = os.getenv("ELEVENLABS_VOICE_ID")
    if not api_key or not voice_id:
        return False
    try:
        import requests

        response = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
            headers={"xi-api-key": api_key, "Content-Type": "application/json"},
            json={"text": text, "model_id": "eleven_multilingual_v2"},
            timeout=120,
        )
        if response.ok:
            output_path.write_bytes(response.content)
            return True
    except Exception:
        return False
    return False


def synthesize_with_coqui(text: str, output_path: Path) -> bool:
    try:
        from TTS.api import TTS

        wav_path = output_path.with_suffix(".wav")
        tts = TTS(model_name="tts_models/en/ljspeech/tacotron2-DDC", progress_bar=False, gpu=False)
        tts.tts_to_file(text=text, file_path=str(wav_path))
        if wav_path.exists() and command_exists("ffmpeg"):
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(wav_path), str(output_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            wav_path.unlink(missing_ok=True)
            return output_path.exists()
        return False
    except Exception:
        return False


def synthesize_with_pyttsx3(text: str, output_path: Path) -> bool:
    try:
        import pyttsx3

        wav_path = output_path.with_suffix(".wav")
        engine = pyttsx3.init()
        engine.setProperty("rate", 165)
        engine.save_to_file(text, str(wav_path))
        engine.runAndWait()
        if wav_path.exists() and command_exists("ffmpeg"):
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(wav_path), str(output_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            wav_path.unlink(missing_ok=True)
            return output_path.exists()
        return False
    except Exception:
        return False


def synthesize_with_gtts(text: str, output_path: Path) -> bool:
    try:
        from gtts import gTTS

        gTTS(text=text, lang="en", slow=False).save(str(output_path))
        return output_path.exists() and output_path.stat().st_size > 0
    except Exception:
        return False


def generate_scene_audio(speech_text: str, output_path: Path) -> Optional[Path]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    chunks = split_speech_chunks(speech_text)
    merged_text = " ".join(chunks)
    for _ in range(2):
        for engine in [
            synthesize_with_elevenlabs,
            synthesize_with_coqui,
            synthesize_with_pyttsx3,
            synthesize_with_gtts,
        ]:
            if engine(merged_text, output_path):
                return output_path
        time.sleep(0.3)
    return None


def audio_duration_seconds(audio_path: Optional[Path], fallback_text: str) -> float:
    if audio_path and audio_path.exists():
        try:
            from mutagen.mp3 import MP3

            return max(1.0, float(MP3(str(audio_path)).info.length))
        except Exception:
            pass
    words = max(1, len(fallback_text.split()))
    return max(3.0, round(words / 2.5, 1))
