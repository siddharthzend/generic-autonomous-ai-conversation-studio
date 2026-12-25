from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Optional


class TTSService:
    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self._engine = None
        if enabled:
            try:
                import pyttsx3

                self._engine = pyttsx3.init()
            except Exception:
                self._engine = None

    def synthesize(self, text: str, voice_hint: str = "") -> Optional[bytes]:
        if not self.enabled or self._engine is None or not text.strip():
            return None
        try:
            voices = self._engine.getProperty("voices")
            if voices:
                selected = None
                hint = voice_hint.lower()
                for voice in voices:
                    metadata = f"{getattr(voice, 'name', '')} {getattr(voice, 'id', '')}".lower()
                    if hint and hint in metadata:
                        selected = voice
                        break
                if selected is None:
                    selected = voices[0]
                self._engine.setProperty("voice", selected.id)
            path = Path(tempfile.mktemp(suffix=".wav"))
            self._engine.save_to_file(text, str(path))
            self._engine.runAndWait()
            if not path.exists():
                return None
            data = path.read_bytes()
            try:
                path.unlink()
            except OSError:
                pass
            return data
        except Exception:
            return None
