"""Output formatters for ranked conferences."""

import csv
import json
from io import StringIO

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..models import RankedConference


class OutputFormatter:
    """Format ranked conferences for output."""

    def __init__(self, console: Console | None = None) -> None:
        self.console = console or Console()

    def format_table(self, conferences: list[RankedConference], limit: int = 20) -> None:
        """Output rich terminal table.

        Args:
            conferences: List of ranked conferences
            limit: Maximum number to display
        """
        table = Table(title="Recommended Conferences", show_lines=True)

        table.add_column("Rank", justify="right", style="cyan", no_wrap=True)
        table.add_column("Conference", style="bold", max_width=35)
        table.add_column("Deadline", style="yellow", no_wrap=True)
        table.add_column("CORE", justify="center", no_wrap=True)
        table.add_column("Match", justify="right", style="green", no_wrap=True)
        table.add_column("Score", justify="right", style="magenta", no_wrap=True)
        table.add_column("Submit", max_width=25)
        table.add_column("Format", max_width=15)

        for i, rc in enumerate(conferences[:limit], 1):
            conf = rc.conference

            # Format deadline
            deadline = (
                conf.submission_deadline.strftime("%Y-%m-%d") if conf.submission_deadline else "TBD"
            )

            # Format CORE rank with color
            core_colors = {
                "A*": "[bold green]A*[/]",
                "A": "[green]A[/]",
                "B": "[yellow]B[/]",
                "C": "[dim]C[/]",
                "Unranked": "[dim]-[/]",
            }
            core = core_colors.get(conf.core_rank.value, "-")

            # Match percentage
            match_pct = f"{rc.relevance.topic_match * 100:.0f}%"

            # Combined score
            score = f"{rc.combined_score:.2f}"

            # Submission URL (truncated)
            submit_url = conf.submission_url or conf.website_url or "-"
            if len(submit_url) > 25:
                submit_url = submit_url[:22] + "..."

            # Format info
            format_info = "-"
            if conf.formatting:
                parts = []
                if conf.formatting.template != "Unknown":
                    parts.append(conf.formatting.template)
                if conf.formatting.page_limit:
                    parts.append(f"{conf.formatting.page_limit}pp")
                format_info = ", ".join(parts) if parts else "-"

            # Conference name (truncated)
            conf_display = f"[bold]{conf.acronym}[/]\n{conf.name[:30]}"
            if len(conf.name) > 30:
                conf_display += "..."

            table.add_row(
                str(i),
                conf_display,
                deadline,
                core,
                match_pct,
                score,
                submit_url,
                format_info,
            )

        self.console.print(table)

        # Print detailed info for top results
        if conferences:
            self.console.print("\n[bold]Top Match Details:[/]")
            for rc in conferences[: min(3, len(conferences))]:
                self._print_detail_panel(rc)

    def _print_detail_panel(self, rc: RankedConference) -> None:
        """Print detailed panel for a ranked conference."""
        conf = rc.conference

        # Build detail text
        lines = [f"[bold]{conf.acronym}[/]: {rc.relevance.reasoning}"]

        if rc.relevance.matched_topics:
            topics = ", ".join(rc.relevance.matched_topics[:5])
            lines.append(f"Matched topics: {topics}")

        if conf.submission_url:
            lines.append(f"Submit: {conf.submission_url}")
        elif conf.website_url:
            lines.append(f"Website: {conf.website_url}")

        if conf.formatting and conf.formatting.template != "Unknown":
            format_parts = [f"{conf.formatting.template} style"]
            if conf.formatting.page_limit:
                limit_str = f"{conf.formatting.page_limit} pages"
                if conf.formatting.page_limit_type == "references_excluded":
                    limit_str += " (excl. references)"
                format_parts.append(limit_str)
            if conf.formatting.anonymized:
                format_parts.append("double-blind")
            if conf.formatting.file_format:
                format_parts.append(f"{conf.formatting.file_format} only")
            lines.append(f"Format: {', '.join(format_parts)}")

            if conf.formatting.template_url:
                lines.append(f"Template: {conf.formatting.template_url}")

        # Determine border style based on score
        if rc.combined_score > 0.7:
            border_style = "green"
        elif rc.combined_score > 0.5:
            border_style = "yellow"
        else:
            border_style = "dim"

        self.console.print(
            Panel(
                "\n".join(lines),
                title=f"Score: {rc.combined_score:.2f}",
                border_style=border_style,
            )
        )

    def format_json(self, conferences: list[RankedConference]) -> str:
        """Output as JSON.

        Args:
            conferences: List of ranked conferences

        Returns:
            JSON string
        """
        data = []

        for i, rc in enumerate(conferences, 1):
            conf = rc.conference

            entry = {
                "rank": i,
                "event_id": conf.event_id,
                "name": conf.name,
                "acronym": conf.acronym,
                "wikicfp_url": conf.wikicfp_url,
                "website_url": conf.website_url,
                "submission_url": conf.submission_url,
                "deadline": (
                    conf.submission_deadline.isoformat() if conf.submission_deadline else None
                ),
                "notification": (
                    conf.notification_date.isoformat() if conf.notification_date else None
                ),
                "conference_start": (
                    conf.conference_start.isoformat() if conf.conference_start else None
                ),
                "conference_end": (
                    conf.conference_end.isoformat() if conf.conference_end else None
                ),
                "location": conf.location,
                "categories": conf.categories,
                "core_rank": conf.core_rank.value,
                "topics": conf.topics,
                "relevance": {
                    "topic_match": rc.relevance.topic_match,
                    "reasoning": rc.relevance.reasoning,
                    "matched_topics": rc.relevance.matched_topics,
                    "confidence": rc.relevance.confidence,
                    "analyzed": rc.relevance.analyzed,
                },
                "scores": {
                    "deadline": rc.deadline_score,
                    "tier": rc.tier_score,
                    "combined": rc.combined_score,
                },
            }

            if conf.formatting:
                entry["formatting"] = {
                    "template": conf.formatting.template,
                    "page_limit": conf.formatting.page_limit,
                    "page_limit_type": conf.formatting.page_limit_type,
                    "format_type": conf.formatting.format_type,
                    "anonymized": conf.formatting.anonymized,
                    "template_url": conf.formatting.template_url,
                    "file_format": conf.formatting.file_format,
                    "abstract_limit": conf.formatting.abstract_limit,
                }

            data.append(entry)

        return json.dumps(data, indent=2)

    def format_csv(self, conferences: list[RankedConference]) -> str:
        """Output as CSV.

        Args:
            conferences: List of ranked conferences

        Returns:
            CSV string
        """
        output = StringIO()
        writer = csv.writer(output)

        # Header
        writer.writerow(
            [
                "Rank",
                "Acronym",
                "Name",
                "Deadline",
                "CORE",
                "Topic Match",
                "Combined Score",
                "Submission URL",
                "Website URL",
                "Template",
                "Page Limit",
                "Reasoning",
            ]
        )

        for i, rc in enumerate(conferences, 1):
            conf = rc.conference

            template = conf.formatting.template if conf.formatting else ""
            page_limit = conf.formatting.page_limit if conf.formatting else ""

            writer.writerow(
                [
                    i,
                    conf.acronym,
                    conf.name,
                    (conf.submission_deadline.isoformat() if conf.submission_deadline else ""),
                    conf.core_rank.value,
                    f"{rc.relevance.topic_match:.2f}",
                    f"{rc.combined_score:.2f}",
                    conf.submission_url or "",
                    conf.website_url or "",
                    template,
                    page_limit,
                    rc.relevance.reasoning[:100],
                ]
            )

        return output.getvalue()
