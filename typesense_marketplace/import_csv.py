import os
import csv
import json
import argparse
import requests
from tqdm import tqdm
from dotenv import load_dotenv

load_dotenv()

def to_float(x, default=0.0):
    try:
        if x is None: return default
        s = str(x).strip()
        if s == "": return default
        return float(s)
    except:
        return default

def to_int(x, default=0):
    try:
        if x is None: return default
        s = str(x).strip()
        if s == "": return default
        return int(float(s))
    except:
        return default

def to_bool(x):
    s = str(x).strip().lower()
    return s in ("true", "1", "yes", "y", "t")

def normalize_row(row: dict):
    # NOTE: Typesense document "id" is required; we set it to ASIN.
    doc_id = (row.get("asin") or row.get("id") or "").strip()
    if not doc_id:
        return None

    category_id = to_int(row.get("category_id"), default=0)
    category_name = (row.get("category_name") or "").strip() or f"Category {category_id}"

    doc = {
        "id": doc_id,
        "title": (row.get("title") or "").strip(),
        "imgUrl": (row.get("imgUrl") or "").strip(),
        "productURL": (row.get("productURL") or "").strip(),
        "stars": to_float(row.get("stars"), default=0.0),
        "reviews": to_int(row.get("reviews"), default=0),
        "price": to_float(row.get("price"), default=0.0),
        "listPrice": to_float(row.get("listPrice"), default=0.0),
        "category_id": category_id,
        "category_name": category_name,
        "isBestSeller": to_bool(row.get("isBestSeller")),
        "boughtInLastMonth": to_int(row.get("boughtInLastMonth"), default=0)
    }
    return doc

def import_batch(base, headers, collection, jsonl, action="upsert"):
    url = f"{base}/collections/{collection}/documents/import?action={action}"
    r = requests.post(url, headers=headers, data=jsonl.encode("utf-8"), timeout=120)
    r.raise_for_status()
    # response is also jsonl (one status per doc)
    ok = 0
    errors = 0
    for line in r.text.splitlines():
        try:
            obj = json.loads(line)
            if obj.get("success"):
                ok += 1
            else:
                errors += 1
        except:
            errors += 1
    return ok, errors

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True, help="Path to amazon_categories.csv (or sample)")
    ap.add_argument("--collection", default=os.getenv("TYPESENSE_COLLECTION", "amazon_products"))
    ap.add_argument("--host", default=os.getenv("TYPESENSE_HOST", "localhost"))
    ap.add_argument("--port", default=os.getenv("TYPESENSE_PORT", "8108"))
    ap.add_argument("--protocol", default=os.getenv("TYPESENSE_PROTOCOL", "http"))
    ap.add_argument("--api-key", default=os.getenv("TYPESENSE_API_KEY", "xyz"))
    ap.add_argument("--batch-size", type=int, default=2000)
    ap.add_argument("--action", default="upsert", choices=["upsert", "emplace", "create"])
    args = ap.parse_args()

    base = f"{args.protocol}://{args.host}:{args.port}"
    headers = {"X-TYPESENSE-API-KEY": args.api_key}

    batch = []
    ok_total = 0
    err_total = 0

    with open(args.csv, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        pbar = tqdm(total=None, unit="docs")
        for row in reader:
            doc = normalize_row(row)
            if not doc:
                continue
            batch.append(doc)

            if len(batch) >= args.batch_size:
                jsonl = "\n".join(json.dumps(d, ensure_ascii=False) for d in batch) + "\n"
                ok, err = import_batch(base, headers, args.collection, jsonl, action=args.action)
                ok_total += ok
                err_total += err
                batch.clear()
                pbar.update(ok + err)

        # final flush
        if batch:
            jsonl = "\n".join(json.dumps(d, ensure_ascii=False) for d in batch) + "\n"
            ok, err = import_batch(base, headers, args.collection, jsonl, action=args.action)
            ok_total += ok
            err_total += err
            pbar.update(ok + err)

        pbar.close()

    print(f"Done. ok={ok_total} errors={err_total}")
    if err_total > 0:
        print("Tip: errors usually happen due to bad types (e.g., price empty). The script normalizes, but check your CSV.")

if __name__ == "__main__":
    main()
