import json
import lancedb
import pandas as pd
from sentence_transformers import SentenceTransformer


db = lancedb.connect("reddit_lancedb")


with open("reddit_threads_datacenterdebate.json", "r", encoding="utf-8") as f:
    threads = json.load(f)

print(f"Loaded {len(threads)} Reddit threads from JSON.")

# Load an embedding model
model = SentenceTransformer("all-MiniLM-L6-v2")
print("Embedding model loaded.")

# Convert each thread into a LanceDB row with an embedding vector
rows = []

for thread in threads:
    combined_text = thread.get("combined_text", "").strip()
    if not combined_text:
        continue

    vector = model.encode(combined_text).tolist()

    rows.append({
        "id": thread.get("id"),
        "title": thread.get("title"),
        "subreddit": thread.get("subreddit"),
        "author": thread.get("author"),
        "url": thread.get("url"),
        "permalink": thread.get("permalink"),
        "created_iso": thread.get("created_iso"),
        "score": thread.get("score"),
        "num_comments": thread.get("num_comments"),
        "post_text": thread.get("post_text"),
        "combined_text": combined_text,
        "vector": vector
    })

print(f"Prepared {len(rows)} rows for LanceDB.")


table = db.create_table("datacenterdebate_threads", data=rows, mode="overwrite")
print("LanceDB table created successfully.")

## query
query = "threads about land deals, hyperscalers, power access, and environment"
query_vector = model.encode(query).tolist()

# Search the table
results = table.search(query_vector).limit(5).to_pandas()

#Show the most useful columns
print("\nTop 5 results:")
print(results[["title", "subreddit", "url", "_distance"]])