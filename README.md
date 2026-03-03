## One Teaspoon Outlet product extraction

This repo contains a script to collect all product records from:

- `https://www.oneteaspoon.com/collections/outlet`

The script uses Shopify's public collection JSON endpoint:

- `https://www.oneteaspoon.com/collections/outlet/products.json?limit=250&page=<n>`

### Run

```bash
python scripts/fetch_oneteaspoon_outlet.py
```

### Output

- `data/oneteaspoon_outlet_products.json`: full product payloads (title, product_type/category, description_html, variants, images, tags, timestamps, etc.)
- `data/oneteaspoon_outlet_products.csv`: flattened table for easy analysis

### Latest scrape note

Using the browser automation environment, the collection endpoint returned **242 products** on page 1 and no additional pages.
