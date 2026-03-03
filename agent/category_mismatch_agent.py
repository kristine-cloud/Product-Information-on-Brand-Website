import argparse
import json
import os
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from rapidfuzz import fuzz


@dataclass
class ProductRecord:
    url: str
    title: str
    breadcrumbs: List[str]
    current_category: str


@dataclass
class MismatchRecord:
    url: str
    title: str
    current_category: str
    suggested_category: str
    suggested_url: str
    confidence: float
    rationale: str


class CategoryMismatchAgent:
    def __init__(
        self,
        base_url: str,
        category_url_map: Dict[str, str],
        headers: Optional[Dict[str, str]] = None,
        timeout: int = 20,
    ) -> None:
        self.base_url = base_url.rstrip("/") + "/"
        self.category_url_map = category_url_map
        self.headers = headers or {
            "User-Agent": "Mozilla/5.0 (compatible; CategoryMismatchBot/1.0; +https://example.com/bot)"
        }
        self.timeout = timeout

    def fetch_page(self, url: str) -> str:
        response = requests.get(url, headers=self.headers, timeout=self.timeout)
        response.raise_for_status()
        return response.text

    def fetch_sitemap_urls(self, sitemap_url: str, limit: int = 200) -> List[str]:
        xml_text = self.fetch_page(sitemap_url)
        soup = BeautifulSoup(xml_text, "xml")
        urls = [loc.get_text(strip=True) for loc in soup.find_all("loc")]
        product_like = [
            u for u in urls if "/products/" in u or "/product/" in u or "/p/" in u
        ]
        return product_like[:limit]

    def parse_product_page(self, url: str) -> ProductRecord:
        html = self.fetch_page(url)
        soup = BeautifulSoup(html, "html.parser")

        title_tag = soup.find("meta", property="og:title") or soup.find("title")
        title = (
            title_tag.get("content", "").strip()
            if title_tag and title_tag.has_attr("content")
            else title_tag.get_text(strip=True)
            if title_tag
            else ""
        )

        breadcrumb_nodes = soup.select(
            "nav.breadcrumb a, .breadcrumb a, [aria-label='breadcrumb'] a"
        )
        breadcrumbs = [node.get_text(" ", strip=True) for node in breadcrumb_nodes if node]

        current_category = breadcrumbs[-2] if len(breadcrumbs) >= 2 else self.infer_category_from_url(url)

        return ProductRecord(
            url=url,
            title=title,
            breadcrumbs=breadcrumbs,
            current_category=current_category,
        )

    def infer_category_from_url(self, url: str) -> str:
        path_parts = [p for p in urlparse(url).path.split("/") if p]
        for part in path_parts:
            normalized = part.replace("-", " ").lower()
            for category in self.category_url_map:
                if normalized == category.lower() or category.lower() in normalized:
                    return category
        return "Unknown"

    def suggest_category(self, product: ProductRecord) -> Tuple[str, float, str]:
        text = f"{product.title} {' '.join(product.breadcrumbs)} {product.url}".lower()

        keyword_rules: Dict[str, Sequence[str]] = {
            "Skincare": ["serum", "cleanser", "moisturizer", "spf", "sunscreen"],
            "Makeup": ["lipstick", "foundation", "mascara", "concealer", "blush"],
            "Haircare": ["shampoo", "conditioner", "hair", "scalp", "leave-in"],
            "Fragrance": ["perfume", "cologne", "eau de", "fragrance", "parfum"],
            "Supplements": ["vitamin", "capsule", "omega", "supplement", "gummy"],
        }

        best_category = product.current_category
        best_score = 0.0
        best_rationale = "No stronger rule matched; keeping current category."

        for category, keywords in keyword_rules.items():
            keyword_hits = [kw for kw in keywords if kw in text]
            keyword_score = len(keyword_hits) / max(len(keywords), 1)
            fuzzy_score = fuzz.partial_ratio(category.lower(), text) / 100.0
            score = 0.7 * keyword_score + 0.3 * fuzzy_score

            if score > best_score:
                best_score = score
                best_category = category
                best_rationale = (
                    f"Matched keywords {keyword_hits} with fuzzy category similarity {fuzzy_score:.2f}."
                )

        return best_category, round(best_score, 3), best_rationale

    def detect_mismatches(self, products: Sequence[ProductRecord], threshold: float = 0.25) -> List[MismatchRecord]:
        mismatches: List[MismatchRecord] = []

        for product in products:
            suggested_category, confidence, rationale = self.suggest_category(product)
            current = product.current_category or "Unknown"
            if suggested_category != current and confidence >= threshold:
                suggested_url = self.category_url_map.get(suggested_category, self.base_url)
                mismatches.append(
                    MismatchRecord(
                        url=product.url,
                        title=product.title,
                        current_category=current,
                        suggested_category=suggested_category,
                        suggested_url=suggested_url,
                        confidence=confidence,
                        rationale=rationale,
                    )
                )
        return mismatches

    def send_teams_report(self, webhook_url: str, mismatches: Sequence[MismatchRecord]) -> None:
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

        if mismatches:
            facts = []
            for item in mismatches[:20]:
                facts.append(
                    {
                        "name": f"{item.title[:60]} ({item.confidence:.2f})",
                        "value": (
                            f"Current: **{item.current_category}**\\n"
                            f"Suggested: **{item.suggested_category}**\\n"
                            f"Suggested URL: {item.suggested_url}\\n"
                            f"Product URL: {item.url}"
                        ),
                    }
                )
            summary = f"Found **{len(mismatches)}** potential category mismatches on {self.base_url}."
        else:
            facts = [{"name": "Result", "value": "No mismatches detected in this run."}]
            summary = f"No category mismatches detected on {self.base_url}."

        card_payload = {
            "@type": "MessageCard",
            "@context": "https://schema.org/extensions",
            "summary": "Product Category Mismatch Report",
            "themeColor": "0078D7",
            "title": "Product Category Mismatch Report",
            "sections": [
                {
                    "activityTitle": "Automated audit",
                    "activitySubtitle": timestamp,
                    "text": summary,
                    "facts": facts,
                    "markdown": True,
                }
            ],
        }

        response = requests.post(webhook_url, json=card_payload, timeout=self.timeout)
        response.raise_for_status()


