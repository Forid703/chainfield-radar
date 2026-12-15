#!/usr/bin/env python3
"""ChainField Radar: conservative, read-only Web3 opportunity discovery."""
import json, os, re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
SOURCES = {
    "Immunefi bug bounty snapshot": "https://raw.githubusercontent.com/pratraut/Immunefi-Bug-Bounty-Programs-Snapshots/main/projects.json",
    "Immunefi audit competition snapshot": "https://raw.githubusercontent.com/pratraut/Immunefi-Bug-Bounty-Programs-Snapshots/main/audit_competitions.json",
}
FRESHNESS_DAYS = 30
MOBILE_TERMS = ("android", "mobile", "ios", "mobile app", "user experience", "ux")
FRONTEND_TERMS = ("websites and applications", "frontend", "web application", "dapp")
TEST_TERMS = ("testnet", "beta testing", "user testing", "test campaign")
ADVANCED_TERMS = ("smart contract", "solidity", "rust", "formal verification", "runnable poc", "proof of concept")
RESTRICTED_TERMS = ("united states only", "us residents only", "sanctioned countries")
DEPOSIT_TERMS = ("deposit required", "entry fee", "purchase required", "pay to participate")

def fetch_json(url):
    request = Request(url, headers={"User-Agent": "ChainField-Radar/0.2 (read-only)"})
    with urlopen(request, timeout=25) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status} from source")
        return json.loads(response.read().decode("utf-8"))

def records(payload):
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("data", "projects", "programs", "results", "items"):
            if isinstance(payload.get(key), list):
                return [item for item in payload[key] if isinstance(item, dict)]
    return []

def first(obj, *keys):
    for key in keys:
        value = obj.get(key)
        if value not in (None, "", [], {}):
            return value
    return None

def flatten(value):
    if isinstance(value, dict):
        return " ".join(flatten(v) for v in value.values())
    if isinstance(value, list):
        return " ".join(flatten(v) for v in value)
    return str(value or "")

