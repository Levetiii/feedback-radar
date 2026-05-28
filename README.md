# Feedback Radar

Local dashboard for the AI-Native Builder technical assessment.

The app helps an operations manager understand citizen feedback in under 60 seconds:

- what topics are recurring this week
- which items need action now
- what is trending up or down over the 8-week dataset

## Run Locally

```bash
npm install
python -m pip install -r requirements.txt
npm run analyze
npm run dev
```

Open `http://127.0.0.1:5173`.

Useful checks:

```bash
npm run lint
npm run build
```

## Data And Scale

- Input: `data/citizen-feedback-emails.json`
- Size: 320 emails
- Date range: 10 Mar 2026 to 4 May 2026
- Current week in the dashboard: 28 Apr to 4 May 2026

The app does not call an LLM at runtime. `scripts/analyze_feedback.py` reads the full dataset once, clusters the email text, computes trends, scores risk, and writes `src/data/dashboard-analysis.json`. The React app loads that static JSON so the dashboard opens instantly.

## How Topics And Risk Work

Topics are derived from the data using TF-IDF n-grams plus KMeans clustering. The labels, keywords, counts, representative emails, and 8-week trend lines come from cluster-weighted terms and assigned emails.

Urgency is scored with transparent rules instead of an emoji or black-box label. Signals include safety, vulnerable residents, service outages, medical access, severe delay, repeated unresolved reports, public disruption, and recency. Each urgent item shows the reason tags that contributed to the score.

## Demo Script

1. Open `http://127.0.0.1:5173`.
2. Point to the three KPIs: 53 emails this week, 5 rising topics, 16 high-risk items.
3. Explain that all 320 emails were processed offline, with no per-email LLM summarisation.
4. Click one topic row to update the topic detail panel.
5. Click one urgent item to reveal the source email and risk evidence.
6. Click a trend legend chip to switch the trend/detail focus.
7. Call out what was cut and why.

## What Was Cut

- Live deployment: localhost is allowed by the assessment, and public repo/video submission will be handled separately.
- LLM-generated summaries: avoided to reduce setup risk, cost, latency, and per-email processing overhead.
- Auth, database, and backend APIs: unnecessary for a 320-email prototype.
- Manual category taxonomy: the clustering step assigns topics from the dataset text rather than fixed categories.

## Known Limitations

- Topic labels are readable but still heuristic; a production version would add human-in-the-loop label review.
- Risk scoring is transparent but rule-based; a production version should validate false positives and false negatives with ops teams.
- The dashboard is optimized for the supplied assessment dataset, not continuous ingestion.
