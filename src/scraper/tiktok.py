"""TikTok data ingestion — CSV export parsing."""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..models import AccountOverview, PostRecord, SnapshotData


# Column mapping: TikTok Studio CSV header -> internal field name
# TikTok may vary headers across locales; we normalize to lowercase for matching.
POST_COLUMN_MAP = {
    "video title": "title",
    "date posted": "posted_at",
    "date": "posted_at",
    "total views": "views",
    "views": "views",
    "video views": "views",
    "total likes": "likes",
    "likes": "likes",
    "total comments": "comments",
    "comments": "comments",
    "total shares": "shares",
    "shares": "shares",
    "total saves": "saves",
    "saves": "saves",
    "average watch time": "avg_watch_time_sec",
    "average watch time(s)": "avg_watch_time_sec",
    "avg. watch time": "avg_watch_time_sec",
    "watched full video": "completion_rate_pct",
    "completion rate": "completion_rate_pct",
    "reached audience": "reach",
    "reach": "reach",
}

DATE_FORMATS = [
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%d/%m/%Y",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
]


def _parse_date(value: str) -> str:
    """Try multiple date formats and return ISO format string."""
    value = value.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).isoformat()
        except ValueError:
            continue
    return value


def _parse_number(value: str) -> int:
    """Parse a number that may contain commas, K/M suffixes, or percentage signs."""
    value = value.strip().replace(",", "").replace("%", "")
    if not value or value == "-" or value == "N/A":
        return 0
    # Handle K/M suffixes
    multiplier = 1
    if value.upper().endswith("K"):
        multiplier = 1000
        value = value[:-1]
    elif value.upper().endswith("M"):
        multiplier = 1_000_000
        value = value[:-1]
    try:
        return int(float(value) * multiplier)
    except ValueError:
        return 0


def _parse_float(value: str) -> Optional[float]:
    """Parse a float value."""
    value = value.strip().replace(",", "").replace("%", "").replace("s", "")
    if not value or value == "-" or value == "N/A":
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _extract_kanji(text: str) -> list[str]:
    """Extract CJK ideograph characters from text."""
    return list(set(re.findall(r"[\u4e00-\u9fff]", text)))


def _normalize_header(header: str) -> str:
    """Normalize a CSV header for matching."""
    return header.strip().lower().replace("_", " ")


