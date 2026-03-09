"""
idea_generator.py - Content Idea Generator
Uses Gemini (primary) or OpenAI (fallback) to generate YouTube video topic ideas.
Saves each idea as a JSON file in the /ideas directory.
"""

import json
from datetime import datetime
from pathlib import Path

from config import Config
from logger import Logger


class IdeaGenerator:
    """Generates YouTube video ideas using AI (Gemini or OpenAI)."""

    def __init__(self, config: Config):
        """
        Initialize the IdeaGenerator.
        
        Args:
            config: Config object with API keys and content settings.
        """
        self.config = config
        self.logger = Logger.get_logger("IdeaGenerator")
        self.output_dir = config.ideas_dir

    def generate(self, topic: str = None, count: int = 1) -> dict:
        """
        Generate a video idea based on a topic.
        
        Args:
            topic: Optional topic. Defaults to config default_topic.
            count: Number of ideas to generate (uses first one as primary).
        
        Returns:
            Dictionary with the generated idea details.
        """
        topic = topic or self.config.content.get("default_topic", "Technology")
        self.logger.info("Generating idea for topic: '%s'", topic)

        provider = self.config.ai_provider

        if provider == "gemini":
            idea = self._generate_with_gemini(topic)
        elif provider == "openai":
            idea = self._generate_with_openai(topic)
        else:
            self.logger.warning("Unknown provider '%s'. Using fallback.", provider)
            idea = self._generate_fallback(topic)

        # Save idea to file
        idea_data = {
            "topic": topic,
            "title": idea.get("title", f"Amazing Facts About {topic}"),
            "description": idea.get("description", f"An engaging video about {topic}."),
            "target_audience": self.config.content.get("target_audience", "general"),
            "style": self.config.content.get("script_style", "informative"),
            "generated_at": datetime.now().isoformat(),
            "provider": provider,
        }

        filepath = self._save_idea(idea_data)
        self.logger.info("Idea saved to: %s", filepath)
        return idea_data

    def _generate_with_gemini(self, topic: str) -> dict:
        """Generate idea using Google Gemini API."""
        try:
            import google.generativeai as genai

            api_key = self.config.gemini_api_key
            if not api_key or api_key == "your_gemini_api_key_here":
                self.logger.warning("Gemini API key not configured. Using fallback.")
                return self._generate_fallback(topic)

            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")

            prompt = (
                f"Generate a compelling YouTube video idea about '{topic}'. "
                f"Return a JSON object with 'title' and 'description' fields. "
                f"The title should be catchy and SEO-friendly. "
                f"The description should be 2-3 sentences explaining the video concept. "
                f"Return ONLY the JSON, no extra text."
            )

            response = model.generate_content(prompt)
            text = response.text.strip()

            # Parse JSON from response (handle markdown code blocks)
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
                text = text.strip()

            return json.loads(text)

        except Exception as e:
            self.logger.error("Gemini API error: %s. Using fallback.", e)
            return self._generate_fallback(topic)

    def _generate_with_openai(self, topic: str) -> dict:
        """Generate idea using OpenAI API."""
        try:
            from openai import OpenAI

            api_key = self.config.openai_api_key
            if not api_key or api_key == "your_openai_api_key_here":
                self.logger.warning("OpenAI API key not configured. Using fallback.")
                return self._generate_fallback(topic)

            client = OpenAI(api_key=api_key)

            prompt = (
                f"Generate a compelling YouTube video idea about '{topic}'. "
                f"Return a JSON object with 'title' and 'description' fields. "
                f"The title should be catchy and SEO-friendly."
            )

            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                max_tokens=300,
            )

            text = response.choices[0].message.content.strip()
            return json.loads(text)

        except Exception as e:
            self.logger.error("OpenAI API error: %s. Using fallback.", e)
            return self._generate_fallback(topic)

    def _generate_fallback(self, topic: str) -> dict:
        """Fallback idea generator when no API is available."""
        self.logger.info("Using fallback idea generator.")
        return {
            "title": f"Top 10 Amazing Facts About {topic} You Need to Know",
            "description": (
                f"Discover the most fascinating and surprising facts about {topic}. "
                f"This video explores the incredible world of {topic} with stunning "
                f"visuals and expert insights that will change how you see the world."
            ),
        }

    def _save_idea(self, idea_data: dict) -> Path:
        """Save idea data to a JSON file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"idea_{timestamp}.json"
        filepath = self.output_dir / filename

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(idea_data, f, indent=4, ensure_ascii=False)

        return filepath