def load_category_map(path: str) -> Dict[str, str]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError("Category map must be a JSON object of {'Category': 'URL'}.")
    return {str(k): str(v) for k, v in data.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description="Detect product-category mismatches and send Teams report.")
    parser.add_argument("--base-url", default="https://thedom.com/", help="Website base URL")
    parser.add_argument("--sitemap-url", required=True, help="Sitemap URL with product URLs")
    parser.add_argument("--category-map", required=True, help="JSON file mapping category -> canonical URL")
    parser.add_argument("--limit", type=int, default=150, help="Max product URLs to inspect")
    parser.add_argument("--threshold", type=float, default=0.25, help="Confidence threshold (0-1)")
    parser.add_argument("--teams-webhook", default=os.getenv("TEAMS_WEBHOOK_URL"), help="MS Teams webhook URL")
    parser.add_argument("--report-json", default="mismatch-report.json", help="Path to save mismatch report")
    args = parser.parse_args()

    category_map = load_category_map(args.category_map)
    agent = CategoryMismatchAgent(base_url=args.base_url, category_url_map=category_map)

    urls = agent.fetch_sitemap_urls(args.sitemap_url, limit=args.limit)
    products: List[ProductRecord] = []

    for i, url in enumerate(urls, start=1):
        try:
            products.append(agent.parse_product_page(url))
        except Exception as exc:
            print(f"[{i}/{len(urls)}] Failed parsing {url}: {exc}")

    mismatches = agent.detect_mismatches(products, threshold=args.threshold)

    with open(args.report_json, "w", encoding="utf-8") as f:
        json.dump([asdict(x) for x in mismatches], f, indent=2)

    print(f"Scanned {len(products)} product pages. Found {len(mismatches)} mismatches.")
    print(f"Report saved to {args.report_json}")

    if args.teams_webhook:
        agent.send_teams_report(args.teams_webhook, mismatches)
        print("Teams report sent.")
    else:
        print("No Teams webhook configured; skipped Teams notification.")


if __name__ == "__main__":
    main()
