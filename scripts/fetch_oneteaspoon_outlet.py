#!/usr/bin/env python3
"""Fetch all products from One Teaspoon outlet collection via Shopify JSON endpoint."""

from __future__ import annotations

import argparse
import csv
import json
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://www.oneteaspoon.com/collections/outlet/products.json"


def fetch_page(page: int, limit: int = 250) -> list[dict[str, Any]]:
    query = urlencode({"limit": limit, "page": page})
    req = Request(
        f"{BASE_URL}?{query}",
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
        },
    )
    with urlopen(req, timeout=60) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload.get("products", [])


def fetch_all_products(limit: int = 250, max_pages: int = 30) -> list[dict[str, Any]]:
    products: list[dict[str, Any]] = []
    for page in range(1, max_pages + 1):
        batch = fetch_page(page=page, limit=limit)
        if not batch:
            break
        products.extend(batch)
        if len(batch) < limit:
            break
    return products


def normalize(product: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": product.get("id"),
        "title": product.get("title"),
        "handle": product.get("handle"),
        "url": f"https://www.oneteaspoon.com/products/{product.get('handle', '')}",
        "product_type": product.get("product_type"),
        "vendor": product.get("vendor"),
        "tags": product.get("tags", []),
        "status": product.get("status"),
        "published_at": product.get("published_at"),
        "created_at": product.get("created_at"),
        "updated_at": product.get("updated_at"),
        "description_html": product.get("body_html", ""),
        "variants": product.get("variants", []),
        "options": product.get("options", []),
        "images": product.get("images", []),
    }


def write_json(path: Path, products: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(products, indent=2, ensure_ascii=False), encoding="utf-8")


def write_csv(path: Path, products: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = [
        "id",
        "title",
        "handle",
        "url",
        "product_type",
        "vendor",
        "status",
        "published_at",
        "created_at",
        "updated_at",
        "description",
        "tags",
        "variants_count",
        "images_count",
    ]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        for product in products:
            writer.writerow(
                {
                    "id": product.get("id"),
                    "title": product.get("title"),
                    "handle": product.get("handle"),
                    "url": product.get("url"),
                    "product_type": product.get("product_type"),
                    "vendor": product.get("vendor"),
                    "status": product.get("status"),
                    "published_at": product.get("published_at"),
                    "created_at": product.get("created_at"),
                    "updated_at": product.get("updated_at"),
                    "description": unescape((product.get("description_html") or "").replace("\n", " ")),
                    "tags": "|".join(product.get("tags", [])),
                    "variants_count": len(product.get("variants", [])),
                    "images_count": len(product.get("images", [])),
                }
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", default="data/oneteaspoon_outlet_products.json", help="Output JSON path")
    parser.add_argument("--csv", default="data/oneteaspoon_outlet_products.csv", help="Output CSV path")
    args = parser.parse_args()

    raw_products = fetch_all_products()
    normalized = [normalize(p) for p in raw_products]
    write_json(Path(args.json), normalized)
    write_csv(Path(args.csv), normalized)
    print(f"Fetched {len(normalized)} products")
    print(f"JSON: {args.json}")
    print(f"CSV: {args.csv}")


if __name__ == "__main__":
    main()
