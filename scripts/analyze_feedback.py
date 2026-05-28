from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "citizen-feedback-emails.json"
OUT_PATH = ROOT / "src" / "data" / "dashboard-analysis.json"

TOPIC_COUNT = 10
DISPLAY_TOPIC_COUNT = 6

LOCAL_STOP_WORDS = {
    "feedback",
    "please",
    "pls",
    "hello",
    "hi",
    "thanks",
    "thank",
    "regards",
    "issue",
    "issues",
    "want",
    "wanted",
    "need",
    "needs",
    "just",
    "currently",
    "really",
    "getting",
    "got",
    "said",
    "told",
    "ask",
    "asking",
    "like",
    "singapore",
}

WHY_STOP_WORDS = LOCAL_STOP_WORDS.union(
    {
        "day",
        "days",
        "time",
        "week",
        "weeks",
        "work",
        "working",
        "year",
        "years",
    }
)

RISK_RULES = [
    ("safety", 4, r"\b(safety|unsafe|danger|dangerous|fell|fall|injur|accident|asthma|fire|smoke|hazard|emergency)\b"),
    ("vulnerable resident", 3, r"\b(elderly|senior|disabled|wheelchair|child|children|baby|pregnant|father|mother)\b"),
    ("service outage", 3, r"\b(no water|water outage|blackout|power outage|portal down|not working|unable to access|error|cannot access|entire block|stuck|evacuat)\b"),
    ("medical access", 3, r"\b(hospital|polyclinic|clinic|a&e|appointment|vaccination|doctor|medical|medicine)\b"),
    ("severe delay", 2, r"\b(35 minutes|30 minutes|48 hours|two hours|three hours|weeks|month|long wait|delay|delayed|queue)\b"),
    ("unresolved repeat", 2, r"\b(no response|reported|multiple times|again|still|follow up|follow-up|chased)\b"),
    ("public disruption", 1, r"\b(crowded|overcrowd|peak hour|train|mrt|bus|lift breakdown|leak|noise|dust)\b"),
]


def normalise_text(email: dict[str, Any]) -> str:
    return f"{email['subject']}. {email['body']}".strip()


def clean_phrase(phrase: str) -> str:
    phrase = re.sub(r"[^a-zA-Z0-9&/ -]", " ", phrase).lower()
    phrase = re.sub(r"\s+", " ", phrase).strip(" -")
    return phrase


def title_phrase(phrase: str) -> str:
    acronyms = {
        "a&e": "A&E",
        "bto": "BTO",
        "cpf": "CPF",
        "gov": "Gov",
        "gst": "GST",
        "hdb": "HDB",
        "ica": "ICA",
        "iras": "IRAS",
        "mrt": "MRT",
        "moe": "MOE",
        "nea": "NEA",
        "ns": "NS",
        "psle": "PSLE",
    }
    words = []
    for word in clean_phrase(phrase).split():
        words.append(acronyms.get(word, word.capitalize()))
    return " ".join(words)


def week_windows(emails: list[dict[str, Any]]) -> list[dict[str, Any]]:
    dates = [datetime.fromisoformat(email["received_at"]).date() for email in emails]
    start = min(dates)
    windows = []
    for index in range(8):
        week_start = start + timedelta(days=index * 7)
        week_end = week_start + timedelta(days=6)
        windows.append(
            {
                "id": f"week-{index + 1}",
                "label": f"{format_day_month(week_start)} - {format_day_month(week_end)}",
                "shortLabel": f"{format_day_month(week_start)} - {format_day_month(week_end)}",
                "start": week_start.isoformat(),
                "end": week_end.isoformat(),
            }
        )
    return windows


def format_day_month(value: Any) -> str:
    return f"{value.day} {value.strftime('%b')}"


def format_day_month_year(value: datetime) -> str:
    return f"{value.day} {value.strftime('%b %Y')}"


def format_day_month_time(value: datetime) -> str:
    return f"{value.day} {value.strftime('%b %Y, %H:%M')}"


