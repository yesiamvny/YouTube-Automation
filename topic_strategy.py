"""
topic_strategy.py - Devotional Topic Auto-Generation Strategy
Automatically picks a video topic when the user doesn't provide one.

STRATEGY BREAKDOWN (daily topic selection):
    40% — Trending devotional remake style (viral bhakti themes)
    30% — Upcoming Hindu festival content (nearest festival within ~30 days)
    30% — Evergreen deity content (popular gods, emotional bhakti angles)

HOW IT WORKS:
    1. The system checks today's date against a Hindu festival calendar.
    2. A weighted random choice picks one of the three categories.
    3. If 'festival' is chosen but no festival is nearby, it falls back to 'evergreen'.
    4. The chosen category and topic are logged for analytics.
"""

import random
from datetime import datetime, timedelta
from logger import Logger


# ---------------------------------------------------------------------------
# Hindu Festival Calendar (month, day, name, topic_angle)
# Covers major festivals. Add more as needed.
# ---------------------------------------------------------------------------
HINDU_FESTIVALS = [
    (1, 14, "Makar Sankranti", "Makar Sankranti Ki Mahima"),
    (1, 15, "Pongal", "Pongal Ka Parv Aur Surya Dev Ki Kripa"),
    (1, 26, "Basant Panchami", "Maa Saraswati Ki Vandana"),
    (2, 19, "Shivratri", "Maha Shivratri Ki Shakti"),
    (2, 26, "Holika Dahan", "Holika Dahan Aur Bhakt Prahlad Ki Katha"),
    (3, 14, "Holi", "Holi Ka Rang Aur Radha Krishna Ki Prem Leela"),
    (3, 30, "Ugadi", "Ugadi Parv Ki Mahima"),
    (4, 6, "Gudi Padwa", "Gudi Padwa Aur Nav Samvatsar"),
    (4, 10, "Ram Navami", "Shri Ram Ki Jai — Ram Navami Special"),
    (4, 14, "Baisakhi", "Baisakhi Ka Tyohar"),
    (4, 17, "Hanuman Jayanti", "Hanuman Ji Ki Mahima"),
    (5, 12, "Akshaya Tritiya", "Akshaya Tritiya Ka Mahatva"),
    (5, 23, "Buddha Purnima", "Buddha Purnima Ki Shiksha"),
    (6, 19, "Jagannath Rath Yatra", "Jagannath Rath Yatra Ki Divya Katha"),
    (7, 17, "Guru Purnima", "Guru Purnima — Guru Ki Mahima"),
    (7, 29, "Hariyali Teej", "Hariyali Teej Aur Maa Parvati Ki Tapasya"),
    (8, 9, "Nag Panchami", "Nag Panchami Aur Shesh Naag Ki Katha"),
    (8, 16, "Raksha Bandhan", "Raksha Bandhan Ka Pyaar"),
    (8, 22, "Krishna Janmashtami", "Shri Krishna Janmashtami Special"),
    (8, 26, "Ganesh Chaturthi", "Ganpati Bappa Morya — Ganesh Chaturthi"),
    (9, 6, "Onam", "Onam Aur Raja Bali Ki Katha"),
    (9, 15, "Vishwakarma Puja", "Vishwakarma Puja Ka Mahatva"),
    (10, 2, "Navratri Start", "Navratri Ki Shakti — Maa Durga Ki Mahima"),
    (10, 10, "Dussehra", "Dussehra — Ravan Vadh Aur Dharma Ki Vijay"),
    (10, 12, "Karva Chauth", "Karva Chauth Ka Vrat Aur Prem"),
    (10, 29, "Diwali", "Deepawali Ki Mahima — Lakshmi Puja Special"),
    (10, 30, "Govardhan Puja", "Govardhan Puja Aur Krishna Ki Leela"),
    (11, 1, "Bhai Dooj", "Bhai Dooj Ka Tyohar"),
    (11, 7, "Chhath Puja", "Chhath Maiya Ki Vandana"),
    (11, 15, "Dev Deepawali", "Dev Deepawali — Kashi Ki Divya Raat"),
    (12, 25, "Tulsi Vivah", "Tulsi Vivah Aur Bhakti Ki Kahani"),
]

# ---------------------------------------------------------------------------
# Trending Devotional Topics (viral-style, high engagement)
# ---------------------------------------------------------------------------
TRENDING_TOPICS = [
    "Hanuman Chalisa Ka Chamatkar — Asli Ghatna",
    "Shiv Tandav Ka Rahasya Jo Koi Nahi Jaanta",
    "Krishna Ki 16 Kalayein — Divya Shaktiyan",
    "Maa Durga Ne Kaise Bachaya Apne Bhakt Ko",
    "Shri Ram Ke 14 Saal Vanvas Ki Ansuhi Kahani",
    "Mahabharata Ka Wo Raaz Jo Kitabon Mein Nahi Milega",
    "Karna Ki Daanveer Katha — Aankhein Nam Ho Jayengi",
    "Hanuman Ji Ne Seena Cheera Toh Kya Dikha — Sacchi Ghatna",
    "Maa Kali Ka Rudra Roop — Rakte Beej Vadh Ki Katha",
    "Bhagavad Gita Ka Wo Shlok Jo Zindagi Badal De",
    "Sai Baba Ke 11 Vachan Jo Aaj Bhi Sach Ho Rahe Hain",
    "Jai Shri Ram — Ayodhya Mandir Ki Divya Kahani",
    "Neem Karoli Baba Ka Chamatkar — Steve Jobs Bhi The Prabhavit",
    "Shiv Ki Teen Aankhein Kya Darshati Hain — Gehri Baat",
    "Maa Lakshmi Kab Aati Hain Ghar — 5 Sanket",
    "Radha Krishna Ki Prem Kahani — Duniya Ki Sabse Pyaari Katha",
    "Sudarshan Chakra Ka Rahasya — Vishnu Ji Ka Param Astra",
    "Garuda Puran Ke Anusaar Mrityu Ke Baad Kya Hota Hai",
    "Shani Dev Ki Sade Sati Se Kaise Bache — Upay Aur Katha",
    "Bajrangbali Ki Shakti — 7 Chamatkaari Sachchi Ghatnayein",
]

