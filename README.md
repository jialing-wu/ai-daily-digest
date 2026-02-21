# 📬 AI Daily Digest

**Get personalized news briefings and academic paper summaries delivered to your inbox every morning — powered by AI.**

Zero coding required. Just edit one config file, set up 3 API keys, and you're done.

## What You'll Get

Every morning, you'll receive beautifully formatted emails with:

- **📰 News Digest** — AI-curated news from RSS feeds in your field, summarized in your preferred language with source links
- **📄 Paper Digest** — Academic paper recommendations from journals you choose, with AI-generated summaries explaining the research question, methods, findings, and relevance to your work

Everything runs automatically via GitHub Actions. No server needed.

## Cost

| Service | Cost |
|---------|------|
| GitHub Actions | Free (2,000 min/month for private repos) |
| Claude API | ~$1–3/month |
| Resend Email | Free (3,000 emails/month) |

## Quick Start (15 minutes)

### Step 1: Fork This Repo

Click the **Fork** button at the top right of this page.

### Step 2: Get Your API Keys

1. **Claude API Key** — Sign up at [console.anthropic.com](https://console.anthropic.com), create an API key
2. **Resend API Key** — Sign up at [resend.com](https://resend.com), create an API key
3. **Your Email** — The email address where you want to receive digests

### Step 3: Add Secrets to GitHub

Go to your forked repo → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

Add these three secrets:

| Secret Name | Value |
|-------------|-------|
| `ANTHROPIC_API_KEY` | Your Claude API key |
| `RESEND_API_KEY` | Your Resend API key |
| `RECIPIENT_EMAIL` | Your email address |

### Step 4: Edit the Config

Open `config.yaml` and customize it for your field. The file is heavily commented — just follow the examples.

```yaml
# Example: A climate policy researcher
news:
  language: "English"
  count: 10
  categories:
    Global News:
      - name: "Reuters Climate"
        url: "https://www.reuters.com/arc/outboundfeeds/taxonomy/topic/climate-environment/?outputType=xml"
      # ... add your RSS feeds

papers:
  digests:
    - name: "Climate Policy"
      count: 8
      schedule: "0 12 * * *"  # UTC time
      journals:
        Core Journals:
          - name: "Nature Climate Change"
            url: "https://www.nature.com/nclimate.rss"
          # ... add your journals
```

### Step 5: Test It

Go to **Actions** tab → select a workflow → click **Run workflow**.

Check your email. If it works, you're all set — it will run automatically every day.

## Configuration Guide

All settings are in **`config.yaml`**. Here's what you can customize:

### News Digest

| Field | Description | Example |
|-------|-------------|---------|
| `language` | Output language | `"English"`, `"Chinese"`, `"Spanish"` |
| `count` | Number of news items per email | `10` |
| `schedule` | Cron schedule (UTC) | `"0 11 * * *"` = 6AM ET |
| `style` | Summary style | `"brief"` (2-3 sentences) or `"detailed"` (paragraph) |
| `categories` | Groups of RSS feeds | See config file |
| `keywords` | Optional relevance filter | `["climate", "energy", "policy"]` |

### Paper Digest

You can set up **multiple paper digests** (e.g., one for your core field, one for methods). Each digest gets its own email.

| Field | Description | Example |
|-------|-------------|---------|
| `name` | Digest name (appears in email subject) | `"Climate Policy"` |
| `count` | Papers per email | `8` |
| `schedule` | Cron schedule (UTC) | `"0 12 * * *"` |
| `color` | Email theme color | `"orange"`, `"blue"`, `"purple"`, `"green"` |
| `journals` | Grouped journal RSS feeds | See config file |
| `priority_journals` | Journals to feature first | `["Nature Climate Change"]` |
| `research_context` | Your background for AI to personalize relevance | See config file |

### Research Context

This is how the AI personalizes the "Relevance to Your Work" section for each paper:

```yaml
research_context:
  role: "PhD student in Environmental Economics at UC Berkeley"
  topics:
    - "Carbon pricing mechanisms and emissions trading"
    - "Climate policy modeling using IAMs"
    - "Energy transition in developing economies"
  current_projects:
    - "Dissertation on carbon border adjustment mechanisms"
    - "Working paper on ETS effectiveness in EU vs China"
  methods:
    - "Econometrics, difference-in-differences, synthetic control"
    - "CGE modeling, input-output analysis"
```

## How It Works

```
GitHub Actions (cron schedule)
    │
    ▼
Python script fetches RSS feeds (feedparser)
    │
    ▼
Deduplication (cross-day + cross-source)
    │
    ▼
Claude API generates summaries
    │
    ▼
HTML email built and sent via Resend
    │
    ▼
History file committed back to repo
```

## File Structure

```
ai-daily-digest/
├── config.yaml              ← Edit this file (your only task)
├── news_digest.py           ← News digest script
├── paper_digest.py          ← Paper digest script  
├── digest_utils.py          ← Shared utilities
├── setup_workflows.py       ← Auto-generates workflow files from config
├── requirements.txt         ← Python dependencies
├── sent_news.json           ← Auto-generated dedup history
├── sent_papers_*.json       ← Auto-generated dedup history
├── .github/workflows/
│   ├── news.yml             ← Auto-generated
│   ├── papers_*.yml         ← Auto-generated
│   └── setup.yml            ← Generates workflows from config
└── README.md
```

## FAQ

**Can I receive emails in any language?**
Yes. Set `language` in config to any language (English, Chinese, Spanish, Japanese, etc.)

**What if an RSS feed goes down?**
The script skips failed feeds and continues with the rest. No interruption.

**What if there aren't enough new papers?**
The system automatically backfills from older unread papers to meet your daily count.

**Can I add feeds that don't have RSS?**
Most academic journals have RSS feeds. If not, you can add CrossRef API sources — see the config file for examples.

**The workflows are conflicting on git push?**
Each workflow includes `git pull --rebase` before pushing. Make sure your schedules are at least 10 minutes apart.

**Can I use GPT-4 instead of Claude?**
The current code uses the Claude API, but you can modify `digest_utils.py` to use any LLM API.

## Finding RSS Feeds

Here are some tips for finding RSS feeds for your field:

- **Academic journals (Wiley):** `https://onlinelibrary.wiley.com/action/showFeed?jc=JOURNAL_CODE&type=etoc&feed=rss`
- **Taylor & Francis:** `https://www.tandfonline.com/feed/rss/JOURNAL_CODE`
- **Springer/Nature:** `https://link.springer.com/search.rss?search-within=Journal&facet-journal-id=JOURNAL_ID&query=`
- **arXiv:** `https://rss.arxiv.org/rss/cs.AI` (replace cs.AI with your category)
- **Purdue e-Pubs:** `https://docs.lib.purdue.edu/JOURNAL/recent.rss`
- **News sites:** Most major outlets have RSS — Google "[site name] RSS feed"

## License

MIT — use it however you want.

## Credits

Built with [Claude](https://claude.ai) by Anthropic, [GitHub Actions](https://github.com/features/actions), [feedparser](https://feedparser.readthedocs.io/), and [Resend](https://resend.com).
