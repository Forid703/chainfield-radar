#!/usr/bin/env python3
"""ChainField Radar: read-only Web3 opportunity discovery.

Consumes the public Immunefi program snapshot mirror. The mirror is third-party;
all candidates must be verified on the linked official programme page.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
SOURCES = {
    "Immunefi bug bounties": "https://raw.githubusercontent.com/pratraut/Immunefi-Bug-Bounty-Programs-Snapshots/main/projects.json",
    "Immunefi audit competitions": "https://raw.githubusercontent.com/pratraut/Immunefi-Bug-Bounty-Programs-Snapshots/main/audit_competitions.json",
}
MOBILE_TERMS = ("android", "mobile", "ios", "app", "wallet", "dapp", "webapp", "frontend", "user experience", "ux")
TEST_TERMS = ("testnet", "test network", "beta", "public testing", "user testing", "test campaign")
ADVANCED_TERMS = ("smart contract", "solidity", "rust", "formal verification", "exploit", "cryptography", "protocol")
RESTRICTED_TERMS = ("united states only", "us residents only", "sanctioned countries")
DEPOSIT_TERMS = ("deposit required", "entry fee", "purchase required", "pay to participate")

def fetch_json(url: str):
    req = Request(url, headers={"User-Agent": "ChainField-Radar/0.1 (read-only opportunity discovery)"})
    with urlopen(req, timeout=25) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status} from source")
        return json.loads(response.read().decode("utf-8"))

def records(payload):
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for key in ("data", "projects", "programs", "results", "items"):
            if isinstance(payload.get(key), list):
                return [x for x in payload[key] if isinstance(x, dict)]
    return []

def first(obj, *keys):
    for key in keys:
        value = obj.get(key)
        if value not in (None, "", [], {}):
            return value
    return None

def as_text(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value or "")

def normalize(item, source):
    name = first(item, "name", "project", "title", "projectName") or "Unnamed programme"
    slug = first(item, "slug", "projectSlug", "id")
    url = first(item, "url", "link", "programUrl", "website")
    if not url and slug:
        url = "https://immunefi.com/bug-bounty/" + str(slug).strip("/") + "/information/"
    reward = first(item, "maxBounty", "maximumBounty", "max_bounty", "maxReward", "reward")
    status = as_text(first(item, "status", "state", "programStatus")).lower()
    details = " ".join(as_text(v) for v in item.values()).lower()
    try:
        reward_num = float(re.sub(r"[^0-9.]", "", str(reward))) if reward is not None else 0
    except ValueError:
        reward_num = 0
    return {
        "name": as_text(name),
        "url": as_text(url) if url else "https://immunefi.com/bug-bounty/",
        "source": source,
        "reward_raw": as_text(reward) if reward is not None else "Not stated",
        "reward_numeric": reward_num,
        "status": status or "unverified",
        "details": details,
        "raw": item,
    }

def score(item):
    text = item["details"]
    points, reasons = 0, []
    if any(t in text for t in MOBILE_TERMS):
        points += 3; reasons.append("mobile/app-related wording")
    if any(t in text for t in TEST_TERMS):
        points += 4; reasons.append("testing/beta wording")
    if item["reward_numeric"] > 0:
        points += 2; reasons.append("reward amount present")
    if any(t in text for t in ADVANCED_TERMS):
        points -= 2; reasons.append("may require specialist security skills")
    if any(t in text for t in RESTRICTED_TERMS):
        points -= 8; reasons.append("possible geographic restriction — verify")
    if any(t in text for t in DEPOSIT_TERMS):
        points -= 10; reasons.append("possible upfront payment — avoid unless independently verified")
    if item["status"] and any(t in item["status"] for t in ("closed", "paused", "inactive", "ended")):
        points -= 10; reasons.append("programme may not be active")
    # Country eligibility, KYC and gas/deposit requirements are not inferred.
    reasons.append("India eligibility, KYC and transaction costs: verify on official rules")
    return points, reasons

def main():
    collected, errors = [], []
    for source, url in SOURCES.items():
        try:
            rows = records(fetch_json(url))
            if not rows:
                raise ValueError("Source returned no recognizable programme records")
            collected.extend(normalize(row, source) for row in rows)
        except Exception as exc:
            errors.append(f"{source}: {type(exc).__name__}: {exc}")

    # Deduplicate on normalized programme name.
    unique = {}
    for item in collected:
        key = re.sub(r"[^a-z0-9]", "", item["name"].lower())
        if not key:
            continue
        points, reasons = score(item)
        item["score"] = points
        item["reasons"] = reasons
        if key not in unique or points > unique[key]["score"]:
            unique[key] = item

    ranked = sorted(unique.values(), key=lambda x: (x["score"], x["reward_numeric"]), reverse=True)
    # Show a small shortlist, but retain the full raw candidate set in JSON.
    shortlist = [x for x in ranked if x["score"] >= 1][:10]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    snapshot = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_note": "Immunefi data is supplied by a third-party public snapshot mirror; verify every item on the official programme page.",
        "candidate_count": len(ranked),
        "shortlist": shortlist,
        "all_candidates": ranked,
        "source_errors": errors,
    }
    (DATA_DIR / "latest.json").write_text(json.dumps(snapshot, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [f"# ChainField Radar — {today}", "", f"Candidates discovered: **{len(ranked)}**", ""]
    lines += ["**Important:** This is a discovery shortlist, not confirmation that a programme is open or that an Indian participant is eligible. Verify the official rules before doing anything.", ""]
    if errors:
        lines += ["## Source warnings"] + [f"- {e}" for e in errors] + [""]
    if not shortlist:
        lines += ["No candidates met the initial scoring threshold today. This is preferable to inventing opportunities."]
    for i, item in enumerate(shortlist, 1):
        lines += [
            f"## {i}. {item['name']}",
            f"- **Discovery source:** {item['source']}",
            f"- **Listed reward:** {item['reward_raw']}",
            f"- **Radar score:** {item['score']}",
            f"- **Why surfaced:** {', '.join(item['reasons'])}",
            f"- **Programme page:** {item['url']}",
            "- **Before participating:** confirm active status, India eligibility, KYC, scope, safe-harbour terms, gas/deposit requirements and payout conditions.",
            "",
        ]
    report = "\n".join(lines) + "\n"
    (DATA_DIR / "latest.md").write_text(report, encoding="utf-8")
    print(report)

    token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat_id:
        import urllib.parse
        from urllib.request import Request, urlopen
        message = report[:3900]
        body = urllib.parse.urlencode({"chat_id": chat_id, "text": message, "disable_web_page_preview": "true"}).encode()
        req = Request(f"https://api.telegram.org/bot{token}/sendMessage", data=body)
        with urlopen(req, timeout=20) as response:
            if response.status != 200:
                raise RuntimeError("Telegram delivery failed")
        print("Telegram digest sent.")
    else:
        print("Telegram not configured; report saved to data/latest.md.")

if __name__ == "__main__":
    main()
