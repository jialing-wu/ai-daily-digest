"""
🔧 Setup Workflows — reads config.yaml and generates GitHub Actions workflow files.
Run this locally after editing config.yaml:
    python setup_workflows.py
"""

import yaml
import os

with open("config.yaml", "r") as f:
    config = yaml.safe_load(f)

WORKFLOW_DIR = ".github/workflows"
os.makedirs(WORKFLOW_DIR, exist_ok=True)

SECRETS_ENV = """        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
          RESEND_API_KEY: ${{ secrets.RESEND_API_KEY }}
          RECIPIENT_EMAIL: ${{ secrets.RECIPIENT_EMAIL }}"""


def write_workflow(filename: str, content: str):
    path = os.path.join(WORKFLOW_DIR, filename)
    with open(path, "w") as f:
        f.write(content)
    print(f"  ✅ Created {path}")


# ============================================================
# News Workflow
# ============================================================
news = config.get("news", {})
if news.get("enabled", True):
    schedule = news.get("schedule", "0 11 * * *")
    write_workflow("news.yml", f"""name: News Digest

on:
  schedule:
    - cron: '{schedule}'
  workflow_dispatch:

permissions:
  contents: write

jobs:
  send-news:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install -r requirements.txt
      - name: Run news digest
{SECRETS_ENV}
        run: python news_digest.py
      - name: Commit history
        run: |
          git config --local user.email "action@github.com"
          git config --local user.name "GitHub Action"
          git pull --rebase origin main
          git add sent_news.json
          git diff --staged --quiet || git commit -m "Update news history [skip ci]"
          git push
""")
    print(f"  📰 News: cron '{schedule}'")


# ============================================================
# Paper Workflows
# ============================================================
digests = config.get("papers", {}).get("digests", [])
for i, digest in enumerate(digests):
    if not digest.get("enabled", True):
        continue

    name = digest["name"]
    safe_name = name.lower().replace(" ", "_").replace("&", "and")
    schedule = digest.get("schedule", f"{30 + i*10} 11 * * *")
    history_file = f"sent_papers_{safe_name}.json"

    write_workflow(f"papers_{safe_name}.yml", f"""name: "{name} Papers"

on:
  schedule:
    - cron: '{schedule}'
  workflow_dispatch:

permissions:
  contents: write

jobs:
  send-papers:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install -r requirements.txt
      - name: Run {name} paper digest
{SECRETS_ENV}
        run: python paper_digest.py {i}
      - name: Commit history
        run: |
          git config --local user.email "action@github.com"
          git config --local user.name "GitHub Action"
          git pull --rebase origin main
          git add {history_file}
          git diff --staged --quiet || git commit -m "Update {name} papers history [skip ci]"
          git push
""")
    print(f"  📄 {name}: cron '{schedule}', index={i}")


# ============================================================
# Setup Workflow (to regenerate workflows from config)
# ============================================================
write_workflow("setup.yml", """name: Regenerate Workflows

on:
  workflow_dispatch:

permissions:
  contents: write

jobs:
  setup:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install pyyaml
      - name: Generate workflows
        run: python setup_workflows.py
      - name: Commit workflows
        run: |
          git config --local user.email "action@github.com"
          git config --local user.name "GitHub Action"
          git add .github/workflows/
          git diff --staged --quiet || git commit -m "Regenerate workflows from config [skip ci]"
          git push
""")

print(f"\n🎉 Done! Generated workflows in {WORKFLOW_DIR}/")
print("   Commit and push to activate.")
