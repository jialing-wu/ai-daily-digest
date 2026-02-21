"""
📄 Paper Digest — reads config.yaml, fetches journal RSS, summarizes with AI, sends email.
Usage: python paper_digest.py <digest_index>
  digest_index: 0-based index of the digest in config.yaml papers.digests[]
"""

import sys
from digest_utils import *
from datetime import datetime, timezone


def build_prompt(papers: list, digest_config: dict) -> str:
    lang = LANGUAGE
    ctx = build_context_string()
    name = digest_config["name"]

    papers_text = ""
    for i, p in enumerate(papers, 1):
        papers_text += f"\n[{i}]\nJournal: {p['source']}\nTitle: {p['title']}\nAuthors: {p['authors']}\nAbstract: {p['summary'][:600]}\nLink: {p['link']}\nCategory: {p['category']}\n"

    return f"""You are an academic paper review editor for the field of {name}.

Reader context:
{ctx if ctx else "A researcher interested in this field."}

Today is {datetime.now(timezone.utc).strftime('%Y-%m-%d')}.
Write the output in {lang}.

Generate a deep reading guide for each paper using this HTML template:

<div class="overview">
<strong>📋 Today's {name} Papers</strong><br>
(80 words or less: summarize the themes across today's papers)
</div>

For each paper:

<div class="paper-card">
  <div class="paper-number">Paper N of {len(papers)}</div>
  <div class="paper-title-cn">(Translated title in {lang})</div>
  <div class="paper-title-en">(Original English title)</div>
  <div class="paper-meta">
    👥 (Authors)&nbsp;&nbsp;|&nbsp;&nbsp;📚 (Journal name)
  </div>

  <div class="paper-body">
    <p><strong>📝 Summary</strong></p>
    <p>(A coherent paragraph of 150-200 words in {lang}. Cover: research question, participants/data, methods and theoretical framework, key findings, and innovation. Write as a natural flowing paragraph — NO bullet points or lists.)</p>
  </div>

  <div class="relevance-box">
    📌 <strong>Relevance to Your Work:</strong> (50-100 words. Reference the reader's specific projects and methods. Explain how this paper connects to their ongoing work.)
  </div>

  <div class="paper-link">🔗 <a href="LINK">Read paper</a></div>
</div>

Requirements:
1. Summary must be a coherent paragraph — no tables, lists, or bullet points
2. Naturally integrate research question, sample, methods, framework, and findings
3. "Relevance" must be specific to the reader's projects
4. If abstract is insufficient, say so honestly — do not fabricate
5. Papers from priority journals can have slightly longer summaries (200-250 words)

Papers:
{papers_text}
"""


