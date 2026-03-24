"""Analysis engine for Kanji Hacks SNS data."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import AccountOverview, PostRecord, SnapshotData


def analyze(snapshot: SnapshotData, config: dict) -> str:
    """Analyze a snapshot and return a formatted report string."""
    overview = snapshot.overview
    posts = snapshot.posts
    benchmarks = config.get("analysis", {}).get("benchmark", {})

    sections = []

    # Header
    sections.append("=" * 60)
    sections.append("  KANJI HACKS ANALYTICS REPORT")
    sections.append("=" * 60)
    sections.append(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
    sections.append(f"Platform: {overview.platform.upper()}")
    sections.append(f"Period: Last {overview.period.replace('d', ' days')}")
    sections.append("")

    # --- Performance Summary ---
    sections.append("-" * 40)
    sections.append("  PERFORMANCE SUMMARY")
    sections.append("-" * 40)
    sections.append(f"  Views:          {overview.views:,}")
    if overview.views_change_pct:
        sign = "+" if overview.views_change_pct > 0 else ""
        sections.append(f"  Views change:   {sign}{overview.views_change_pct:.1f}%")
    sections.append(f"  Profile views:  {overview.profile_views:,}")
    sections.append(f"  Likes:          {overview.likes:,}")
    sections.append(f"  Comments:       {overview.comments:,}")
    sections.append(f"  Shares:         {overview.shares:,}")
    if overview.followers:
        sections.append(f"  Followers:      {overview.followers:,}")
        if overview.followers_change:
            sign = "+" if overview.followers_change > 0 else ""
            sections.append(f"  Follower change:{sign}{overview.followers_change}")

    # Overall engagement rate
    if overview.views > 0:
        overall_er = (overview.likes + overview.comments + overview.shares) / overview.views
        er_benchmark = benchmarks.get("engagement_rate", 0.05)
        er_status = "ABOVE" if overall_er >= er_benchmark else "BELOW"
        sections.append(
            f"  Engagement rate: {overall_er:.1%} ({er_status} benchmark {er_benchmark:.0%})"
        )

    # Profile visit rate
    if overview.views > 0 and overview.profile_views > 0:
        pvr = overview.profile_views / overview.views
        pvr_bench = benchmarks.get("profile_visit_rate", 0.01)
        pvr_status = "ABOVE" if pvr >= pvr_bench else "BELOW"
        sections.append(
            f"  Profile visit rate: {pvr:.2%} ({pvr_status} benchmark {pvr_bench:.0%})"
        )

    sections.append("")

    # --- Traffic Sources ---
    if overview.traffic_sources:
        sections.append("-" * 40)
        sections.append("  TRAFFIC SOURCES")
        sections.append("-" * 40)
        for source, pct in sorted(
            overview.traffic_sources.items(), key=lambda x: x[1], reverse=True
        ):
            bar = "█" * int(pct / 2)
            sections.append(f"  {source:<20s} {pct:5.1f}% {bar}")

        fyp = overview.traffic_sources.get("fyp", 0) or overview.traffic_sources.get(
            "おすすめ", 0
        )
        fyp_bench = benchmarks.get("fyp_rate", 0.90)
        if fyp > 0:
            fyp_status = "EXCELLENT" if fyp >= 96 else "GOOD" if fyp >= fyp_bench * 100 else "NEEDS IMPROVEMENT"
            sections.append(f"  FYP recommendation rate: {fyp:.1f}% — {fyp_status}")

        sections.append("")

    # --- Search Queries ---
    if overview.search_queries:
        sections.append("-" * 40)
        sections.append("  SEARCH QUERIES (Content Demand Signals)")
        sections.append("-" * 40)
        for q in overview.search_queries[:10]:
            query = q.get("query", "")
            pct = q.get("pct", 0)
            sections.append(f"  \"{query}\" — {pct:.1f}%")
        sections.append("")
        sections.append("  Insight: These queries show what users are actively")
        sections.append("  searching for. Align future content to match these needs.")
        sections.append("")

    # --- Post-level Analysis ---
    if posts:
        sections.append("-" * 40)
        sections.append("  POST-BY-POST ANALYSIS")
        sections.append("-" * 40)

        # Sort by engagement rate
        sorted_posts = sorted(posts, key=lambda p: p.engagement_rate, reverse=True)

        for rank, post in enumerate(sorted_posts, 1):
            kanji_str = ",".join(post.kanji_theme) if post.kanji_theme else "N/A"
            sections.append(f"  #{rank}: {post.title[:50]}")
            sections.append(f"       Kanji: {kanji_str}")
            sections.append(
                f"       Views: {post.views:,} | Likes: {post.likes:,} | "
                f"Comments: {post.comments} | Shares: {post.shares}"
            )
            sections.append(f"       Engagement rate: {post.engagement_rate:.1%}")
            if post.avg_watch_time_sec is not None:
                sections.append(
                    f"       Avg watch time: {post.avg_watch_time_sec:.1f}s"
                )
            if post.completion_rate_pct is not None:
                sections.append(
                    f"       Completion rate: {post.completion_rate_pct:.1f}%"
                )
            sections.append("")

        # Top performers
        sections.append("-" * 40)
        sections.append("  TOP PERFORMING CONTENT")
        sections.append("-" * 40)
        top = sorted_posts[:3]
        for post in top:
            kanji_str = ",".join(post.kanji_theme) if post.kanji_theme else "N/A"
            sections.append(
                f"  ★ \"{post.title[:40]}\" (Kanji: {kanji_str})"
            )
            sections.append(f"    Engagement: {post.engagement_rate:.1%} | Views: {post.views:,}")
            _analyze_why_good(sections, post, overview)
            sections.append("")

        # Areas for improvement
        if len(sorted_posts) > 1:
            sections.append("-" * 40)
            sections.append("  AREAS FOR IMPROVEMENT")
            sections.append("-" * 40)
            bottom = sorted_posts[-2:]
            for post in bottom:
                kanji_str = ",".join(post.kanji_theme) if post.kanji_theme else "N/A"
                sections.append(
                    f"  ▽ \"{post.title[:40]}\" (Kanji: {kanji_str})"
                )
                sections.append(
                    f"    Engagement: {post.engagement_rate:.1%} | Views: {post.views:,}"
                )
                _analyze_why_weak(sections, post, overview)
                sections.append("")

    # --- Hypotheses ---
    sections.append("-" * 40)
    sections.append("  HYPOTHESES")
    sections.append("-" * 40)
    hypotheses = _generate_hypotheses(overview, posts, benchmarks)
    for i, (hyp, evidence, test) in enumerate(hypotheses, 1):
        sections.append(f"  {i}. {hyp}")
        sections.append(f"     Evidence: {evidence}")
        sections.append(f"     Test: {test}")
        sections.append("")

    # --- Action Items ---
    sections.append("-" * 40)
    sections.append("  ACTION ITEMS FOR NEXT VIDEO")
    sections.append("-" * 40)
    actions = _generate_actions(overview, posts, benchmarks)
    for i, action in enumerate(actions, 1):
        sections.append(f"  {i}. {action}")
    sections.append("")

    # --- Audience Insights ---
    if overview.audience:
        sections.append("-" * 40)
        sections.append("  AUDIENCE INSIGHTS")
        sections.append("-" * 40)
        if overview.audience.get("countries"):
            sections.append("  Top countries:")
            for country, pct in sorted(
                overview.audience["countries"].items(),
                key=lambda x: x[1],
                reverse=True,
            )[:5]:
                sections.append(f"    {country}: {pct}%")

        target_check = _check_target_audience(overview.audience)
        if target_check:
            sections.append(f"\n  Target audience check: {target_check}")
        sections.append("")

    sections.append("=" * 60)
    return "\n".join(sections)


def _analyze_why_good(sections: list[str], post: PostRecord, overview: AccountOverview) -> None:
    """Add reasoning about why a post performed well."""
    reasons = []
    if post.engagement_rate > 0.05:
        reasons.append("High engagement rate (above 5% benchmark)")
    if post.shares > 0:
        reasons.append(f"{post.shares} shares indicate viral/shareable content")
    if post.completion_rate_pct and post.completion_rate_pct > 50:
        reasons.append(f"{post.completion_rate_pct:.0f}% completion — strong retention")
    if post.kanji_theme:
        reasons.append(f"Kanji theme [{','.join(post.kanji_theme)}] resonated with audience")
    if not reasons:
        reasons.append("Relative top performer in the dataset")
    for r in reasons:
        sections.append(f"    → {r}")


def _analyze_why_weak(sections: list[str], post: PostRecord, overview: AccountOverview) -> None:
    """Add reasoning about why a post underperformed."""
    reasons = []
    if post.engagement_rate < 0.03:
        reasons.append("Engagement rate below 3% — content may not be compelling enough")
    if post.views < overview.views / max(len([post]), 1) * 0.5:
        reasons.append("Below-average views — may not have been picked up by FYP")
    if post.comments == 0:
        reasons.append("Zero comments — no conversation triggered")
    if post.shares == 0:
        reasons.append("Zero shares — not perceived as shareable")
    if not reasons:
        reasons.append("Relative underperformer — consider testing different hooks or angles")
    for r in reasons:
        sections.append(f"    → {r}")


def _generate_hypotheses(
    overview: AccountOverview, posts: list[PostRecord], benchmarks: dict
) -> list[tuple[str, str, str]]:
    """Generate data-driven hypotheses."""
    hypotheses = []

    # Hypothesis 1: FYP-driven growth
    fyp = overview.traffic_sources.get("fyp", 0) or overview.traffic_sources.get("おすすめ", 0)
    if fyp > 90:
        hypotheses.append((
            "FYP algorithm is the primary growth driver — content quality matters more than followers",
            f"FYP accounts for {fyp:.1f}% of traffic, indicating organic discovery is strong",
            "Continue optimizing for watch time and completion rate to maintain FYP distribution",
        ))
    elif fyp > 0:
        hypotheses.append((
            "FYP distribution could be improved",
            f"FYP is at {fyp:.1f}% — below the 90%+ target for maximum reach",
            "Focus on hook strength in the first 2 seconds and increase video pacing",
        ))

    # Hypothesis 2: Search-driven content demand
    if overview.search_queries:
        top_query = overview.search_queries[0].get("query", "")
        hypotheses.append((
            f"Users are searching for \"{top_query}\" — content addressing this directly may perform well",
            f"Search query \"{top_query}\" accounts for {overview.search_queries[0].get('pct', 0):.1f}% of search traffic",
            "Create a video specifically targeting this search intent and compare performance",
        ))

    # Hypothesis 3: Engagement vs views
    if overview.views > 0:
        er = (overview.likes + overview.comments + overview.shares) / overview.views
        if er > 0.05:
            hypotheses.append((
                "High engagement rate suggests audience finds content valuable — focus on reach expansion",
                f"Overall engagement rate is {er:.1%}, above the 5% benchmark",
                "Test posting at different times to reach more English-speaking users (US/UK prime time)",
            ))
        else:
            hypotheses.append((
                "Engagement rate has room for improvement — content hook or CTA may need strengthening",
                f"Overall engagement rate is {er:.1%}, below the 5% benchmark",
                "Add a clear CTA (e.g., 'Follow for daily kanji') and test different hook styles",
            ))

    # Hypothesis 4: Profile conversion
    if overview.views > 0 and overview.profile_views > 0:
        pvr = overview.profile_views / overview.views
        if pvr < 0.01:
            hypotheses.append((
                "Low profile visit rate — viewers enjoy content but don't explore the account",
                f"Profile visit rate is {pvr:.2%}, below 1% benchmark",
                "Add 'Check out my profile for more kanji' in video or caption to drive profile visits",
            ))

    # Ensure at least 3 hypotheses
    if len(hypotheses) < 3:
        hypotheses.append((
            "Early-stage account: focus on consistency and volume over optimization",
            "Account is in growth phase with limited data points",
            "Post consistently for 30 days, then re-evaluate with more data",
        ))

    return hypotheses[:5]


def _generate_actions(
    overview: AccountOverview, posts: list[PostRecord], benchmarks: dict
) -> list[str]:
    """Generate concrete action items for the next video."""
    actions = []

    # Posting time optimization
    actions.append(
        "Post between 6-9 PM EST (US prime time) to maximize English-speaking audience reach"
    )

    # Search query alignment
    if overview.search_queries:
        top_q = overview.search_queries[0].get("query", "")
        actions.append(
            f"Incorporate keywords related to \"{top_q}\" in caption and hashtags"
        )

    # Engagement boosters
    actions.append(
        "Include a question or CTA in the last 3 seconds (e.g., 'Can you guess the next one?')"
    )

    # Hashtag strategy
    actions.append(
        "Use hashtags: #learnjapanesewithme #kanjilearning #japaneseforbeginners #japantravel"
    )

    # Content format
    if posts:
        avg_er = sum(p.engagement_rate for p in posts) / len(posts)
        if avg_er > 0.05:
            actions.append("Current format works well — maintain 3-clip × 9s structure")
        else:
            actions.append(
                "Test a stronger hook in the first clip (start with the most visually striking kanji)"
            )

    return actions[:5]


def _check_target_audience(audience: dict) -> str:
    """Check if we're reaching the target audience (English-speaking countries)."""
    countries = audience.get("countries", {})
    if not countries:
        return ""

    english_countries = {"US", "GB", "CA", "AU", "NZ", "IE", "United States",
                         "United Kingdom", "Canada", "Australia", "New Zealand"}
    english_pct = sum(
        pct for country, pct in countries.items() if country in english_countries
    )
    japan_pct = countries.get("JP", 0) or countries.get("Japan", 0)

    if japan_pct > 50:
        return (
            f"WARNING: {japan_pct:.0f}% of viewers are from Japan. "
            "Consider adjusting hashtags and posting time to reach more English-speaking audiences."
        )
    elif english_pct > 50:
        return f"On target: {english_pct:.0f}% of viewers are from English-speaking countries."
    else:
        return (
            f"English-speaking audience is {english_pct:.0f}%. "
            "Room to grow — optimize hashtags for English search terms."
        )


def save_report(report: str, data_dir: Path) -> Path:
    """Save a report to the reports directory."""
    reports_dir = data_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    path = reports_dir / filename
    with open(path, "w", encoding="utf-8") as f:
        f.write(report)
    return path


def load_latest_snapshot(data_dir: Path, platform: str = "tiktok") -> Optional[SnapshotData]:
    """Load the most recent snapshot for a platform."""
    raw_dir = data_dir / "raw"
    if not raw_dir.exists():
        return None

    pattern = f"*_{platform}.json"
    files = sorted(raw_dir.glob(pattern), reverse=True)
    if not files:
        # Try without platform suffix
        files = sorted(raw_dir.glob("*.json"), reverse=True)
        files = [f for f in files if platform in f.name]

    if not files:
        return None

    return SnapshotData.load(files[0])
