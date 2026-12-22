# Daily Trends Digest Agent

Reads 5 tech news feeds (TechCrunch, The Verge, Ars Technica, Wired, Engadget) and writes a 5-bullet digest with source links and post ideas.

## How it works
1. `feedparser` collects stories from the last 36 hours.
2. Gemini picks the 5 most important ones and writes a summary and post idea for each.
3. The script adds links straight from the feeds, so the model cannot invent them.
4. GitHub Actions runs it every day at 9 AM Pakistan time and saves the result in `digests/`.

## Run locally
    pip install -r requirements.txt
    export GEMINI_API_KEY=your_key      # PowerShell: $env:GEMINI_API_KEY="your_key"
    python agent.py

Never commit your API key. On GitHub, store it as an Actions secret named `GEMINI_API_KEY`.
## Guardrails
- Step limit: max 6 model calls per run (MAX_STEPS)
- Allowed tools: fetch_trends, gemini_pick, publish_digest only
- Cost cap: stops if token cost goes above MAX_COST_USD (default $0.05)
- Human approval: publish_digest asks y/n before saving. Scheduled runs use AUTO_APPROVE=1 on purpose.

Demo: run `python demo_guardrails.py`.