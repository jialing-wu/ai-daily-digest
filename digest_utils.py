"""
Shared utility functions for AI Daily Digest.
Handles: RSS fetching, deduplication, AI summarization, email sending.
"""

import feedparser
import os
import json
import re
import time
import hashlib
import yaml
import resend
from datetime import datetime, timezone
from anthropic import Anthropic

# Load config
with open("config.yaml", "r") as f:
    CONFIG = yaml.safe_load(f)

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
RESEND_API_KEY = os.environ.get("RESEND_API_KEY")
RECIPIENT_EMAIL = os.environ.get("RECIPIENT_EMAIL")
LANGUAGE = CONFIG["general"]["language"]


# ============================================================
# History (Deduplication)
# ============================================================

def load_history(filepath: str) -> set:
    """Load previously sent item IDs."""
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            data = json.load(f)
            return set(data.get("sent_ids", []))
    return set()


def save_history(sent_ids: set, filepath: str, max_items: int = 1000):
    """Save sent item IDs (keep only recent ones)."""
    ids_list = list(sent_ids)
    if len(ids_list) > max_items:
        ids_list = ids_list[-max_items:]
    with open(filepath, "w") as f:
        json.dump({"sent_ids": ids_list, "updated": datetime.now(timezone.utc).isoformat()}, f)


def generate_id(title: str, link: str) -> str:
    """Generate a unique ID for an article/paper."""
    raw = f"{title.strip().lower()}|{link.strip().lower()}"
    return hashlib.md5(raw.encode()).hexdigest()


# ============================================================
# RSS Fetching
# ============================================================

def fetch_feeds(category: str, feeds: list) -> list:
    """Fetch articles from a list of RSS feeds."""
    articles = []
    for feed_info in feeds:
        try:
            feed = feedparser.parse(feed_info["url"])
            for entry in feed.entries[:100]:
                title = entry.get("title", "").strip()
                if not title:
                    continue
                link = entry.get("link", "")
                summary = entry.get("summary", entry.get("description", ""))
                summary = re.sub(r'<[^>]+>', '', summary)[:800]

                published = None
                if hasattr(entry, "published_parsed") and entry.published_parsed:
                    published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
                    published = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)

                authors = ""
                if hasattr(entry, "author"):
                    authors = entry.author
                elif hasattr(entry, "authors"):
                    authors = ", ".join([a.get("name", "") for a in entry.authors[:5]])

                articles.append({
                    "id": generate_id(title, link),
                    "source": feed_info["name"],
                    "title": title,
                    "authors": authors,
                    "link": link,
                    "summary": summary,
                    "published": published.isoformat() if published else "Unknown",
                    "category": category,
                })
        except Exception as e:
            print(f"  [WARN] Failed to fetch {feed_info['name']}: {e}")
    return articles


# ============================================================
# Deduplication
# ============================================================

def deduplicate_cross_source(articles_by_category: dict) -> dict:
    """Remove duplicate articles across different sources (same-day)."""
    def normalize(title):
        stop = {"the", "a", "an", "in", "on", "at", "to", "for", "of", "and",
                "is", "are", "was", "were", "has", "have", "had", "be", "been",
                "with", "from", "by", "as", "it", "its", "that", "this", "or",
                "but", "not", "no", "will", "can", "may", "said", "says", "new"}
        words = re.sub(r'[^\w\s]', '', title.lower()).split()
        return {w for w in words if w not in stop and len(w) > 2}

    def is_dup(t1, t2):
        w1, w2 = normalize(t1), normalize(t2)
        if not w1 or not w2:
            return False
        overlap = w1 & w2
        shorter = min(len(w1), len(w2))
        return len(overlap) / shorter >= 0.5 if shorter > 0 else False

    seen = []
    result = {}
    for cat, articles in articles_by_category.items():
        result[cat] = []
        for a in articles:
            if not any(is_dup(a["title"], s) for s in seen):
                result[cat].append(a)
                seen.append(a["title"])
    return result


def remove_sent(articles: list, sent_ids: set) -> tuple:
    """Split articles into new and old (already sent)."""
    new = [a for a in articles if a["id"] not in sent_ids]
    old = [a for a in articles if a["id"] in sent_ids]
    return new, old


# ============================================================
# Selection
# ============================================================

def select_papers(all_papers: list, sent_ids: set, count: int, priority_sources: list = None) -> list:
    """Select papers with priority + backfill logic."""
    new, old = remove_sent(all_papers, sent_ids)
    print(f"   New: {len(new)}, Already sent: {len(old)}")

    selected = _pick(new, count, priority_sources)

    if len(selected) < count:
        need = count - len(selected)
        used_ids = {p["id"] for p in selected}
        pool = [p for p in old if p["id"] not in used_ids]
        if pool:
            print(f"   ⚠️ Not enough new papers, backfilling {need} from archive")
            selected.extend(_pick(pool, need, priority_sources))

    print(f"   Selected: {len(selected)}")
    return selected[:count]