def build_email_html(ai_output: str, digest_config: dict) -> str:
    today = datetime.now(timezone.utc).strftime("%B %d, %Y")
    name = digest_config["name"]
    color = digest_config.get("color", "blue")
    theme = COLOR_THEMES.get(color, COLOR_THEMES["blue"])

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
  .paper-card {{ background: white; border-radius: 12px; padding: 0; margin-bottom: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.06); overflow: hidden; border: 1px solid {theme['card_border']}; }}
  .paper-number {{ background: {theme['accent']}; color: white; font-size: 12px; font-weight: 600; padding: 6px 20px; letter-spacing: 0.5px; }}
  .paper-title-cn {{ font-weight: 700; color: {theme['accent_dark']}; font-size: 17px; padding: 16px 20px 4px 20px; line-height: 1.4; }}
  .paper-title-en {{ font-size: 13px; color: #6b7280; padding: 0 20px 8px 20px; font-style: italic; line-height: 1.4; }}
  .paper-meta {{ font-size: 13px; color: {theme['accent']}; padding: 4px 20px 14px 20px; border-bottom: 1px solid {theme['card_border']}; }}
  .paper-body {{ padding: 16px 20px; font-size: 14px; line-height: 1.8; color: #374151; border-bottom: 1px solid {theme['card_border']}; }}
  .paper-body p {{ margin: 0 0 10px 0; }}
  .paper-body p:last-child {{ margin-bottom: 0; }}
  .paper-body strong {{ color: {theme['accent']}; }}
  .relevance-box {{ background: {theme['accent_light']}; padding: 14px 20px; font-size: 13.5px; color: {theme['accent_dark']}; line-height: 1.6; }}
  .relevance-box strong {{ color: {theme['accent']}; }}
  .paper-link {{ padding: 12px 20px; background: {theme['bg']}; font-size: 13px; }}
  a {{ color: {theme['accent']}; text-decoration: none; font-weight: 600; }}
  .footer {{ text-align: center; color: #94a3b8; font-size: 11px; margin-top: 24px; padding-top: 16px; border-top: 1px solid {theme['border']}; }}
</style>
</head>
<body>
  <div class="header">
    <h1>📄 {name} Papers</h1>
    <div class="date">{today}</div>
  </div>
  {body}
  <div class="footer">AI Daily Digest · {name} · Powered by Claude</div>
</body>
</html>"""


def main():
    # Get digest index from command line
    if len(sys.argv) < 2:
        print("Usage: python paper_digest.py <digest_index>")
        print("  digest_index: 0, 1, 2, ... (matching config.yaml papers.digests[])")
        sys.exit(1)

    idx = int(sys.argv[1])
    digests = CONFIG.get("papers", {}).get("digests", [])

    if idx >= len(digests):
        print(f"Error: digest index {idx} not found. Only {len(digests)} digests configured.")
        sys.exit(1)

    digest = digests[idx]
    name = digest["name"]
    count = digest.get("count", 8)
    enabled = digest.get("enabled", True)
    history_file = f"sent_papers_{name.lower().replace(' ', '_')}.json"

    if not enabled:
        print(f"Paper digest '{name}' is disabled in config.")
        return

    print("=" * 60)
    print(f"📄 {name} Papers — {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 60)

    sent_ids = load_history(history_file)
    print(f"\n📋 History: {len(sent_ids)} papers")

    all_papers = []
    for cat, feeds in digest.get("journals", {}).items():
        print(f"\n📡 Fetching: {cat} ({len(feeds)} journals)")
        papers = fetch_feeds(cat, feeds)
        print(f"   Found {len(papers)} papers")
        all_papers.extend(papers)

    # Keyword filter for arXiv
    arxiv_kw = digest.get("arxiv_keywords", [])
    if arxiv_kw:
        before = len(all_papers)
        all_papers = filter_by_keywords(all_papers, arxiv_kw)
        print(f"\n🔍 Keyword filter: {before} → {len(all_papers)}")

    print(f"\n📊 Total: {len(all_papers)} candidate papers")
    if not all_papers:
        print("⚠️ No papers found. Skipping.")
        return

    priority = digest.get("priority_journals", [])
    print("\n🔍 Selecting papers...")
    selected = select_papers(all_papers, sent_ids, count, priority if priority else None)

    if not selected:
        print("⚠️ No papers to send.")
        return

    for i, p in enumerate(selected, 1):
        print(f"   [{i}] {p['source']}: {p['title'][:60]}...")

    print("\n🤖 Generating AI summaries...")
    prompt = build_prompt(selected, digest)
    ai_output = ai_summarize(selected, prompt)

    print("\n📧 Building email...")
    html = build_email_html(ai_output, digest)

    today = datetime.now(timezone.utc).strftime("%m/%d")
    print("📤 Sending email...")
    send_email(html, f"📄 {name} Papers | {today}", f"papers-{name.lower()}")

    for p in selected:
        sent_ids.add(p["id"])
    save_history(sent_ids, history_file)
    print(f"📋 Updated history ({len(sent_ids)} papers)")
    print(f"\n✅ {name} paper digest complete!")


if __name__ == "__main__":
    main()
