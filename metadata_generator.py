"""
metadata_generator.py - Video Metadata Generator
Extracts SEO-optimized title, description, and tags from the generated script.
No longer makes API calls (handled by script_generator.py).
"""

import json
from datetime import datetime
from pathlib import Path

from config import Config
from logger import Logger


class MetadataGenerator:
    """Extracts metadata (title, description, tags) from a video script."""

    def __init__(self, config: Config):
        self.config = config
        self.logger = Logger.get_logger("MetadataGenerator")

    def generate(self, script: dict) -> dict:
        """
        Extract metadata from the video script dict.
        
        Args:
            script: Script dictionary with title, description, tags.
        
        Returns:
            Dictionary with 'title', 'description', 'tags'.
        """
        title = script.get("title", "Untitled Video")
        self.logger.info("Extracting metadata for: '%s'", title)

        metadata = {
            "title": title,
            "description": script.get("description", f"A great video about {title}."),
            "tags": script.get("tags", [title.replace(" ", "")]),
        }

        # Validate and enrich metadata
        metadata = self._validate_metadata(metadata, script)

        # Save metadata
        filepath = self._save_metadata(metadata)
        self.logger.info("Metadata saved to: %s", filepath)

        return metadata

    def _validate_metadata(self, metadata: dict, script: dict) -> dict:
        """Validate the metadata."""
        # Ensure title exists and respect platform limits
        if not metadata.get("title"):
            metadata["title"] = script.get("title", "Untitled")
        metadata["title"] = metadata["title"][:255]

        # Ensure description exists
        if not metadata.get("description"):
            metadata["description"] = f"Video about {metadata['title']}."

        # Ensure tags exist
        if not metadata.get("tags"):
            metadata["tags"] = [metadata["title"].lower()]
        elif isinstance(metadata["tags"], list):
            metadata["tags"] = metadata["tags"][:30]

        metadata["generated_at"] = datetime.now().isoformat()

        return metadata

    def _save_metadata(self, metadata: dict) -> Path:
        """Save metadata to config directory."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"metadata_{timestamp}.json"
        filepath = self.config.get_path("config") / filename

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=4, ensure_ascii=False)

        return filepath
