"""Theme suggestion engine for Kanji Hacks."""

from __future__ import annotations

import json
import random
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import (
    KANJI_POOL,
    KANJI_SERIES,
    KanjiCandidate,
    PostRecord,
    SnapshotData,
)


def load_posted_kanji(data_dir: Path) -> list[str]:
    """Load the list of already-posted kanji."""
    path = data_dir / "posted_kanji.json"
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data.get("posted", [])


def save_posted_kanji(kanji_list: list[str], data_dir: Path) -> None:
    """Save updated posted kanji list."""
    path = data_dir / "posted_kanji.json"
    path.parent.mkdir(parents=True, exist_ok=True)

    # Load existing to preserve history
    existing = {"posted": [], "history": []}
    if path.exists():
        with open(path, encoding="utf-8") as f:
            existing = json.load(f)

    existing["posted"] = list(set(existing.get("posted", []) + kanji_list))

    with open(path, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2)


def suggest_themes(
    snapshot: Optional[SnapshotData],
    data_dir: Path,
    count: int = 3,
    config: Optional[dict] = None,
) -> list[KanjiCandidate]:
    """Suggest kanji themes for the next video.

    Args:
        snapshot: Latest analytics snapshot (can be None for cold start).
        data_dir: Path to data directory.
        count: Number of kanji to suggest.
        config: Optional config dict.

    Returns:
        List of KanjiCandidate objects.
    """
    posted = load_posted_kanji(data_dir)

    # Filter pool to exclude already-posted kanji
    available = {
        char: info
        for char, info in KANJI_POOL.items()
        if char not in posted
    }

    if not available:
        return [
            KanjiCandidate(
                character="",
                meaning="All kanji in the pool have been posted!",
                reasoning="Consider expanding the kanji pool or revisiting popular kanji.",
            )
        ]

    # Score each candidate
    candidates = []
    for char, info in available.items():
        score = 0.0
        reasons = []

        # Base score: series diversity
        series = info["series"]
        score += _series_diversity_score(series, posted)

        # Search query alignment
        if snapshot and snapshot.overview.search_queries:
            sq_score, sq_reason = _search_query_score(char, info, snapshot.overview.search_queries)
            score += sq_score
            if sq_reason:
                reasons.append(sq_reason)

        # Performance-based scoring
        if snapshot and snapshot.posts:
            perf_score, perf_reason = _performance_score(char, info, snapshot.posts)
            score += perf_score
            if perf_reason:
                reasons.append(perf_reason)

        # Visual impact / simplicity bonus for beginners
        stroke_estimate = _estimate_visual_impact(char)
        score += stroke_estimate
        if stroke_estimate > 0.3:
            reasons.append("High visual impact — distinctive shape for 3D rendering")

        # Series bonus — prefer series with momentum
        series_info = KANJI_SERIES.get(series, {})
        if series_info:
            reasons.append(f"Series: {series}")

        if not reasons:
            reasons.append(f"Part of {series} series")

        # Determine angle based on series
        angle = _determine_angle(series)

        candidates.append(
            KanjiCandidate(
                character=char,
                meaning=info["meaning"],
                series=series,
                angle=angle,
                score=score,
                reasoning=" | ".join(reasons),
            )
        )

    # Sort by score, add some randomness for variety
    candidates.sort(key=lambda c: c.score + random.uniform(0, 0.2), reverse=True)

    # Ensure diversity: don't pick all from the same series
    selected = _diversify_selection(candidates, count)

    return selected


def _series_diversity_score(series: str, posted: list[str]) -> float:
    """Score based on how underrepresented a series is in posted content."""
    series_kanji = KANJI_SERIES.get(series, {}).get("kanji", {})
    posted_from_series = sum(1 for k in posted if k in series_kanji)
    total_in_series = len(series_kanji)
    if total_in_series == 0:
        return 0.0
    # Higher score for less-explored series
    coverage = posted_from_series / total_in_series
    return (1.0 - coverage) * 0.5


