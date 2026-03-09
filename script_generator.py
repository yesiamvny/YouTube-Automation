"""
script_generator.py - Video Script & Metadata Generator
Takes a video topic and generates a structured script with scenes,
along with video metadata (title, description, tags) in ONE single API call.
"""

import json
import time
from datetime import datetime
from pathlib import Path

from config import Config
from logger import Logger


class ScriptGenerator:
    """Generates structured video scripts and metadata from a topic."""

    def __init__(self, config: Config):
        self.config = config
        self.logger = Logger.get_logger("ScriptGenerator")
        self.output_dir = config.scripts_dir

    def generate(self, topic: str) -> dict:
        """
        Generate a video script and metadata from a topic.
        
        Args:
            topic: The video topic string.
        
        Returns:
            Dictionary with structured script and metadata.
        """
        self.logger.info("Generating script and metadata for topic: '%s'", topic)
        provider = self.config.ai_provider

        script = None
        if provider == "gemini":
            script = self._generate_with_gemini(topic)
        elif provider == "openai":
            script = self._generate_with_openai(topic)

        if not script:
            script = self._generate_fallback(topic)

        # Validate structure
        script = self._validate_script(script, topic)

        # Save script to file
        filepath = self._save_script(script)
        self.logger.info("Script saved to: %s", filepath)
        return script

    def _generate_with_gemini(self, topic: str) -> dict:
        """Generate script using Gemini API with retry logic."""
        try:
            import google.generativeai as genai
            from google.api_core.exceptions import ResourceExhausted
        except ImportError:
            self.logger.warning("google-generativeai is not installed. Using fallback.")
            return None
            
        api_key = self.config.gemini_api_key
        if not api_key or api_key == "your_gemini_api_key_here":
            self.logger.warning("Gemini API key not configured. Using fallback.")
            return None

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-1.5-flash")

        min_scenes = self.config.content.get("min_scenes", 4)
        max_scenes = self.config.content.get("max_scenes", 8)
        style = self.config.content.get("script_style", "informative and engaging")

        prompt = (
            f"Create a video script and metadata for a video about '{topic}'.\n"
            f"Style: {style}\n"
            f"Constraints: The total narration length MUST be between 900 and 1200 words.\n\n"
            f"Return a JSON object with this EXACT structure:\n"
            f"{{\n"
            f'  "title": "Optimized Catchy Title (max 100 chars)",\n'
            f'  "description": "Full YouTube-style description (with keywords, ~200 words)",\n'
            f'  "tags": ["tag1", "tag2", "tag3"],\n'
            f'  "intro": "Opening narration text",\n'
            f'  "scenes": [\n'
            f'    {{\n'
            f'      "scene_number": 1,\n'
            f'      "narration": "Narration text for this scene",\n'
            f'      "image_prompt": "Detailed image description for visual generation"\n'
            f'    }}\n'
            f'  ],\n'
            f'  "outro": "Closing narration with call to action"\n'
            f"}}\n\n"
            f"Include {min_scenes} to {max_scenes} scenes. Return ONLY valid JSON."
        )

        max_retries = 3
        for attempt in range(max_retries):
            try:
                response = model.generate_content(prompt)
                text = response.text.strip()

                if text.startswith("```"):
                    text = text.split("```")[1]
                    if text.startswith("json"):
                        text = text[4:]
                    text = text.strip()

                return json.loads(text)

            except ResourceExhausted as e:
                self.logger.warning("Gemini Rate Limit (429) hit. Attempt %d/%d.", attempt + 1, max_retries)
                if attempt < max_retries - 1:
                    time.sleep(10 * (attempt + 1))
                else:
                    self.logger.error("Gemini rate limit exceeded after %d retries.", max_retries)
                    return None
            except Exception as e:
                self.logger.error("Gemini script generation error: %s", e)
                return None
        return None

    def _generate_with_openai(self, topic: str) -> dict:
        """Generate script using OpenAI API."""
        try:
            from openai import OpenAI

            api_key = self.config.openai_api_key
            if not api_key or api_key == "your_openai_api_key_here":
                self.logger.warning("OpenAI API key not configured. Using fallback.")
                return None

            client = OpenAI(api_key=api_key)

            min_scenes = self.config.content.get("min_scenes", 4)
            max_scenes = self.config.content.get("max_scenes", 8)
            style = self.config.content.get("script_style", "informative and engaging")

            prompt = (
                f"Create a video script and metadata for '{topic}'. "
                f"Style: {style}. Length: ~1000 words narration. "
                f"Return JSON with fields: title (string), description (string), tags (array of strings), "
                f"intro (string), scenes (array of objects with scene_number, narration, image_prompt), "
                f"outro (string). Include {min_scenes}-{max_scenes} scenes."
            )

            max_retries = 3
            for attempt in range(max_retries):
                try:
                    response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[{"role": "user", "content": prompt}],
                        response_format={"type": "json_object"},
                        max_tokens=2500,
                    )

                    text = response.choices[0].message.content.strip()
                    return json.loads(text)
                except Exception as e:
                    if "429" in str(e):
                        self.logger.warning("OpenAI Rate Limit hit. Attempt %d/%d.", attempt + 1, max_retries)
                        if attempt < max_retries - 1:
                            time.sleep(10 * (attempt + 1))
                        else:
                            return None
                    else:
                        raise e
            return None

        except Exception as e:
            self.logger.error("OpenAI script generation error: %s", e)
            return None

    def _generate_fallback(self, topic: str) -> dict:
        """Fallback script generator with pre-built devotional template."""
        self.logger.info("Using simplified devotional fallback script generator.")
        title = f"Secret Facts About {topic} You Must Know"
        
        return {
            "title": title,
            "description": f"Dive completely into the fascinating world with this amazing summary of {topic}.",
            "tags": ["facts", "history", "devotion", "culture"],
            "intro": f"Welcome! Join us today as we explore the divine and incredible aspects of {topic}.",
            "scenes": [
                {
                    "scene_number": 1,
                    "narration": f"At the very beginning, {topic} has always been an integral part of history and devotion. The incredible story leaves a profound mark on everyone who comes to know it.",
                    "image_prompt": f"A beautiful artistic rendering related to {topic}, cinematic lighting, highly detailed"
                },
                {
                    "scene_number": 2,
                    "narration": f"But what exactly makes it so special? Deep diving into the legend reveals countless miracles and profound spiritual teachings associated with {topic}.",
                    "image_prompt": f"An inspiring visual associated with {topic}, golden hour, dramatic"
                },
                {
                    "scene_number": 3,
                    "narration": f"Today, millions continue to find peace and inspiration. The legacy of {topic} is celebrated everywhere, uniting people with shared devotion.",
                    "image_prompt": f"A cultural celebration of {topic}, vibrant colors, dynamic framing"
                }
            ],
            "outro": f"Thank you for watching! If this deep dive into {topic} inspired you, like, comment, and subscribe for more amazing content."
        }

    def _validate_script(self, script: dict, topic: str) -> dict:
        """Ensure the script has all required fields."""
        if "title" not in script:
            script["title"] = topic
        if "description" not in script:
            script["description"] = f"An interesting video about {topic}."
        if "tags" not in script:
            script["tags"] = ["video", topic.replace(" ", "")]
        if "intro" not in script or not script["intro"]:
            script["intro"] = f"Welcome! Today we explore {topic}."
        if "scenes" not in script or not script["scenes"]:
            self.logger.warning("Script missing scenes. Using fallback.")
            fallback = self._generate_fallback(topic)
            script["scenes"] = fallback["scenes"]
        if "outro" not in script or not script["outro"]:
            script["outro"] = "Thanks for watching! Like and subscribe for more."

        # Validate each scene
        for i, scene in enumerate(script["scenes"]):
            scene.setdefault("scene_number", i + 1)
            scene.setdefault("narration", f"Scene {i + 1} narration for {topic}.")
            scene.setdefault("image_prompt", f"Visual scene {i + 1} for {topic}, high quality")

        script["generated_at"] = datetime.now().isoformat()
        return script

    def _save_script(self, script: dict) -> Path:
        """Save script data to a JSON file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"script_{timestamp}.json"
        filepath = self.output_dir / filename

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(script, f, indent=4, ensure_ascii=False)

        return filepath