def format_date(value: str) -> str:
    date = datetime.fromisoformat(value)
    return f"{date.day} {date.strftime('%b, %H:%M')}"


def make_issue(email: dict[str, Any]) -> str:
    body = re.sub(r"\s+", " ", email["body"]).strip()
    subject = re.sub(r"\s+", " ", email["subject"]).strip()
    sentence = re.split(r"(?<=[.!?])\s+", body)[0]
    candidate = sentence if 28 <= len(sentence) <= 120 else subject
    return candidate[:118] + ("..." if len(candidate) > 118 else "")


def risk_for(email: dict[str, Any], is_current_week: bool) -> dict[str, Any]:
    text = normalise_text(email).lower()
    tags = []
    score = 0
    for label, weight, pattern in RISK_RULES:
        if re.search(pattern, text):
            tags.append(label)
            score += weight
    if is_current_week:
        score += 1
    if len(email["body"]) > 220:
        score += 1
        tags.append("detailed complaint")

    level = "High" if score >= 6 else "Medium" if score >= 4 else "Watch"
    return {
        "emailId": email["id"],
        "riskLevel": level,
        "score": score,
        "issue": make_issue(email),
        "reasonTags": tags[:3] or ["needs triage"],
        "receivedAt": email["received_at"],
        "receivedDisplay": format_date(email["received_at"]),
        "subject": email["subject"],
        "body": email["body"],
        "fromName": email["from_name"],
        "channel": email["channel"],
    }


def choose_label(terms: list[str]) -> str:
    usable = []
    blocked = {"working", "days", "time", "year", "month", "week", "weeks", "update"}
    for term in terms:
        phrase = clean_phrase(term)
        parts = phrase.split()
        if not phrase or any(part in blocked for part in parts):
            continue
        if len(parts) == 1 and len(phrase) < 4:
            continue
        usable.append(phrase)

    multi = [term for term in usable if " " in term]
    selected = multi[:2] if multi else usable[:2]
    if not selected:
        selected = terms[:1]
    label = " / ".join(title_phrase(term) for term in selected)
    return label[:54]


def topic_keywords(vectorizer: TfidfVectorizer, center: Any, count: int = 8) -> list[str]:
    terms = vectorizer.get_feature_names_out()
    indexes = center.argsort()[-30:][::-1]
    keywords = []
    seen_roots = set()
    for idx in indexes:
        phrase = clean_phrase(terms[idx])
        if not phrase:
            continue
        root = phrase.split()[0]
        if root in seen_roots and " " not in phrase:
            continue
        if phrase in LOCAL_STOP_WORDS:
            continue
        keywords.append(title_phrase(phrase))
        seen_roots.add(root)
        if len(keywords) == count:
            break
    return keywords