def parse_date(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None

def normalize(item, source):
    name = first(item, "name", "project", "title", "projectName") or "Unnamed programme"
    slug = first(item, "slug", "projectSlug", "id")
    url = first(item, "url", "link", "programUrl", "website")
    if not url and slug:
        url = "https://immunefi.com/bug-bounty/" + str(slug).strip("/") + "/information/"
    reward = first(item, "maximum_reward", "maxBounty", "maximumBounty", "max_bounty", "maxReward", "reward")
    try:
        reward_num = float(re.sub(r"[^0-9.]", "", str(reward))) if reward is not None else 0
    except ValueError:
        reward_num = 0
    technologies = first(item, "technologies") or []
    tags = first(item, "tags") or {}
    general_tags = tags.get("general", []) if isinstance(tags, dict) else []
    program_types = tags.get("programType", []) if isinstance(tags, dict) else []
    details = " ".join((flatten(item), flatten(technologies), flatten(tags))).lower()
    end_date = first(item, "endDate", "end_date", "deadline")
    updated = parse_date(first(item, "updatedDate", "updated_at", "lastUpdated"))
    reward_label = "Up to $" + format(reward_num, ",.0f") + " (source-listed maximum)" if reward_num else "Not stated"
    return {
        "name": str(name), "url": str(url) if url else "https://immunefi.com/bug-bounty/",
        "source": source, "reward_raw": reward_label, "reward_numeric": reward_num,
        "end_date": str(end_date) if end_date else None,
        "updated_date": updated.isoformat() if updated else None,
        "kyc": item.get("kyc") if isinstance(item.get("kyc"), bool) else None,
        "technologies": technologies if isinstance(technologies, list) else [str(technologies)],
        "program_types": program_types if isinstance(program_types, list) else [],
        "general_tags": general_tags if isinstance(general_tags, list) else [],
        "details": details,
    }

def score(item, source_is_fresh):
    text = item["details"]
    points, reasons = 0, []
    if any(term in text for term in MOBILE_TERMS):
        points += 5
        reasons.append("explicit mobile-related wording")
    elif any(term in text for term in FRONTEND_TERMS):
        points += 2
        reasons.append("web/app scope may include interface testing; Android support unconfirmed")
    if any(term in text for term in TEST_TERMS):
        points += 4
        reasons.append("testing/beta wording")
    if item["reward_numeric"] > 0:
        points += 1
        reasons.append("source lists a maximum reward; actual payout is not guaranteed")
    if any(term in text for term in ADVANCED_TERMS):
        points -= 4
        reasons.append("security/technical scope may require specialist skills")
    if item["kyc"] is True:
        points -= 1
        reasons.append("KYC is marked required by source")
    if any(term in text for term in RESTRICTED_TERMS):
        points -= 8
        reasons.append("possible geographic restriction — verify")
    if any(term in text for term in DEPOSIT_TERMS):
        points -= 10
        reasons.append("possible upfront payment — avoid unless independently verified")
    end_date = parse_date(item["end_date"])
    if end_date and end_date < datetime.now(timezone.utc):
        points -= 20
        reasons.append("listed end date has passed")
    if not source_is_fresh:
        points -= 20
        reasons.append("source snapshot is stale; current programme status cannot be trusted")
    reasons.append("India eligibility, Android support, KYC terms and transaction costs require official verification")
    return points, reasons

def main():
    collected, errors, freshness = [], [], {}
    for source, url in SOURCES.items():
        try:
            rows = records(fetch_json(url))
            if not rows:
                raise ValueError("No recognizable programme records")
            normalized = [normalize(row, source) for row in rows]
            dates = [parse_date(item["updated_date"]) for item in normalized if item["updated_date"]]
            latest = max(dates) if dates else None
            age_days = (datetime.now(timezone.utc) - latest).days if latest else None
            is_fresh = age_days is not None and age_days <= FRESHNESS_DAYS
            freshness[source] = {"records": len(rows), "latest_record_update": latest.isoformat() if latest else None,
                                 "age_days": age_days, "fresh_within_30_days": is_fresh}
            for item in normalized:
                item["source_fresh"] = is_fresh
                item["score"], item["reasons"] = score(item, is_fresh)
                collected.append(item)
        except Exception as exc:
            errors.append(f"{source}: {type(exc).__name__}: {exc}")
    unique = {}
    for item in collected:
        key = re.sub(r"[^a-z0-9]", "", item["name"].lower())
        if key and (key not in unique or item["score"] > unique[key]["score"]):
            unique[key] = item
    ranked = sorted(unique.values(), key=lambda item: (item["score"], item["reward_numeric"]), reverse=True)
    shortlist = [item for item in ranked if item["score"] >= 1 and item["source_fresh"]][:10]
    now = datetime.now(timezone.utc)
    snapshot = {
        "generated_utc": now.isoformat(), "freshness_policy_days": FRESHNESS_DAYS,
        "source_freshness": freshness, "candidate_count": len(ranked),
        "shortlist": shortlist, "all_candidates": ranked, "source_errors": errors,
        "disclaimer": "Discovery only. Verify active status, India eligibility, official rules, payout and costs before participating.",
    }
    (DATA_DIR / "latest.json").write_text(json.dumps(snapshot, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [f"# ChainField Radar — {now.strftime('%Y-%m-%d %H:%M UTC')}", "",
             f"Candidates scanned: **{len(ranked)}**", "",
             "**Safety:** This is not proof that an opportunity is open or that an Indian participant is eligible. Verify official rules. Never pay to unlock a reward or share wallet secrets.", "",
             "## Source freshness"]
    for source, meta in freshness.items():
        age = f"{meta['age_days']} days old" if meta["age_days"] is not None else "update date unavailable"
        state = "fresh" if meta["fresh_within_30_days"] else "STALE — excluded from shortlist"
        lines.append(f"- {source}: {meta['records']} records; latest update {age}; {state}.")
    if errors:
        lines += ["", "## Source errors"] + [f"- {error}" for error in errors]
    lines += ["", "## Shortlist"]
    if not shortlist:
        lines.append("No current, fresh, verified-fit opportunities surfaced. Stale data is deliberately not presented as actionable.")
    for index, item in enumerate(shortlist, 1):
        kyc = "Required" if item["kyc"] is True else "Not marked required" if item["kyc"] is False else "Unclear"
        lines += [f"### {index}. {item['name']}", f"- Listed maximum: {item['reward_raw']}",
                  f"- KYC: {kyc}", f"- Fit score: {item['score']}",
                  f"- Signals: {', '.join(item['reasons'])}", f"- Programme page: {item['url']}",
                  "- Verify India eligibility, active status, scope, payout terms and any gas/deposit before acting.", ""]
    report = "\n".join(lines) + "\n"
    (DATA_DIR / "latest.json").write_text(json.dumps(snapshot, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "latest.md").write_text(report, encoding="utf-8")
    print(report)
    token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat_id:
        import urllib.parse
        body = urllib.parse.urlencode({"chat_id": chat_id, "text": report[:3900],
                                       "disable_web_page_preview": "true"}).encode()
        request = Request(f"https://api.telegram.org/bot{token}/sendMessage", data=body)
        with urlopen(request, timeout=20) as response:
            if response.status != 200:
                raise RuntimeError("Telegram delivery failed")
        print("Telegram digest sent.")
    else:
        print("Telegram not configured; report saved in data/latest.md.")

if __name__ == "__main__":
    main()
