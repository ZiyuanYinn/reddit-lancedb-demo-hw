import json
import time
import requests
from datetime import datetime, timezone

SUBREDDIT = "DataCenterDebate"
SORT = "new"          # try "new", "hot", or "top"
LIMIT = 12            # target number of posts
MAX_COMMENTS = 5      # keep top 3-5 substantial comments
MIN_COMMENT_LEN = 80  # skip very short comments

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LanceDBClassProject/1.0; +https://example.com)"
}


def utc_from_timestamp(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def get_listing(subreddit, sort="new", limit=12):
    url = f"https://www.reddit.com/r/{subreddit}/{sort}.json"
    params = {"limit": limit}
    resp = requests.get(url, headers=HEADERS, params=params, timeout=20)
    resp.raise_for_status()
    return resp.json()


def extract_substantial_comments(comment_listing, max_comments=5, min_len=80):
    comments = []

    def walk(children):
        for child in children:
            if child.get("kind") != "t1":
                continue

            data = child.get("data", {})
            body = data.get("body", "") or ""
            author = data.get("author", "[deleted]")
            score = data.get("score", 0)

            # keep only meaningful comments
            if len(body.strip()) >= min_len and author != "[deleted]":
                comments.append({
                    "author": author,
                    "score": score,
                    "body": body.strip()
                })

            replies = data.get("replies")
            if isinstance(replies, dict):
                reply_children = replies.get("data", {}).get("children", [])
                walk(reply_children)

    walk(comment_listing)

    # sort by score descending, then keep top few
    comments.sort(key=lambda x: x["score"], reverse=True)
    return comments[:max_comments]


def get_thread_json(permalink):
    url = f"https://www.reddit.com{permalink}.json"
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    return resp.json()


def main():
    listing = get_listing(SUBREDDIT, sort=SORT, limit=LIMIT)
    posts = listing.get("data", {}).get("children", [])

    dataset = []

    for i, post in enumerate(posts, start=1):
        pdata = post.get("data", {})

        post_id = pdata.get("id")
        title = pdata.get("title", "")
        selftext = pdata.get("selftext", "") or ""
        permalink = pdata.get("permalink", "")
        url = "https://www.reddit.com" + permalink if permalink else pdata.get("url", "")
        author = pdata.get("author", "[deleted]")
        created_utc = pdata.get("created_utc")
        score = pdata.get("score", 0)
        num_comments = pdata.get("num_comments", 0)
        subreddit = pdata.get("subreddit", SUBREDDIT)

        print(f"[{i}/{len(posts)}] Fetching thread: {title[:80]}")

        substantial_comments = []
        try:
            thread_json = get_thread_json(permalink)
            # Reddit thread JSON usually comes as [post_listing, comment_listing]
            if isinstance(thread_json, list) and len(thread_json) > 1:
                comment_children = thread_json[1].get("data", {}).get("children", [])
                substantial_comments = extract_substantial_comments(
                    comment_children,
                    max_comments=MAX_COMMENTS,
                    min_len=MIN_COMMENT_LEN
                )
        except Exception as e:
            print(f"  Warning: could not fetch comments for {post_id}: {e}")

        combined_parts = [
            f"TITLE: {title}",
            f"POST: {selftext.strip()}" if selftext.strip() else "POST: [No self-text; likely link/image/crosspost]"
        ]

        if substantial_comments:
            comment_text = "\n\n".join(
                [f"COMMENT by {c['author']} (score {c['score']}): {c['body']}" for c in substantial_comments]
            )
            combined_parts.append("COMMENTS:\n" + comment_text)

        combined_text = "\n\n".join(combined_parts)

        row = {
            "id": post_id,
            "title": title,
            "subreddit": subreddit,
            "author": author,
            "url": url,
            "permalink": permalink,
            "created_utc": created_utc,
            "created_iso": utc_from_timestamp(created_utc) if created_utc else None,
            "score": score,
            "num_comments": num_comments,
            "post_text": selftext.strip(),
            "selected_comments": substantial_comments,
            "combined_text": combined_text
        }

        dataset.append(row)

        
        time.sleep(1)

    output_file = "reddit_threads_datacenterdebate.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)

    print(f"\nSaved {len(dataset)} threads to {output_file}")


if __name__ == "__main__":
    main()