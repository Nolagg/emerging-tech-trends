# Emerging Tech Trends

A Python-based scanner that aggregates public sources for emerging technology topics and compiles a clean, daily Markdown briefing report.

## Features

- **Multi-source aggregation**: Scans RSS feeds, Hacker News, YouTube channels, Substack newsletters, and custom feeds.
- **Trend extraction**: Automatically surfaces configured keywords and frequently-mentioned terms across sources.
- **Configurable**: Easily add or remove sources via a simple `config.yaml` file.
- **Markdown output**: Generates a daily briefing report in Markdown format, perfect for reading, sharing, or publishing.

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/Nolagg/emerging-tech-trends.git
   cd emerging-tech-trends
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Configuration

The scanner is driven by `config.yaml`. You can customize it to track the sources you care about.

### Adding Sources

Open `config.yaml` and add your sources under the appropriate sections:

- **Tech News (`tech_news_rss`)**: Add any publication with an RSS/Atom feed.
- **Hacker News (`hacker_news`)**: Configure the number of top/best/new stories to fetch.
- **YouTube Channels (`youtube_channels`)**: Add channel URLs (e.g., `https://www.youtube.com/@mkbhd`). The scanner automatically resolves the channel ID and fetches its RSS feed.
- **Substack (`substacks`)**: Add Substack publication URLs. The scanner automatically appends `/feed`.
- **LinkedIn (`linkedin_profiles`)**: Add LinkedIn profile URLs. Since LinkedIn doesn't provide public RSS feeds, these are included as reference links in the report. If you use a third-party RSS bridge (like RSSHub), you can provide the feed URL via the `rss` key.
- **Custom Feeds (`custom_feeds`)**: A catch-all for any other RSS/Atom feeds (e.g., company engineering blogs, research labs).

### Trend Keywords

Under the `trend_keywords` section in `config.yaml`, list the topics you want to monitor (e.g., "AI agent", "quantum", "robotics"). If a keyword appears in multiple items across different sources, it will be highlighted in the "Emerging Themes" section at the top of the daily report.

## Usage

Run the scanner manually:

```bash
python main.py
```

This will read `config.yaml`, scan all configured sources, and generate a report in the `reports/` directory (e.g., `reports/2026-04-24.md`).

### Command-line Options

- `--config <path>`: Use a different configuration file.
- `--output-dir <path>`: Override the output directory for reports.
- `--dry-run`: Print the report to the console without saving it to a file.
- `--verbose`: Enable debug logging.

## Automation / Scheduling

To generate a daily briefing automatically, you can set up a cron job or use GitHub Actions.

### Using Cron (Linux/macOS)

Open your crontab:
```bash
crontab -e
```

Add an entry to run the script every day at 8:00 AM:
```cron
0 8 * * * cd /path/to/emerging-tech-trends && /path/to/python main.py
```

### Using GitHub Actions

You can create a `.github/workflows/daily-scan.yml` file to run the script automatically and commit the report back to the repository or email it to yourself.

## License

MIT License
