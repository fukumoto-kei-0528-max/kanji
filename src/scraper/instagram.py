"""Instagram data ingestion — manual input mode."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import click

from ..models import AccountOverview, PostRecord, SnapshotData


def prompt_instagram_overview() -> AccountOverview:
    """Interactively prompt user for Instagram account overview metrics."""
    click.echo("\n=== Instagram Account Overview ===")
    click.echo("Enter data from Instagram Insights (press Enter to skip):\n")

    overview = AccountOverview(
        platform="instagram",
        period="7d",
        scraped_at=datetime.now().isoformat(),
    )

    overview.views = click.prompt("  Reach (accounts reached)", type=int, default=0)
    overview.likes = click.prompt("  Total likes", type=int, default=0)
    overview.comments = click.prompt("  Total comments", type=int, default=0)
    overview.shares = click.prompt("  Total shares", type=int, default=0)
    overview.profile_views = click.prompt(
        "  Profile visits", type=int, default=0
    )
    overview.followers = click.prompt("  Current followers", type=int, default=0)
    overview.followers_change = click.prompt(
        "  Follower change (+ or -)", type=int, default=0
    )

    return overview


def prompt_instagram_post() -> PostRecord:
    """Interactively prompt user for a single Instagram post's metrics."""
    click.echo("\n--- Instagram Post Data ---")

    title = click.prompt("  Post title/description", type=str)
    posted_at = click.prompt(
        "  Date posted (YYYY-MM-DD)", type=str, default=datetime.now().strftime("%Y-%m-%d")
    )
    kanji_input = click.prompt(
        "  Kanji featured (comma-separated, e.g. 木,森,林)", type=str, default=""
    )
    kanji_theme = [k.strip() for k in kanji_input.split(",") if k.strip()]

    record = PostRecord(
        platform="instagram",
        post_id=f"ig_{posted_at}_{title[:20]}",
        posted_at=posted_at,
        title=title,
        kanji_theme=kanji_theme,
        views=click.prompt("  Views/Plays", type=int, default=0),
        likes=click.prompt("  Likes", type=int, default=0),
        comments=click.prompt("  Comments", type=int, default=0),
        shares=click.prompt("  Shares", type=int, default=0),
        saves=click.prompt("  Saves", type=int, default=0),
        reach=click.prompt("  Reach", type=int, default=0),
    )

    completion = click.prompt(
        "  Average watch percentage (e.g. 45.0, or skip)", type=str, default=""
    )
    if completion:
        try:
            record.completion_rate_pct = float(completion)
        except ValueError:
            pass

    return record


def prompt_instagram_entry() -> SnapshotData:
    """Full interactive session to input Instagram data."""
    click.echo("\n" + "=" * 50)
    click.echo("  Instagram Manual Data Entry")
    click.echo("=" * 50)

    overview = prompt_instagram_overview()
    posts = []

    if click.confirm("\nDo you want to add individual post data?", default=True):
        while True:
            post = prompt_instagram_post()
            posts.append(post)
            if not click.confirm("\nAdd another post?", default=True):
                break

    snapshot = SnapshotData(overview=overview, posts=posts)
    click.echo(f"\n✓ Recorded {len(posts)} Instagram post(s).")
    return snapshot