def parse_tiktok_csv(csv_path: str | Path) -> list[PostRecord]:
    """Parse a TikTok Studio per-video CSV export into PostRecords."""
    csv_path = Path(csv_path)
    records = []

    with open(csv_path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            return records

        # Build column mapping for this specific file
        col_map = {}
        for raw_header in reader.fieldnames:
            normalized = _normalize_header(raw_header)
            if normalized in POST_COLUMN_MAP:
                col_map[raw_header] = POST_COLUMN_MAP[normalized]

        for i, row in enumerate(reader):
            mapped = {}
            for raw_header, internal_name in col_map.items():
                mapped[internal_name] = row.get(raw_header, "")

            title = mapped.get("title", "")
            kanji_theme = _extract_kanji(title)

            record = PostRecord(
                platform="tiktok",
                post_id=f"tiktok_{i}_{mapped.get('posted_at', '')}",
                posted_at=_parse_date(mapped.get("posted_at", "")),
                title=title,
                kanji_theme=kanji_theme,
                views=_parse_number(mapped.get("views", "0")),
                likes=_parse_number(mapped.get("likes", "0")),
                comments=_parse_number(mapped.get("comments", "0")),
                shares=_parse_number(mapped.get("shares", "0")),
                saves=_parse_number(mapped.get("saves", "0")),
                avg_watch_time_sec=_parse_float(mapped.get("avg_watch_time_sec", "")),
                completion_rate_pct=_parse_float(
                    mapped.get("completion_rate_pct", "")
                ),
                reach=_parse_number(mapped.get("reach", "0")),
            )
            records.append(record)

    return records


def parse_tiktok_overview_csv(csv_path: str | Path) -> AccountOverview:
    """Parse a TikTok Studio overview/summary CSV into an AccountOverview.

    This handles the account-level metrics CSV that TikTok Studio exports
    separately from the per-video data.
    """
    csv_path = Path(csv_path)
    overview = AccountOverview(platform="tiktok", period="7d")
    overview.scraped_at = datetime.now().isoformat()

    with open(csv_path, encoding="utf-8-sig") as f:
        content = f.read()

    # Try to parse as key-value pairs or as a simple CSV
    lines = content.strip().split("\n")

    for line in lines:
        parts = [p.strip().strip('"') for p in line.split(",")]
        if len(parts) < 2:
            continue

        key = parts[0].lower()
        value = parts[1]

        if "view" in key and "profile" not in key:
            overview.views = _parse_number(value)
            if len(parts) > 2:
                pct = _parse_float(parts[2])
                if pct is not None:
                    overview.views_change_pct = pct
        elif "profile" in key and "view" in key:
            overview.profile_views = _parse_number(value)
        elif "like" in key:
            overview.likes = _parse_number(value)
        elif "comment" in key:
            overview.comments = _parse_number(value)
        elif "share" in key:
            overview.shares = _parse_number(value)
        elif "follower" in key:
            overview.followers = _parse_number(value)

    return overview


def create_snapshot_from_csv(
    posts_csv: str | Path,
    overview_csv: Optional[str | Path] = None,
    overview_data: Optional[dict] = None,
) -> SnapshotData:
    """Create a full snapshot from CSV files.

    Args:
        posts_csv: Path to the per-video CSV export.
        overview_csv: Optional path to the overview CSV export.
        overview_data: Optional dict with manual overview data.
    """
    posts = parse_tiktok_csv(posts_csv)

    if overview_csv:
        overview = parse_tiktok_overview_csv(overview_csv)
    elif overview_data:
        overview = AccountOverview(
            platform="tiktok",
            period=overview_data.get("period", "7d"),
            scraped_at=datetime.now().isoformat(),
            views=overview_data.get("views", 0),
            views_change_pct=overview_data.get("views_change_pct", 0),
            profile_views=overview_data.get("profile_views", 0),
            likes=overview_data.get("likes", 0),
            comments=overview_data.get("comments", 0),
            shares=overview_data.get("shares", 0),
            followers=overview_data.get("followers", 0),
            traffic_sources=overview_data.get("traffic_sources", {}),
            search_queries=overview_data.get("search_queries", []),
            audience=overview_data.get("audience", {}),
        )
    else:
        # Compute overview from posts
        overview = AccountOverview(
            platform="tiktok",
            period="all",
            scraped_at=datetime.now().isoformat(),
            views=sum(p.views for p in posts),
            likes=sum(p.likes for p in posts),
            comments=sum(p.comments for p in posts),
            shares=sum(p.shares for p in posts),
        )

    return SnapshotData(overview=overview, posts=posts)


def create_snapshot_from_manual(data: dict) -> SnapshotData:
    """Create a snapshot from manually entered data dict.

    Expected format matches the JSON schema from the spec:
    {
        "period": "7d",
        "overview": { "views": ..., ... },
        "traffic_sources": { "fyp": ..., ... },
        "search_queries": [ ... ],
        "posts": [ ... ],
        "audience": { ... }
    }
    """
    overview = AccountOverview(
        platform="tiktok",
        period=data.get("period", "7d"),
        scraped_at=datetime.now().isoformat(),
        views=data.get("overview", {}).get("views", 0),
        views_change_pct=data.get("overview", {}).get("views_change_pct", 0),
        profile_views=data.get("overview", {}).get("profile_views", 0),
        likes=data.get("overview", {}).get("likes", 0),
        comments=data.get("overview", {}).get("comments", 0),
        shares=data.get("overview", {}).get("shares", 0),
        followers=data.get("overview", {}).get("followers", 0),
        followers_change=data.get("overview", {}).get("followers_change", 0),
        traffic_sources=data.get("traffic_sources", {}),
        search_queries=data.get("search_queries", []),
        audience=data.get("audience", {}),
    )

    posts = []
    for i, p in enumerate(data.get("posts", [])):
        posts.append(
            PostRecord(
                platform="tiktok",
                post_id=p.get("id", f"tiktok_{i}"),
                posted_at=p.get("posted_at", ""),
                title=p.get("title", ""),
                kanji_theme=p.get("kanji_theme", []),
                views=p.get("views", 0),
                likes=p.get("likes", 0),
                comments=p.get("comments", 0),
                shares=p.get("shares", 0),
                saves=p.get("saves", 0),
                avg_watch_time_sec=p.get("avg_watch_time_sec"),
                completion_rate_pct=p.get("completion_rate_pct"),
                reach=p.get("reach", 0),
                traffic_sources=p.get("traffic_sources", {}),
            )
        )

    return SnapshotData(overview=overview, posts=posts)