def summarise_topics(emails: list[dict[str, Any]], windows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    texts = [normalise_text(email) for email in emails]
    stop_words = sorted(set(ENGLISH_STOP_WORDS).union(LOCAL_STOP_WORDS))
    vectorizer = TfidfVectorizer(stop_words=stop_words, ngram_range=(1, 3), min_df=2, max_df=0.7)
    matrix = vectorizer.fit_transform(texts)
    model = KMeans(n_clusters=TOPIC_COUNT, random_state=42, n_init=30)
    labels = model.fit_predict(matrix)

    week_lookup = {}
    for email in emails:
        received = datetime.fromisoformat(email["received_at"]).date()
        for week_index, window in enumerate(windows):
            if datetime.fromisoformat(window["start"]).date() <= received <= datetime.fromisoformat(window["end"]).date():
                week_lookup[email["id"]] = week_index
                break

    topic_by_email = {email["id"]: int(labels[index]) for index, email in enumerate(emails)}
    topics = []
    for cluster_id in range(TOPIC_COUNT):
        cluster_indexes = [index for index, label in enumerate(labels) if label == cluster_id]
        if not cluster_indexes:
            continue

        center = model.cluster_centers_[cluster_id]
        keywords = topic_keywords(vectorizer, center, 10)
        weekly_counts = [0 for _ in windows]
        topic_emails = []
        for index in cluster_indexes:
            email = emails[index]
            weekly_counts[week_lookup[email["id"]]] += 1
            topic_emails.append(email)

        current_count = weekly_counts[-1]
        previous_count = weekly_counts[-2]
        delta = current_count - previous_count
        if previous_count == 0:
            delta_pct = 100 if current_count else 0
        else:
            delta_pct = round((delta / previous_count) * 100)

        current_week_emails = [email for email in topic_emails if week_lookup[email["id"]] == len(windows) - 1]
        keyword_counter = Counter()
        for email in current_week_emails or topic_emails:
            for keyword in keywords:
                if clean_phrase(keyword) in normalise_text(email).lower():
                    keyword_counter[keyword] += 1
        why_terms = [
            term
            for term, _ in keyword_counter.most_common(6)
            if clean_phrase(term) not in WHY_STOP_WORDS and len(clean_phrase(term)) > 3
        ][:3] or keywords[:3]
        keyword_counts = [
            {"keyword": term, "count": count}
            for term, count in keyword_counter.most_common()
            if clean_phrase(term) not in WHY_STOP_WORDS
        ]

        centroid_scores = []
        for index in cluster_indexes:
            distance = float(model.transform(matrix[index])[0][cluster_id])
            centroid_scores.append((distance, emails[index]))
        representative = [
            {
                "id": email["id"],
                "subject": email["subject"],
                "body": email["body"],
                "receivedAt": email["received_at"],
                "receivedDisplay": format_date(email["received_at"]),
                "channel": email["channel"],
            }
            for _, email in sorted(centroid_scores, key=lambda item: (item[1]["received_at"], -item[0]), reverse=True)[:5]
        ]

        topics.append(
            {
                "id": f"topic-{cluster_id}",
                "clusterId": cluster_id,
                "label": choose_label(keywords),
                "keywords": keywords[:8],
                "keywordCounts": keyword_counts[:8],
                "whyNow": ", ".join(why_terms[:3]),
                "totalCount": len(cluster_indexes),
                "countThisWeek": current_count,
                "countPreviousWeek": previous_count,
                "delta": delta,
                "deltaPct": delta_pct,
                "trend": "up" if delta > 0 else "down" if delta < 0 else "flat",
                "weeklyCounts": weekly_counts,
                "uniqueSenders": len({email["from_email"] for email in topic_emails}),
                "uniqueSendersThisWeek": len({email["from_email"] for email in current_week_emails}),
                "channels": Counter(email["channel"] for email in topic_emails),
                "representativeEmails": representative,
            }
        )

    topics.sort(key=lambda topic: (topic["countThisWeek"], abs(topic["deltaPct"]), topic["totalCount"]), reverse=True)
    visible = topics[:DISPLAY_TOPIC_COUNT]
    cluster_to_visible = {topic["clusterId"]: index for index, topic in enumerate(visible)}
    for index, topic in enumerate(visible):
        topic["rank"] = index + 1
        topic["id"] = f"topic-{index + 1}"

    email_to_visible_topic = {}
    for email in emails:
        cluster = topic_by_email[email["id"]]
        if cluster in cluster_to_visible:
            email_to_visible_topic[email["id"]] = cluster_to_visible[cluster]
    return visible, email_to_visible_topic


def main() -> None:
    emails = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    emails.sort(key=lambda email: email["received_at"])
    windows = week_windows(emails)

    topics, email_to_visible_topic = summarise_topics(emails, windows)

    current_start = datetime.fromisoformat(windows[-1]["start"]).date()
    current_end = datetime.fromisoformat(windows[-1]["end"]).date()
    previous_start = datetime.fromisoformat(windows[-2]["start"]).date()
    previous_end = datetime.fromisoformat(windows[-2]["end"]).date()

    scored = []
    for email in emails:
        received = datetime.fromisoformat(email["received_at"]).date()
        is_current = current_start <= received <= current_end
        item = risk_for(email, is_current)
        item["topicId"] = None
        if email["id"] in email_to_visible_topic:
            item["topicId"] = f"topic-{email_to_visible_topic[email['id']] + 1}"
        if item["score"] >= 4:
            scored.append(item)

    scored.sort(key=lambda item: (item["score"], item["receivedAt"]), reverse=True)
    current_high_risk = [
        item
        for item in scored
        if item["riskLevel"] == "High"
        and current_start <= datetime.fromisoformat(item["receivedAt"]).date() <= current_end
    ]
    previous_high_risk = [
        item
        for item in scored
        if item["riskLevel"] == "High"
        and previous_start <= datetime.fromisoformat(item["receivedAt"]).date() <= previous_end
    ]

    trend_rows = []
    for week_index, window in enumerate(windows):
        row = {"week": window["shortLabel"]}
        for topic in topics:
            row[topic["id"]] = topic["weeklyCounts"][week_index]
        trend_rows.append(row)

    all_dates = [datetime.fromisoformat(email["received_at"]) for email in emails]
    channels = Counter(email["channel"] for email in emails)
    rising_topics = [topic for topic in topics if topic["countThisWeek"] > topic["countPreviousWeek"] and topic["countThisWeek"] >= 3]
    current_week_count = sum(
        1 for email in emails if current_start <= datetime.fromisoformat(email["received_at"]).date() <= current_end
    )
    previous_week_count = sum(
        1 for email in emails if previous_start <= datetime.fromisoformat(email["received_at"]).date() <= previous_end
    )

    output = {
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "methodology": {
            "topicMethod": "TF-IDF n-grams clustered with KMeans; labels and keywords come from cluster-weighted terms.",
            "riskMethod": "Weighted keyword signals for safety, vulnerable residents, service outage, medical access, severe delay, repeat unresolved reports, and public disruption.",
            "llmUse": "No LLM calls and no per-email summarisation.",
            "topicCountGenerated": TOPIC_COUNT,
            "topicCountShown": DISPLAY_TOPIC_COUNT,
        },
        "datasetSummary": {
            "totalEmails": len(emails),
            "dateStart": min(all_dates).date().isoformat(),
            "dateEnd": max(all_dates).date().isoformat(),
            "dateRangeDisplay": f"{format_day_month_year(min(all_dates))} - {format_day_month_year(max(all_dates))}",
            "lastUpdatedDisplay": format_day_month_time(max(all_dates)),
            "channels": dict(channels),
            "currentWeek": {
                "label": f"{format_day_month(current_start)} - {format_day_month(current_end)}",
                "count": current_week_count,
            },
            "previousWeek": {
                "label": f"{format_day_month(previous_start)} - {format_day_month(previous_end)}",
                "count": previous_week_count,
            },
            "currentWeekDeltaPct": round(((current_week_count - previous_week_count) / previous_week_count) * 100)
            if previous_week_count
            else 0,
            "risingTopicCount": len(rising_topics),
            "highRiskCount": len(current_high_risk),
            "previousHighRiskCount": len(previous_high_risk),
        },
        "weeks": windows,
        "topics": topics,
        "trendRows": trend_rows,
        "riskItems": scored,
        "allRiskItemCount": len(scored),
        "qualityChecks": {
            "processedAllEmails": len(emails) == 320,
            "expectedDateStart": min(all_dates).date().isoformat() == "2026-03-10",
            "expectedDateEnd": max(all_dates).date().isoformat() == "2026-05-04",
        },
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Processed {len(emails)} emails")
    print(f"Date range {output['datasetSummary']['dateRangeDisplay']}")
    print(f"Current week {output['datasetSummary']['currentWeek']['label']}: {current_week_count}")
    print(f"Topics shown {len(topics)}, high-risk current week {len(current_high_risk)}")
    print(f"Wrote {OUT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