def _search_query_score(
    char: str, info: dict, search_queries: list[dict]
) -> tuple[float, str]:
    """Score based on alignment with search queries."""
    meaning = info["meaning"].lower()
    for q in search_queries:
        query = q.get("query", "").lower()
        pct = q.get("pct", 0)
        # Check if the kanji's meaning relates to the search query
        meaning_words = meaning.replace("(", " ").replace(")", " ").split()
        for word in meaning_words:
            if len(word) > 2 and word in query:
                return (
                    0.8 * (pct / 100),
                    f"Matches search query \"{q['query']}\" ({pct:.1f}%)",
                )
        # Check for broader category matches
        if "beginner" in query and _is_beginner_kanji(char):
            return (0.5 * (pct / 100), f"Beginner-friendly — aligns with \"{query}\"")
        if "symbol" in query:
            return (0.3 * (pct / 100), f"Symbol-related — aligns with \"{query}\"")
    return (0.0, "")


def _performance_score(
    char: str, info: dict, posts: list[PostRecord]
) -> tuple[float, str]:
    """Score based on performance of similar content."""
    series = info["series"]
    # Find posts that used kanji from the same series
    series_kanji = set(KANJI_SERIES.get(series, {}).get("kanji", {}).keys())

    related_posts = [
        p for p in posts if any(k in series_kanji for k in p.kanji_theme)
    ]

    if not related_posts:
        return (0.1, "")  # Small bonus for unexplored territory

    avg_er = sum(p.engagement_rate for p in related_posts) / len(related_posts)
    if avg_er > 0.05:
        return (0.6, f"Similar kanji had {avg_er:.1%} engagement — strong category")
    elif avg_er > 0.03:
        return (0.3, f"Similar kanji had {avg_er:.1%} engagement — decent category")
    else:
        return (0.0, "")


def _is_beginner_kanji(char: str) -> bool:
    """Check if a kanji is commonly considered beginner-level."""
    beginner = set("一二三四五六七八九十日月火水木金土山川口目耳手足人大小上下中")
    return char in beginner


def _estimate_visual_impact(char: str) -> float:
    """Estimate visual impact score (0-0.5) for 3D rendering potential."""
    # Pictographic kanji tend to have high visual impact
    high_impact = set("山川火水木森雨日月鳥魚馬竹花石門")
    medium_impact = set("田口目耳犬牛羊虫貝")

    if char in high_impact:
        return 0.5
    elif char in medium_impact:
        return 0.3
    else:
        return 0.1


def _determine_angle(series: str) -> str:
    """Determine the content angle based on the series."""
    angles = {
        "Kanji That Draw Themselves": "Origin Story — trace how the picture became the character",
        "Survival Kanji": "Practical Guide — where tourists will see this kanji in Japan",
        "Kanji Math": "Visual Mnemonic — show how parts combine to create meaning",
        "Story Kanji": "Surprising Etymology — reveal the unexpected origin story",
    }
    return angles.get(series, "Educational — teach meaning and usage")


def _diversify_selection(
    candidates: list[KanjiCandidate], count: int
) -> list[KanjiCandidate]:
    """Select candidates ensuring series diversity."""
    selected = []
    used_series = set()

    # First pass: pick top from each unique series
    for c in candidates:
        if len(selected) >= count:
            break
        if c.series not in used_series:
            selected.append(c)
            used_series.add(c.series)

    # Second pass: fill remaining from top scores
    if len(selected) < count:
        for c in candidates:
            if len(selected) >= count:
                break
            if c not in selected:
                selected.append(c)

    return selected[:count]


def format_suggestions(suggestions: list[KanjiCandidate], analysis_summary: str = "") -> str:
    """Format suggestions into a readable output."""
    lines = []
    lines.append("=" * 60)
    lines.append("  THEME SUGGESTIONS FOR NEXT VIDEO")
    lines.append("=" * 60)

    if analysis_summary:
        lines.append(f"\nBased on: {analysis_summary}")

    lines.append("\nRecommended themes:")
    lines.append("")

    for i, s in enumerate(suggestions, 1):
        lines.append(f"  {i}. {s.character} — {s.meaning}")
        lines.append(f"     Angle: {s.angle}")
        lines.append(f"     Series: {s.series}")
        lines.append(f"     Reason: {s.reasoning}")
        lines.append(f"     Score: {s.score:.2f}")
        lines.append("")

    # Clip order recommendation
    if len(suggestions) >= 3:
        # Sort by visual impact for clip ordering
        ordered = sorted(suggestions, key=lambda s: _estimate_visual_impact(s.character), reverse=True)
        clip_order = " → ".join(f"{s.character}({s.meaning})" for s in ordered)
        lines.append(f"  Clip order recommendation: {clip_order}")
        lines.append("  (Start with the most visually striking kanji)")
        lines.append("")

    lines.append("=" * 60)
    return "\n".join(lines)
