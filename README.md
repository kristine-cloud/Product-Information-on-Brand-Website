# Product Category Mismatch Agent (The DOM)

This project includes a Python agent that:

1. Crawls product URLs from a sitemap on `https://thedom.com/`.
2. Parses each product page title and breadcrumb/category context.
3. Detects potential product category mismatches.
4. Suggests a corrected category and canonical category URL.
5. Sends a report to a Microsoft Teams channel via incoming webhook.

## Files

- `agent/category_mismatch_agent.py` - Main agent.
- `category-map.example.json` - Example category -> canonical URL mapping.
- `requirements.txt` - Python dependencies.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python agent/category_mismatch_agent.py \
  --sitemap-url "https://thedom.com/sitemap_products_1.xml" \
  --category-map "category-map.example.json" \
  --limit 100 \
  --threshold 0.25 \
  --teams-webhook "https://outlook.office.com/webhook/..."
```

Or export the webhook once:

```bash
export TEAMS_WEBHOOK_URL="https://outlook.office.com/webhook/..."
python agent/category_mismatch_agent.py \
  --sitemap-url "https://thedom.com/sitemap_products_1.xml" \
  --category-map "category-map.example.json"
```

## Output

- Local JSON file with mismatches (`mismatch-report.json` by default).
- Teams message card with a summary and top mismatches.

## Customization ideas

- Replace the rule-based `suggest_category` function with an LLM classifier.
- Add structured extraction from JSON-LD (`Product`, `BreadcrumbList`) for higher accuracy.
- Store reports in a database and track weekly trend deltas.
- Schedule runs using cron/GitHub Actions/Azure Functions.

## Notes

- Respect `robots.txt` and website terms before running at high volume.
- Start with a low `--limit` and validate output quality before broad scans.
