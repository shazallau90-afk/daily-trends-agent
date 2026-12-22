"""Daily trends digest agent: 5 tech RSS feeds -> 5 bullets with links and post ideas."""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import feedparser
from google import genai
from google.genai import errors, types
from guardrails import Guard, GuardrailError
FEEDS = {
    "TechCrunch": "https://techcrunch.com/feed/",
    "The Verge": "https://www.theverge.com/rss/index.xml",
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
    "Wired": "https://www.wired.com/feed/rss",
    "Engadget": "https://www.engadget.com/rss.xml",
}
MODELS = ["gemini-flash-latest", "gemini-3.5-flash-lite"]  # second one is the backup


def fetch_stories(hours=36, per_feed=8):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    stories = []
    for source, url in FEEDS.items():
        entries = feedparser.parse(url).entries
        if not entries:
            print(f"Warning: no entries from {source}", file=sys.stderr)
        count = 0
        for e in entries:
            stamp = e.get("published_parsed") or e.get("updated_parsed")
            if stamp and datetime(*stamp[:6], tzinfo=timezone.utc) < cutoff:
                continue
            summary = re.sub(r"<[^>]+>", " ", e.get("summary", ""))
            stories.append({
                "id": len(stories) + 1,
                "source": source,
                "title": e.get("title", "").strip(),
                "summary": " ".join(summary.split())[:300],
                "link": e.get("link", ""),
            })
            count += 1
            if count == per_feed:
                break
    return stories


def pick_top_five(stories, guard):
    client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))  # reads GEMINI_API_KEY
    news = [{k: s[k] for k in ("id", "source", "title", "summary")} for s in stories]
    prompt = (
        "You write a daily trends digest for a tech brand's social media team.\n"
        "Pick the 5 most important, different stories from the list.\n"
        "Return a JSON array of exactly 5 objects with keys: "
        "id (number from the list), summary (one plain sentence), "
        "post_idea (one specific social post the brand could publish).\n"
        "Use only facts from the list. Simple English. No em-dashes.\n\n"
        + json.dumps(news)
    )
    config = types.GenerateContentConfig(response_mime_type="application/json")
    last_error = None
    for attempt in range(3):
        for model in MODELS:
            guard.check_step()  # guardrail 1
            try:
                response = client.models.generate_content(model=model, contents=prompt, config=config)
                usage = response.usage_metadata
                guard.add_usage(  # guardrail 3
                    usage.prompt_token_count or 0,
                    usage.candidates_token_count or 0,
                )
                return json.loads(response.text)
            except errors.APIError as err:
                last_error = err
                print(f"{model} failed with error {err.code}", file=sys.stderr)
        if attempt < 2:
            time.sleep(30)
    raise last_error


def build_digest(picks, stories):
    by_id = {s["id"]: s for s in stories}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [f"# Tech Trends Digest: {today}", ""]
    for p in picks[:5]:
        s = by_id[int(p["id"])]  # links come from the feed, never from the model
        lines += [
            f"- **{s['title']}**: {p['summary']}",
            f"  - Source: [{s['source']}]({s['link']})",
            f"  - Post idea: {p['post_idea']}",
        ]
    return today, "\n".join(lines) + "\n"


def main():
    if not os.getenv("GEMINI_API_KEY"):
        sys.exit("GEMINI_API_KEY is not set")
    guard = Guard()
    try:
        guard.check_tool("fetch_trends")  # guardrail 2
        stories = fetch_stories()
        if len(stories) < 5:
            sys.exit("Not enough fresh stories found")

        guard.check_tool("gemini_pick")  # guardrail 2
        picks = pick_top_five(stories, guard)
        today, digest = build_digest(picks, stories)
        print(digest)

        guard.check_tool("publish_digest")  # guardrail 2
        if not guard.approve("publish_digest", {"file": f"digests/{today}.md"}):  # guardrail 4
            print("Digest NOT published: approval denied")
            return
        Path("digests").mkdir(exist_ok=True)
        Path(f"digests/{today}.md").write_text(digest, encoding="utf-8")
        print(f"Saved digests/{today}.md")
    except GuardrailError as e:
        sys.exit(f"STOPPED BY GUARDRAIL: {e}")


if __name__ == "__main__":
    main()