"""
📰 News Digest — reads config.yaml, fetches RSS, summarizes with AI, sends email.
"""

from digest_utils import *
from datetime import datetime, timezone

NEWS_HISTORY = "sent_news.json"


def build_prompt(articles_by_cat: dict) -> str:
    lang = LANGUAGE
    ctx = build_context_string()
    style = CONFIG["news"].get("style", "brief")
    count = CONFIG["news"].get("count", 10)

    articles_text = ""
    for cat, articles in articles_by_cat.items():
        articles_text += f"\n\n=== {cat} ===\n"
        for i, a in enumerate(articles, 1):
            articles_text += f"\n[{i}] {a['source']}\nTitle: {a['title']}\nSummary: {a['summary'][:400]}\nLink: {a['link']}\n"

    style_instruction = "2-3 sentences per item" if style == "brief" else "a full paragraph per item"

    return f"""You are a professional news editor creating a daily briefing.

Reader context:
{ctx if ctx else "General reader interested in current events."}

Today is {datetime.now(timezone.utc).strftime('%Y-%m-%d')}.

From the articles below, select the {count} most important and relevant items.
Write the output in {lang}.

Format requirements:
- Start with a "Today's Headlines" section (2-3 most important items, one sentence each)
- Then list each selected news item with: translated title, {style_instruction} describing what happened and why it matters
- Only report objective facts — no editorials or opinions
- Include the original link for each item
- Skip categories with no noteworthy news
- Do NOT repeat the same story from different sources

Use this HTML template:

<div class="overview">
<strong>📋 Today's Headlines</strong><br>
(2-3 most important stories, one sentence each)
</div>

For each category:
<div class="category-header">CATEGORY NAME</div>

For each news item:
<div class="news-item">
  <div class="news-title">TRANSLATED TITLE</div>
  <div class="news-body">SUMMARY</div>
  <div class="news-link">🔗 <a href="ORIGINAL_URL">Read more</a></div>
</div>

Articles:
{articles_text}
"""


def build_email_html(ai_output: str) -> str:
    today = datetime.now(timezone.utc).strftime("%B %d, %Y")
    theme = COLOR_THEMES.get("blue")

    body = ai_output if "<" in ai_output else ai_output.replace("\n", "<br>")

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>
  body {{ font-family: -apple-system, 'Segoe UI', Roboto, Arial, sans-serif; line-height: 1.7; color: #1a1a2e; max-width: 740px; margin: 0 auto; padding: 16px; background: {theme['bg']}; }}
  .header {{ background: {theme['gradient']}; color: white; padding: 28px 24px; border-radius: 14px; margin-bottom: 20px; text-align: center; }}
  .header h1 {{ margin: 0; font-size: 24px; font-weight: 700; }}
  .header .date {{ margin-top: 8px; font-size: 13px; opacity: 0.85; }}
  .overview {{ background: {theme['accent_light']}; border-radius: 12px; padding: 18px 22px; margin-bottom: 22px; font-size: 14px; color: {theme['accent_dark']}; border: 1px solid {theme['border']}; }}
  .overview strong {{ font-size: 15px; }}
  .category-header {{ font-size: 18px; font-weight: 700; color: {theme['accent']}; margin: 24px 0 12px 0; padding-bottom: 8px; border-bottom: 2px solid {theme['accent_light']}; }}
  .news-item {{ background: white; border-radius: 12px; padding: 18px 22px; margin-bottom: 14px; box-shadow: 0 2px 8px rgba(0,0,0,0.04); border: 1px solid {theme['card_border']}; }}
  .news-title {{ font-weight: 700; color: {theme['accent_dark']}; font-size: 16px; margin-bottom: 8px; line-height: 1.4; }}
  .news-body {{ font-size: 14px; color: #374151; line-height: 1.7; margin-bottom: 8px; }}
  .news-link {{ font-size: 13px; }}
  a {{ color: {theme['accent']}; text-decoration: none; font-weight: 600; }}
  .footer {{ text-align: center; color: #94a3b8; font-size: 11px; margin-top: 24px; padding-top: 16px; border-top: 1px solid {theme['border']}; }}
</style>
</head>
<body>
  <div class="header">
    <h1>📰 Daily News Digest</h1>
    <div class="date">{today}</div>
  </div>
  {body}
  <div class="footer">AI Daily Digest · Powered by Claude</div>
</body>
</html>"""


def main():
    news_config = CONFIG.get("news", {})
    if not news_config.get("enabled", True):
        print("News digest is disabled in config.")
        return

    print("=" * 60)
    print(f"📰 News Digest — {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 60)

    sent_ids = load_history(NEWS_HISTORY)
    print(f"\n📋 History: {len(sent_ids)} items")

    all_articles = {}
    total = 0
    for cat, feeds in news_config.get("categories", {}).items():
        print(f"\n📡 Fetching: {cat} ({len(feeds)} feeds)")
        articles = fetch_feeds(cat, feeds)
        print(f"   Found {len(articles)} articles")

        # Keyword filter
        keywords = news_config.get("keywords", [])
        if keywords and cat != list(news_config["categories"].keys())[0]:
            before = len(articles)
            articles = [a for a in articles if
                        any(kw.lower() in (a["title"] + " " + a["summary"]).lower() for kw in keywords)
                        ] or articles[:10]
            print(f"   Filtered: {before} → {len(articles)}")

        all_articles[cat] = articles
        total += len(articles)

    print(f"\n📊 Total: {total} articles")
    if total == 0:
        print("⚠️ No articles found. Skipping.")
        return

    # Cross-day dedup
    for cat in all_articles:
        before = len(all_articles[cat])
        all_articles[cat] = [a for a in all_articles[cat] if a["id"] not in sent_ids]
        removed = before - len(all_articles[cat])
        if removed > 0:
            print(f"   🔄 Removed {removed} previously sent articles from {cat}")

    # Cross-source dedup
    all_articles = deduplicate_cross_source(all_articles)
    remaining = sum(len(v) for v in all_articles.values())
    print(f"   After dedup: {remaining} articles")

    if remaining == 0:
        print("⚠️ No new articles after dedup. Skipping.")
        return

    print("\n🤖 Generating AI summary...")
    prompt = build_prompt(all_articles)
    ai_output = ai_summarize([], prompt)

    print("\n📧 Building email...")
    html = build_email_html(ai_output)

    print("📤 Sending email...")
    today = datetime.now(timezone.utc).strftime("%m/%d")
    send_email(html, f"📰 Daily News | {today}", "news")

    # Save history
    new_ids = set()
    for articles in all_articles.values():
        for a in articles:
            new_ids.add(a["id"])
    sent_ids.update(new_ids)
    save_history(sent_ids, NEWS_HISTORY, max_items=500)
    print(f"📋 Updated history ({len(sent_ids)} items)")
    print("\n✅ News digest complete!")


if __name__ == "__main__":
    main()
