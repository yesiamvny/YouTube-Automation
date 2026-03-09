"""
voice_generator.py - Text-to-Speech Engine
Uses Edge-TTS to convert script narrations into audio files.
Generates per-scene audio and merges into a single narration track.
"""

import asyncio
import os
from pathlib import Path

from config import Config
from logger import Logger


class VoiceGenerator:
    """Converts script narrations to speech using Edge-TTS."""

    def __init__(self, config: Config):
        """
        Initialize the VoiceGenerator.
        
        Args:
            config: Config object with TTS settings.
        """
        self.config = config
        self.logger = Logger.get_logger("VoiceGenerator")
        self.output_dir = config.audio_dir
        self.temp_dir = config.temp_dir

        # TTS settings from config
        tts_config = config.tts
        self.voice = tts_config.get("voice", "en-US-ChristopherNeural")
        self.rate = tts_config.get("rate", "+0%")
        self.volume = tts_config.get("volume", "+0%")
        self.pitch = tts_config.get("pitch", "+0Hz")

    def generate(self, script: dict) -> dict:
        """
        Generate audio from a script.
        
        Args:
            script: Script dictionary with 'intro', 'scenes', and 'outro'.
        
        Returns:
            Dictionary with paths to generated audio files:
            {
                'scene_audios': [list of per-scene MP3 paths],
                'full_audio': path to merged full narration MP3,
            }
        """
        self.logger.info("Starting voice generation for: '%s'", script.get("title", ""))

        # Build list of text segments to convert
        segments = self._extract_segments(script)
        self.logger.info("Found %d narration segments.", len(segments))

        # Run async TTS generation
        scene_audios = asyncio.run(self._generate_all_segments(segments))

        # Merge all audio files into one
        full_audio_path = self._merge_audio_files(scene_audios, script.get("title", "output"))

        result = {
            "scene_audios": scene_audios,
            "full_audio": str(full_audio_path),
        }

        self.logger.info("Voice generation complete. Full audio: %s", full_audio_path)
        return result

    def _extract_segments(self, script: dict) -> list:
        """Extract ordered narration segments from the script."""
        segments = []

        # Intro
        intro = script.get("intro", "")
        if intro:
            segments.append({"type": "intro", "text": intro, "index": 0})

        # Scenes
        for scene in script.get("scenes", []):
            narration = scene.get("narration", "")
            if narration:
                segments.append({
                    "type": "scene",
                    "text": narration,
                    "index": scene.get("scene_number", len(segments)),
                })

        # Outro
        outro = script.get("outro", "")
        if outro:
            segments.append({"type": "outro", "text": outro, "index": len(segments)})

        return segments

    async def _generate_all_segments(self, segments: list) -> list:
        """Generate TTS audio for all segments concurrently."""
        try:
            import edge_tts
        except ImportError:
            self.logger.warning("edge-tts is not installed. Using silent audio placeholders.")
            return [None] * len(segments)

        audio_paths = []

        for segment in segments:
            seg_type = segment["type"]
            index = segment["index"]
            text = segment["text"]

            filename = f"{seg_type}_{index:03d}.mp3"
            filepath = self.temp_dir / filename

            self.logger.debug("Generating TTS for %s (index %d)...", seg_type, index)

            try:
                communicate = edge_tts.Communicate(
                    text=text,
                    voice=self.voice,
                    rate=self.rate,
                    volume=self.volume,
                    pitch=self.pitch,
                )
                await communicate.save(str(filepath))
                audio_paths.append(str(filepath))
                self.logger.debug("Saved: %s", filepath)

            except Exception as e:
                self.logger.error("TTS error for %s_%d: %s", seg_type, index, e)
                # Create a silent placeholder if TTS fails
                audio_paths.append(None)

        return audio_paths

    def _merge_audio_files(self, audio_paths: list, title: str) -> Path:
        """
        Merge multiple MP3 files into a single audio file.
        Uses simple binary concatenation for MP3 files.
        For production, consider using pydub or ffmpeg for proper merging.
        """
        from datetime import datetime

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = "".join(c if c.isalnum() or c in " _-" else "_" for c in title)[:50]
        output_filename = f"narration_{safe_title}_{timestamp}.mp3"
        output_path = self.output_dir / output_filename

        if not audio_paths:
            self.logger.warning("No audio files to merge.")
            # Create an empty file as placeholder
            output_path.touch()
            return output_path

        try:
            # Simple binary concatenation for MP3 files
            with open(output_path, "wb") as outfile:
                for audio_path in audio_paths:
                    if audio_path and os.path.exists(audio_path):
                        with open(audio_path, "rb") as infile:
                            outfile.write(infile.read())

            self.logger.info("Merged %d audio files into: %s", len(audio_paths), output_path)

        except Exception as e:
            self.logger.error("Audio merge error: %s", e)
            output_path.touch()

        return output_path

    def cleanup_temp_files(self):
        """Remove temporary per-scene audio files."""
        for f in self.temp_dir.glob("*.mp3"):
            try:
                f.unlink()
            except Exception as e:
                self.logger.warning("Could not delete temp file %s: %s", f, e)
