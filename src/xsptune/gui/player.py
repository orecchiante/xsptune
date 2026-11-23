"""Play a prompt tone before writing it, so the user can judge the level by ear.

Uses QtMultimedia when it is installed; otherwise a command-line player (``afplay`` on macOS,
``ffplay``/``mpg123``/``mpv``/``paplay`` elsewhere). If none exists the preview buttons are hidden.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QUrl

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
except ImportError:  # PySide6 without QtMultimedia
    QMediaPlayer = None

_PLAYERS = [("afplay", []), ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"]),
            ("mpg123", ["-q"]), ("mpv", ["--no-video", "--really-quiet"]), ("paplay", [])]


class TonePlayer(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.dir = Path(tempfile.mkdtemp(prefix="xsptune-preview-"))
        self.player = None
        self.command = None
        if QMediaPlayer is not None:
            self.player = QMediaPlayer(self)
            self.output = QAudioOutput(self)
            self.player.setAudioOutput(self.output)
        else:
            for name, args in _PLAYERS:
                if (sys.platform == "darwin") != (name == "afplay"):
                    continue
                path = shutil.which(name)
                if path:
                    self.command = (path, args)
                    break
        self.proc = QProcess(self)
        self.count = 0

    def available(self) -> bool:
        return self.player is not None or self.command is not None

    def play(self, mp3: bytes) -> None:
        self.count += 1
        path = self.dir / f"preview-{self.count}.mp3"       # new name: players may cache by path
        path.write_bytes(mp3)
        if self.player is not None:
            self.player.stop()
            self.player.setSource(QUrl.fromLocalFile(str(path)))
            self.player.play()
        elif self.command:
            self.proc.kill()
            self.proc.waitForFinished(500)
            self.proc.start(self.command[0], [*self.command[1], str(path)])

    def cleanup(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)
