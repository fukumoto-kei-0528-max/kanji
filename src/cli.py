"""CLI entry point for kanji-analytics."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import click
import yaml

from .analyzer import analyze, load_latest_snapshot, save_report
from .models import SnapshotData
from .scraper.instagram import prompt_instagram_entry
from .scraper.tiktok import (
    create_snapshot_from_csv,
    create_snapshot_from_manual,
    parse_tiktok_csv,
)
from .suggester import (
    format_suggestions,
    load_posted_kanji,
    save_posted_kanji,
    suggest_themes,
)


def _load_config(config_path: str) -> dict:
    """Load config from YAML file."""
    path = Path(config_path)
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def _get_data_dir(config: dict) -> Path:
    """Get data directory from config."""
    data_dir = Path(config.get("paths", {}).get("data_dir", "data"))
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


@click.group()
@click.option(
    "--config",
    "config_path",
    default="config.yaml",
    help="Path to config file.",
    type=click.Path(),
)
@click.pass_context
def cli(ctx: click.Context, config_path: str) -> None:
    """Kanji Hacks SNS Analytics Tool.

    Analyze TikTok and Instagram performance data and generate
    content theme suggestions for the next video.
    """
    ctx.ensure_object(dict)
    ctx.obj["config"] = _load_config(config_path)
    ctx.obj["data_dir"] = _get_data_dir(ctx.obj["config"])


@cli.command()
@click.argument("csv_file", type=click.Path(exists=True), required=False)
@click.option(
    "--json-file",
    type=click.Path(exists=True),
    help="Import from a JSON file (manual data format).",
)
@click.option(
    "--platform",
    type=click.Choice(["tiktok", "instagram"]),
    default="tiktok",
    help="Platform to scrape.",
)
@click.option(
    "--overview-csv",
    type=click.Path(exists=True),
    help="Path to TikTok overview CSV (optional).",
)
@click.pass_context
def scrape(
    ctx: click.Context,
    csv_file: str | None,
    json_file: str | None,
    platform: str,
    overview_csv: str | None,
) -> None:
    """Import SNS data from CSV, JSON, or manual input.

    For TikTok: provide a CSV exported from TikTok Studio.
    For Instagram: enter data interactively.

    Examples:
      kanji-analytics scrape data.csv
      kanji-analytics scrape --json-file data.json
      kanji-analytics scrape --platform instagram
    """
    data_dir = ctx.obj["data_dir"]

    if platform == "instagram" and not csv_file and not json_file:
        # Interactive Instagram input
        snapshot = prompt_instagram_entry()
    elif json_file:
        # JSON import
        with open(json_file, encoding="utf-8") as f:
            data = json.load(f)
        snapshot = create_snapshot_from_manual(data)
        click.echo(f"Loaded data from {json_file}")
    elif csv_file:
        # CSV import
        snapshot = create_snapshot_from_csv(csv_file, overview_csv=overview_csv)
        click.echo(f"Parsed {len(snapshot.posts)} posts from {csv_file}")
    else:
        click.echo(
            "Error: Provide a CSV file, --json-file, or use --platform instagram for manual input.",
            err=True,
        )
        sys.exit(1)

    # Save snapshot
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    raw_dir = data_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    save_path = raw_dir / f"{timestamp}_{platform}.json"
    snapshot.save(save_path)
    click.echo(f"Data saved to {save_path}")

    # Update posted kanji
    all_kanji = []
    for post in snapshot.posts:
        all_kanji.extend(post.kanji_theme)
    if all_kanji:
        save_posted_kanji(all_kanji, data_dir)
        click.echo(f"Updated posted kanji list: {', '.join(set(all_kanji))}")


@cli.command()
@click.option(
    "--platform",
    type=click.Choice(["tiktok", "instagram", "all"]),
    default="all",
    help="Platform to analyze.",
)
@click.option("--save/--no-save", default=True, help="Save report to file.")
@click.pass_context
def analyze_cmd(ctx: click.Context, platform: str, save: bool) -> None:
    """Analyze imported SNS data and generate a performance report."""
    data_dir = ctx.obj["data_dir"]
    config = ctx.obj["config"]

    platforms = ["tiktok", "instagram"] if platform == "all" else [platform]
    found_any = False

    for plat in platforms:
        snapshot = load_latest_snapshot(data_dir, plat)
        if snapshot is None:
            click.echo(f"No {plat} data found. Run 'kanji-analytics scrape' first.")
            continue

        found_any = True
        report = analyze(snapshot, config)
        click.echo(report)

        if save:
            path = save_report(report, data_dir)
            click.echo(f"\nReport saved to {path}")

    if not found_any:
        click.echo("No data found for any platform. Import data first with 'scrape'.")
        sys.exit(1)


# Register 'analyze' as the command name (not 'analyze-cmd')
analyze_cmd.name = "analyze"


@cli.command()
@click.option("--count", default=3, help="Number of kanji to suggest.", show_default=True)
@click.option(
    "--accept/--no-accept",
    default=False,
    help="Accept suggestions and add kanji to posted list.",
)
@click.pass_context
def suggest(ctx: click.Context, count: int, accept: bool) -> None:
    """Suggest kanji themes for the next video based on analytics."""
    data_dir = ctx.obj["data_dir"]
    config = ctx.obj["config"]

    # Try to load latest snapshot for context
    snapshot = load_latest_snapshot(data_dir, "tiktok")
    if snapshot is None:
        snapshot = load_latest_snapshot(data_dir, "instagram")

    summary = ""
    if snapshot:
        overview = snapshot.overview
        summary = (
            f"Views: {overview.views:,} | "
            f"Engagement: {(overview.likes + overview.comments + overview.shares) / max(overview.views, 1):.1%} | "
            f"FYP: {overview.traffic_sources.get('fyp', 'N/A')}%"
        )

    suggestions = suggest_themes(snapshot, data_dir, count=count, config=config)
    output = format_suggestions(suggestions, analysis_summary=summary)
    click.echo(output)

    if accept:
        new_kanji = [s.character for s in suggestions if s.character]
        if new_kanji:
            save_posted_kanji(new_kanji, data_dir)
            click.echo(f"Added to posted kanji: {', '.join(new_kanji)}")


@cli.command()
@click.option(
    "--platform",
    type=click.Choice(["tiktok", "instagram", "all"]),
    default="tiktok",
    help="Platform to analyze.",
)
@click.option("--count", default=3, help="Number of kanji to suggest.", show_default=True)
@click.pass_context
def run(ctx: click.Context, platform: str, count: int) -> None:
    """Run full pipeline: analyze latest data and suggest themes.

    This is the main command for daily use. Import data first with 'scrape',
    then use 'run' to analyze and get suggestions.
    """
    data_dir = ctx.obj["data_dir"]
    config = ctx.obj["config"]

    platforms = ["tiktok", "instagram"] if platform == "all" else [platform]
    latest_snapshot = None

    for plat in platforms:
        snapshot = load_latest_snapshot(data_dir, plat)
        if snapshot is None:
            click.echo(f"No {plat} data found. Skipping.")
            continue

        report = analyze(snapshot, config)
        click.echo(report)

        path = save_report(report, data_dir)
        click.echo(f"Report saved to {path}\n")

        if latest_snapshot is None:
            latest_snapshot = snapshot

    # Theme suggestions
    click.echo("")
    summary = ""
    if latest_snapshot:
        overview = latest_snapshot.overview
        summary = (
            f"Views: {overview.views:,} | "
            f"Engagement: {(overview.likes + overview.comments + overview.shares) / max(overview.views, 1):.1%}"
        )

    suggestions = suggest_themes(latest_snapshot, data_dir, count=count, config=config)
    output = format_suggestions(suggestions, analysis_summary=summary)
    click.echo(output)


@cli.command()
@click.pass_context
def status(ctx: click.Context) -> None:
    """Show current data status and posted kanji."""
    data_dir = ctx.obj["data_dir"]

    click.echo("=== Kanji Hacks Analytics Status ===\n")

    # Check for data files
    raw_dir = data_dir / "raw"
    if raw_dir.exists():
        files = sorted(raw_dir.glob("*.json"))
        click.echo(f"Data files: {len(files)}")
        for f in files[-5:]:
            click.echo(f"  {f.name}")
    else:
        click.echo("Data files: none")

    # Posted kanji
    posted = load_posted_kanji(data_dir)
    click.echo(f"\nPosted kanji ({len(posted)}): {', '.join(posted) if posted else 'none'}")

    # Reports
    reports_dir = data_dir / "reports"
    if reports_dir.exists():
        reports = sorted(reports_dir.glob("*.txt"))
        click.echo(f"\nReports: {len(reports)}")
        for r in reports[-3:]:
            click.echo(f"  {r.name}")
    else:
        click.echo("\nReports: none")


if __name__ == "__main__":
    cli()
