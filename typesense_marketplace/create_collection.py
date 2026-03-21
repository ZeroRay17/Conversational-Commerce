import os
import argparse
import requests
from dotenv import load_dotenv

load_dotenv()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--collection", default=os.getenv("TYPESENSE_COLLECTION", "amazon_products"))
    ap.add_argument("--host", default=os.getenv("TYPESENSE_HOST", "localhost"))
    ap.add_argument("--port", default=os.getenv("TYPESENSE_PORT", "8108"))
    ap.add_argument("--protocol", default=os.getenv("TYPESENSE_PROTOCOL", "http"))
    ap.add_argument("--api-key", default=os.getenv("TYPESENSE_API_KEY", "xyz"))
    ap.add_argument("--recreate", action="store_true", help="Delete collection first (DANGER)")
    args = ap.parse_args()

    base = f"{args.protocol}://{args.host}:{args.port}"
    headers = {"X-TYPESENSE-API-KEY": args.api_key}

    # Optionally delete
    if args.recreate:
        r = requests.delete(f"{base}/collections/{args.collection}", headers=headers, timeout=30)
        # 404 is ok if it doesn't exist
        if r.status_code not in (200, 404):
            raise SystemExit(f"Failed to delete: {r.status_code} {r.text}")

    schema = {
        "name": args.collection,
        "fields": [
	    {"name": "title_clean", "type": "string"},
            {"name": "title", "type": "string"},
            {"name": "category_name", "type": "string", "facet": True},
            {"name": "category_id", "type": "int32", "facet": True},
            {"name": "imgUrl", "type": "string", "index": False},
            {"name": "productURL", "type": "string", "index": False},
            {"name": "stars", "type": "float"},
            {"name": "reviews", "type": "int32"},
            {"name": "price", "type": "float", "range_index": True},
            {"name": "listPrice", "type": "float"},
            {"name": "isBestSeller", "type": "bool", "facet": True},
            {"name": "boughtInLastMonth", "type": "int32"}
        ],
        "default_sorting_field": "boughtInLastMonth"
    }

    r = requests.post(f"{base}/collections", headers=headers, json=schema, timeout=60)
    if r.status_code == 409:
        print("Collection already exists (409). Use --recreate to drop+create.")
        return
    r.raise_for_status()
    print("Created:", r.json())

if __name__ == "__main__":
    main()
