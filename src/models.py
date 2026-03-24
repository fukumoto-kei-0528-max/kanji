"""Data models for kanji-analytics."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class PostRecord:
    """Performance data for a single video post."""

    platform: str  # "tiktok" or "instagram"
    post_id: str = ""
    posted_at: str = ""  # ISO format string
    title: str = ""
    kanji_theme: list[str] = field(default_factory=list)
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    saves: int = 0
    avg_watch_time_sec: Optional[float] = None
    completion_rate_pct: Optional[float] = None
    reach: int = 0
    traffic_sources: dict[str, float] = field(default_factory=dict)

    @property
    def engagement_rate(self) -> float:
        if self.views == 0:
            return 0.0
        return (self.likes + self.comments + self.shares) / self.views

    @property
    def engagement_rate_with_saves(self) -> float:
        if self.views == 0:
            return 0.0
        return (self.likes + self.comments + self.shares + self.saves) / self.views

    def to_dict(self) -> dict:
        d = asdict(self)
        d["engagement_rate"] = self.engagement_rate
        return d

    @classmethod
    def from_dict(cls, data: dict) -> PostRecord:
        data.pop("engagement_rate", None)
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class AccountOverview:
    """Account-level overview metrics for a period."""

    platform: str
    period: str  # e.g. "7d", "28d"
    scraped_at: str = ""
    views: int = 0
    views_change_pct: float = 0.0
    profile_views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    followers: int = 0
    followers_change: int = 0
    traffic_sources: dict[str, float] = field(default_factory=dict)
    search_queries: list[dict] = field(default_factory=list)
    audience: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> AccountOverview:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class SnapshotData:
    """A complete data snapshot containing overview + posts."""

    overview: AccountOverview
    posts: list[PostRecord] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "overview": self.overview.to_dict(),
            "posts": [p.to_dict() for p in self.posts],
        }

    @classmethod
    def from_dict(cls, data: dict) -> SnapshotData:
        return cls(
            overview=AccountOverview.from_dict(data["overview"]),
            posts=[PostRecord.from_dict(p) for p in data.get("posts", [])],
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: Path) -> SnapshotData:
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(json.load(f))


@dataclass
class KanjiCandidate:
    """A kanji candidate for theme suggestion."""

    character: str
    meaning: str
    series: str = ""
    angle: str = ""
    score: float = 0.0
    reasoning: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


# --- Kanji pool data ---

KANJI_SERIES = {
    "Kanji That Draw Themselves": {
        "description": "象形文字 — Pictographic kanji born from pictures",
        "kanji": {
            "木": "tree", "森": "forest", "林": "grove", "山": "mountain",
            "川": "river", "雨": "rain", "火": "fire", "日": "sun/day",
            "月": "moon/month", "口": "mouth", "目": "eye", "耳": "ear",
            "田": "rice field", "門": "gate", "水": "water", "石": "stone",
            "花": "flower", "鳥": "bird", "魚": "fish", "馬": "horse",
            "竹": "bamboo", "貝": "shell", "虫": "insect", "犬": "dog",
            "牛": "cow", "羊": "sheep", "亀": "turtle", "象": "elephant",
        },
    },
    "Survival Kanji": {
        "description": "観光客が読めるべき漢字 — Essential kanji for tourists",
        "kanji": {
            "駅": "station", "出口": "exit", "入口": "entrance",
            "男": "man", "女": "woman", "大": "big", "小": "small",
            "上": "up", "下": "down", "中": "middle/inside",
            "食": "eat/food", "飲": "drink", "店": "shop", "円": "yen",
            "北": "north", "南": "south", "東": "east", "西": "west",
            "右": "right", "左": "left", "前": "front", "後": "back/after",
            "禁": "prohibited", "止": "stop", "危": "danger", "注": "caution",
            "温": "hot (water)", "冷": "cold",
        },
    },
    "Kanji Math": {
        "description": "部首の組み合わせ — Kanji formed by combining parts",
        "kanji": {
            "休": "rest (person + tree)", "明": "bright (sun + moon)",
            "好": "like (woman + child)", "林": "grove (tree + tree)",
            "炎": "flame (fire + fire)", "岩": "rock (mountain + stone)",
            "鳴": "cry/chirp (mouth + bird)", "男": "man (rice field + power)",
            "花": "flower (grass + change)", "語": "language (words + self + mouth)",
            "峠": "mountain pass (mountain + up + down)",
            "畑": "field (fire + rice field)", "尖": "sharp (small + big)",
            "信": "trust (person + words)",
        },
    },
    "Story Kanji": {
        "description": "意外な成り立ちの漢字 — Kanji with surprising origins",
        "kanji": {
            "安": "cheap/safe (roof + woman)",
            "家": "home (roof + pig)",
            "災": "disaster (river + fire)",
            "薬": "medicine (grass + music + tree)",
            "親": "parent (stand + tree + see)",
            "信": "trust (person + words)",
            "道": "road/way (head + walk)",
            "夢": "dream (grass + eyes + cover + evening)",
            "恋": "love (heart + tangled)",
            "忙": "busy (heart + die)",
            "忘": "forget (die + heart)",
            "怒": "anger (woman + again + heart)",
            "泣": "cry (water + stand)",
            "笑": "laugh (bamboo + heaven)",
        },
    },
}

# Flatten all kanji from all series for the pool
KANJI_POOL: dict[str, dict] = {}
for series_name, series_data in KANJI_SERIES.items():
    for char, meaning in series_data["kanji"].items():
        if char not in KANJI_POOL:
            KANJI_POOL[char] = {
                "character": char,
                "meaning": meaning,
                "series": series_name,
            }