def _pick(pool: list, count: int, priority_sources: list = None) -> list:
    if not pool:
        return []
    if priority_sources:
        pri = [p for p in pool if any(s in p["source"] for s in priority_sources)]
        rest = [p for p in pool if not any(s in p["source"] for s in priority_sources)]
        max_pri = min(len(pri), count // 2 + 1)
        sel = pri[:max_pri]
        remaining = count - len(sel)
        if remaining > 0:
            sel.extend(_balanced_select(rest, remaining))
        return sel[:count]
    return _balanced_select(pool, count)


def _balanced_select(papers: list, count: int) -> list:
    """Round-robin selection across categories."""
    by_cat = {}
    for p in papers:
        by_cat.setdefault(p["category"], []).append(p)

    selected = []
    cats = list(by_cat.keys())
    idx = 0
    while len(selected) < count and any(by_cat.values()):
        cat = cats[idx % len(cats)]
        if by_cat[cat]:
            selected.append(by_cat[cat].pop(0))
        idx += 1
        if all(len(v) == 0 for v in by_cat.values()):
            break
    return selected[:count]


def filter_by_keywords(papers: list, keywords: list) -> list:
    """Filter papers by keywords (only applies to arXiv/preprint sources)."""
    if not keywords:
        return papers
    result = []
    for p in papers:
        text = (p["title"] + " " + p["summary"]).lower()
        if "arXiv" in p["source"] or "arxiv" in p["source"].lower():
            if any(kw.lower() in text for kw in keywords):
                result.append(p)
        else:
            result.append(p)
    return result


# ============================================================
# AI Summarization
# ============================================================

def ai_summarize(items: list, system_prompt: str) -> str:
    """Call Claude API to generate summaries."""
    client = Anthropic(api_key=ANTHROPIC_API_KEY)
    max_retries = 5
    for attempt in range(max_retries):
        try:
            message = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=8000,
                messages=[{"role": "user", "content": system_prompt}]
            )
            return message.content[0].text
        except Exception as e:
            print(f"   [WARN] API attempt {attempt + 1} failed: {e}")
            if attempt < max_retries - 1:
                time.sleep(10 * (attempt + 1))
    return "<p>⚠️ AI summary generation failed. Please check API key and try again.</p>"


# ============================================================
# Email
# ============================================================

def send_email(html: str, subject: str, tag: str = "digest"):
    """Send email via Resend."""
    resend.api_key = RESEND_API_KEY
    params = {
        "from": "AI Daily Digest <digest@resend.dev>",
        "to": [RECIPIENT_EMAIL],
        "subject": subject,
        "html": html,
        "tags": [{"name": "category", "value": tag}],
    }
    result = resend.Emails.send(params)
    print(f"   ✅ Email sent: {result.get('id', 'OK')}")


# ============================================================
# Config Helpers
# ============================================================

def get_research_context() -> dict:
    """Get research context from config."""
    return CONFIG.get("research_context", {})


def build_context_string() -> str:
    """Build a natural language description of research context."""
    ctx = get_research_context()
    if not ctx:
        return ""

    parts = []
    if ctx.get("role"):
        parts.append(f"Role: {ctx['role']}")
    if ctx.get("topics"):
        parts.append(f"Research topics: {', '.join(ctx['topics'])}")
    if ctx.get("current_projects"):
        parts.append(f"Current projects: {'; '.join(ctx['current_projects'])}")
    if ctx.get("methods"):
        parts.append(f"Methods: {', '.join(ctx['methods'])}")
    return "\n".join(parts)


# ============================================================
# Email Color Themes
# ============================================================

COLOR_THEMES = {
    "orange": {
        "gradient": "linear-gradient(135deg, #7c2d12, #c2410c, #ea580c)",
        "bg": "#faf8f5",
        "accent": "#c2410c",
        "accent_dark": "#7c2d12",
        "accent_light": "#fed7aa",
        "border": "#f0e8e0",
        "card_border": "#f5f0eb",
    },
    "blue": {
        "gradient": "linear-gradient(135deg, #1e3a5f, #2563eb, #3b82f6)",
        "bg": "#f8fafc",
        "accent": "#2563eb",
        "accent_dark": "#1e3a5f",
        "accent_light": "#dbeafe",
        "border": "#e2e8f0",
        "card_border": "#f0f4f8",
    },
    "purple": {
        "gradient": "linear-gradient(135deg, #4a1942, #8b2252, #c94277)",
        "bg": "#fdf6f0",
        "accent": "#8b2252",
        "accent_dark": "#4a1942",
        "accent_light": "#fce4ec",
        "border": "#f0e0ea",
        "card_border": "#f5f0f3",
    },
    "green": {
        "gradient": "linear-gradient(135deg, #14532d, #16a34a, #22c55e)",
        "bg": "#f7fdf9",
        "accent": "#16a34a",
        "accent_dark": "#14532d",
        "accent_light": "#dcfce7",
        "border": "#d1fae5",
        "card_border": "#ecfdf5",
    },
    "red": {
        "gradient": "linear-gradient(135deg, #7f1d1d, #dc2626, #ef4444)",
        "bg": "#fef7f7",
        "accent": "#dc2626",
        "accent_dark": "#7f1d1d",
        "accent_light": "#fee2e2",
        "border": "#fecaca",
        "card_border": "#fef2f2",
    },
}
