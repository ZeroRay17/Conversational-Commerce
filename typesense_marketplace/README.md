# Typesense Marketplace (Flask)

## Quickstart
1) Start Typesense with Docker (see instructions in the chat answer)
2) Create collection schema:
   python scripts/create_collection.py --recreate
3) Import CSV:
   python scripts/import_csv.py --csv amazon_categories.csv
4) Run:
   python app.py
