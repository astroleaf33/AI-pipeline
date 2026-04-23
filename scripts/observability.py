import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn, TimeRemainingColumn


@dataclass
class StageEvent:
    stage: str
    status: str
    started_at: float
    ended_at: Optional[float] = None
    detail: str = ""
    metadata: Dict = field(default_factory=dict)

    @property
    def duration_seconds(self) -> float:
        end = self.ended_at if self.ended_at is not None else time.time()
        return round(end - self.started_at, 2)


class PipelineObserver:
    def __init__(self, enabled: bool = True) -> None:
        self.console = Console()
        self.enabled = enabled
        self.events: List[StageEvent] = []
        self.summary: Dict[str, int | str] = {
            "files_processed": 0,
            "topics_generated": 0,
            "total_slides": 0,
            "audio_files": 0,
            "videos_generated": 0,
            "quiz_topics": 0,
        }
        self._progress = Progress(
            SpinnerColumn(),
            TextColumn("[bold cyan]{task.description}"),
            BarColumn(bar_width=28),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeElapsedColumn(),
            TimeRemainingColumn(),
            console=self.console,
            transient=False,
            disable=not enabled,
        )
        self._task_id: Optional[int] = None
        self._current_file = ""
        self._current_topic = ""
        self._current_section = ""
        self._current_scene = ""
        self._current_slide = ""

    def start(self) -> None:
        if self.enabled:
            self._progress.start()
            self._task_id = self._progress.add_task("Initializing pipeline", total=100)

    def stop(self) -> None:
        if self.enabled:
            self._progress.stop()

    def print_header(self, title: str) -> None:
        if self.enabled:
            self.console.rule(f"[bold blue]{title}")

    def set_total(self, total: int) -> None:
        if self.enabled and self._task_id is not None:
            self._progress.update(self._task_id, total=max(1, total))

    def advance(self, amount: int = 1) -> None:
        if self.enabled and self._task_id is not None:
            self._progress.advance(self._task_id, amount)

    def update_status(
        self,
        stage: str,
        file: Optional[str] = None,
        topic: Optional[str] = None,
        section: Optional[str] = None,
        scene: Optional[str] = None,
        slide: Optional[str] = None,
    ) -> None:
        if file is not None:
            self._current_file = file
        if topic is not None:
            self._current_topic = topic
        if section is not None:
            self._current_section = section
        if scene is not None:
            self._current_scene = scene
        if slide is not None:
            self._current_slide = slide
        description = (
            f"[{stage}] File: {self._current_file or '-'} | Topic: {self._current_topic or '-'} | "
            f"Section: {self._current_section or '-'} | Scene: {self._current_scene or '-'} | Slide: {self._current_slide or '-'}"
        )
        if self.enabled and self._task_id is not None:
            self._progress.update(self._task_id, description=description)

    @contextmanager
    def stage(self, stage: str, detail: str = "", metadata: Optional[Dict] = None):
        event = StageEvent(stage=stage, status="running", started_at=time.time(), detail=detail, metadata=metadata or {})
        self.events.append(event)
        self.update_status(stage)
        try:
            yield
            event.status = "success"
        except Exception as exc:
            event.status = "failed"
            event.metadata["error"] = str(exc)
            raise
        finally:
            event.ended_at = time.time()

    def log(self, message: str, style: str = "white") -> None:
        if self.enabled:
            self.console.print(message, style=style)

    def add_summary(self, **kwargs: int) -> None:
        for key, value in kwargs.items():
            if key in self.summary and isinstance(self.summary[key], int):
                self.summary[key] = int(self.summary[key]) + int(value)

    def stage_report(self) -> List[Dict]:
        return [
            {
                "stage": event.stage,
                "status": event.status,
                "detail": event.detail,
                "duration_seconds": event.duration_seconds,
                "metadata": event.metadata,
            }
            for event in self.events
        ]

    def print_run_summary(self, video_success: bool, quiz_success: bool) -> None:
        if not self.enabled:
            return
        self.console.rule("[bold green]Run Summary")
        self.console.print(f"Files processed: {self.summary['files_processed']}", style="green")
        self.console.print(f"Topics generated: {self.summary['topics_generated']}", style="green")
        self.console.print(f"Total slides: {self.summary['total_slides']}", style="green")
        self.console.print(f"Audio files: {self.summary['audio_files']}", style="green")
        self.console.print(
            f"Videos: {'SUCCESS' if video_success else 'FAILED / SKIPPED'}",
            style="green" if video_success else "yellow",
        )
        self.console.print(
            f"Quiz: {'SUCCESS' if quiz_success else 'FAILED'}",
            style="green" if quiz_success else "yellow",
        )
