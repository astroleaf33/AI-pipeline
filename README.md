# Multimodal Document Pipeline

## Overview
This project converts PDF and DOCX documents into a local AI learning package: semantic topic breakdowns, paced Reveal.js presentations, slide-wise narration assets, question banks, runtime quizzes, and optional training videos. The pipeline is designed for local demonstrations and reproducible handoff: place files in `D:/MultimodalPipeline/input`, run one command, and inspect structured outputs in `D:/MultimodalPipeline/output`.

The workflow is:

`extract -> topics -> semantic parsing -> teaching flow -> scenes -> slides -> speech cleaning -> audio -> presentation -> quiz -> video -> index`

## Setup Instructions

### 1. Install Python
- Recommended version: Python `3.11+`
- Verify:

```bash
python --version
```

### 2. Install Node.js
- Install Node.js `18+`
- Verify:

```bash
node --version
npm --version
```

### 3. Install FFmpeg
- Install FFmpeg and add it to your `PATH`
- Verify:

```bash
ffmpeg -version
```

FFmpeg is required for advanced video export and some higher-quality audio conversion paths.

### 4. Copy the Project
- Ensure the project root is available at `D:/MultimodalPipeline`

### 5. Install Python Dependencies

```bash
cd D:/MultimodalPipeline
pip install -r requirements.txt
```

### 6. Install Node Dependencies

```bash
cd D:/MultimodalPipeline
npm install
```

If you want to install Puppeteer directly:

```bash
npm install puppeteer
```

## Directory Setup

### Input
- Put PDF or DOCX files into:

`D:/MultimodalPipeline/input`

### Output
- Generated content appears in:

`D:/MultimodalPipeline/output/<document_slug>/`

### Logs
- Run logs are written to:

`D:/MultimodalPipeline/logs/run_log.json`

## Running the Pipeline

Primary command:

```bash
cd D:/MultimodalPipeline
python run_pipeline.py
```

Optional single-file execution:

```bash
python run_pipeline.py --input D:/MultimodalPipeline/input/IAIS-ICPs-and-ComFrame-December-2024.pdf
```

Demo mode:

```bash
python run_pipeline.py --input D:/MultimodalPipeline/input/IAIS-ICPs-and-ComFrame-December-2024.pdf --demo
```

This processes one topic only and shows the full progress UI for live demonstrations.

## Testing

Run the full unit + integration + validation suite with:

```bash
python run_tests.py
```

## Output Explanation

Each topic directory contains:

- `script.txt`: long-form teaching content
- `narration.txt`: cleaned display-oriented narration layer
- `speech.txt`: speech-normalized narration for TTS
- `speech.ssml`: SSML-enhanced speech layer
- `audio.mp3`: generated scene audio
- `slide_<n>/content.txt`: paced slide content
- `slide_<n>/speech.txt`: slide-specific clean speech
- `slide_<n>/audio.mp3`: slide-specific narration
- `images_manifest.json`: image prompts and alignment metadata
- `presentation/topic_<topic>.html`: synced Reveal.js presentation
- `video/training_video.mp4`: optional viewport-only training video when FFmpeg and Puppeteer are available
- `quiz/question_bank.json`: 100 concept-based questions
- `quiz/quiz_runtime.json`: 15-question runtime quiz

The document root also contains:

- `pipeline_output.json`: structured manifest of topics, scenes, audio paths, and presentation paths
- `reveal_index.html`: clean index page linking to topic presentations

## Narration Design

The pipeline keeps two separate text layers:

- `display_text`: concise, readable slide content
- `speech_text`: natural narration text with formatting removed

Speech normalization removes markdown, bullets, raw structural labels, and abrupt formatting so the audio layer sounds like a real lecture rather than a parser reading symbols. Under the learning-system upgrade, each scene is also split into duration-aware slide units so the presentation can pace itself at roughly `30-60` seconds per slide.

## Semantic Teaching Flow

The pipeline now uses a semantic layer before writing teaching content:

- Concepts are extracted from the topic
- Relationships between concepts are inferred from co-occurrence and requirement language
- Intent is separated from raw wording
- Teaching flow is organized into intuition, why, how, application, and recap

This means the output is built as:

`document -> concepts -> explanation -> teaching flow`

instead of a literal surface summary.

## Quiz System

Every topic now includes a quiz package:

- `100` concept-based questions
- `40` easy
- `40` medium
- `20` hard

The runtime quiz generator samples:

- `7` easy
- `7` medium
- `1` hard

Questions are designed to test understanding, application, and reasoning rather than copy-paste recall.

## Training Video System

When local dependencies are installed, the video layer:

1. Opens the Reveal.js presentation in Puppeteer
2. Captures only the presentation viewport
3. Uses FFmpeg to stitch frame captures with slide audio
4. Writes `video/training_video.mp4`

If Node.js, Puppeteer, or FFmpeg are missing, the rest of the pipeline still completes successfully and logs continue to be written.

The audio engine priority is:

1. ElevenLabs, when `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` are configured
2. Coqui TTS, when installed locally
3. `pyttsx3`
4. `gTTS` as the final fallback

## Configuration

Core settings live in [config.py](D:/MultimodalPipeline/config.py) and include:

- `INPUT_DIR`
- `OUTPUT_DIR`
- `ENABLE_AUDIO`
- `ENABLE_VIDEO`
- `MODEL_SETTINGS`

## Logging and Error Handling

The pipeline continues processing remaining files if one document fails. Failures are written into `run_log.json` with a readable error summary and traceback.

Example log shape:

```json
{
  "status": "partial_success",
  "files_processed": 1,
  "files_failed": 0,
  "processed": [
    {
      "input": "D:/MultimodalPipeline/input/IAIS-ICPs-and-ComFrame-December-2024.pdf",
      "output": "D:/MultimodalPipeline/output/iais_icps_and_comframe_december_2024",
      "topics_generated": 2,
      "presentations_index": "reveal_index.html"
    }
  ],
  "errors": []
}
```

## Example Output Structure

```text
D:/MultimodalPipeline/
  input/
  output/
    iais_icps_and_comframe_december_2024/
      topic_topic_1/
        intro/
          scene_1/
            script.txt
            narration.txt
            speech.txt
            speech.ssml
            audio.mp3
            slide_1/
              content.txt
              speech.txt
              audio.mp3
            images/
        presentation/
          topic_topic_1.html
        video/
          training_video.mp4
        quiz/
          question_bank.json
          quiz_runtime.json
      pipeline_output.json
      reveal_index.html
  logs/
    run_log.json
  temp/
  scripts/
```

## How To Run This Project From Scratch

1. Install Python `3.11+`
2. Install Node.js `18+`
3. Install FFmpeg and add it to `PATH`
4. Open a terminal in `D:/MultimodalPipeline`
5. Run:

```bash
pip install -r requirements.txt
npm install
python run_pipeline.py
```

6. Place your source files in `D:/MultimodalPipeline/input`
7. Open the generated `reveal_index.html` or a topic HTML inside `D:/MultimodalPipeline/output`

### Expected Outputs
- Topic folders with section/scene assets
- `audio.mp3` per scene and per slide
- Reveal.js topic presentations
- Quiz banks and runtime quizzes
- Optional viewport-only training videos
- `pipeline_output.json`
- `logs/run_log.json`

### Troubleshooting Tips
- If audio is missing, verify network access for `gTTS` or configure ElevenLabs
- If video is missing, verify `ffmpeg` and `npm install`
- If PDFs extract poorly, install or update `PyMuPDF`
- If `pyttsx3` produces `.wav` but no `.mp3`, ensure FFmpeg is available