# ---------------------------------------------------------------------------
# Evergreen Deity Content (timeless, always-relevant)
# ---------------------------------------------------------------------------
EVERGREEN_TOPICS = [
    "Maa Durga Ki Mahima — Nav Durga Ki Shakti",
    "Shri Krishna Ki 5 Sabse Badi Seekh",
    "Hanuman Ji Ki Bhakti — Jai Bajrang Bali",
    "Bhagwan Shiv Ki Aradhana Ka Sahi Tarika",
    "Maa Saraswati Ki Vandana — Gyan Ki Devi",
    "Shri Ganesh Ki Pooja Se Sab Vigna Door",
    "Maa Parvati Ki Tapasya Aur Samarpan",
    "Bhagavad Gita Ke 5 Anmol Shlok — Hindi Mein",
    "Vishnu Ji Ke 10 Avataar — Dashavatar Ki Kahani",
    "Maa Laxmi Ko Prasan Karne Ke Upay",
    "Shri Ram Ki Maryada Purushottam Jeevan Katha",
    "Radha Rani Ki Prem Bhakti — Vrindavan Ki Kahani",
    "Kartikeya (Murugan) Bhagwan Ki Veerta Ki Katha",
    "Surya Dev Ki Pooja Ka Mahatva Aur Fal",
    "Maa Annapurna — Bhojn Ki Devi Ki Katha",
    "Jai Maa Vaishno Devi — Trikuta Parvat Ki Yatra",
    "Nandi Bhagwan — Shiv Ke Param Bhakt Ki Katha",
    "Tulsi Das Ji Ke Dohe — Jeevan Ki Seekh",
    "Ramayana Se 7 Sabse Bade Sabak",
    "Aarti Sangrah — Subah Ki Bhakti Playlist",
]


class TopicStrategy:
    """
    Picks a video topic automatically using a weighted devotional strategy.
    
    Categories:
        TRENDING (40%):  Viral bhakti themes, shocking/emotional angles
        FESTIVAL (30%):  Content tied to upcoming Hindu festivals (within 30 days)
        EVERGREEN (30%): Timeless deity and scripture content
    """

    def __init__(self):
        self.logger = Logger.get_logger("TopicStrategy")

    def pick_topic(self) -> dict:
        """
        Auto-select a devotional topic based on the daily strategy.
        
        Returns:
            dict with keys:
                'topic':    The selected topic string
                'category': One of 'trending', 'festival', 'evergreen'
        """
        # Weighted random pick: 40% trending, 30% festival, 30% evergreen
        category = random.choices(
            ["trending", "festival", "evergreen"],
            weights=[40, 30, 30],
            k=1,
        )[0]

        self.logger.info("Topic strategy chose category: %s", category.upper())

        if category == "festival":
            result = self._pick_festival_topic()
            if result is None:
                # No upcoming festival — fall back to evergreen
                self.logger.info("No upcoming festival found. Falling back to EVERGREEN.")
                category = "evergreen"
                result = self._pick_evergreen_topic()
        elif category == "trending":
            result = self._pick_trending_topic()
        else:
            result = self._pick_evergreen_topic()

        self.logger.info("Auto-selected topic [%s]: '%s'", category.upper(), result)

        return {"topic": result, "category": category}

    def _pick_festival_topic(self) -> str | None:
        """Pick a topic from the nearest upcoming Hindu festival (within 30 days)."""
        today = datetime.now()
        current_year = today.year

        upcoming = []
        for month, day, name, topic in HINDU_FESTIVALS:
            try:
                festival_date = datetime(current_year, month, day)
            except ValueError:
                continue

            # If the festival already passed this year, check next year
            if festival_date < today:
                festival_date = datetime(current_year + 1, month, day)

            days_away = (festival_date - today).days

            if 0 <= days_away <= 30:
                upcoming.append((days_away, name, topic))

        if not upcoming:
            return None

        # Pick the nearest festival
        upcoming.sort(key=lambda x: x[0])
        days_away, name, topic = upcoming[0]
        self.logger.info("Nearest festival: %s (%d days away)", name, days_away)
        return topic

    def _pick_trending_topic(self) -> str:
        """Pick a random trending devotional topic."""
        return random.choice(TRENDING_TOPICS)

    def _pick_evergreen_topic(self) -> str:
        """Pick a random evergreen deity topic."""
        return random.choice(EVERGREEN_TOPICS)
