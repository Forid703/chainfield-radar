# ChainField Radar

A scheduled, read-only Web3 opportunity discovery prototype.

## Current scope

- Reads two public Immunefi programme snapshot files (bug-bounty listings and audit competitions).
- Normalizes programme names, listed maximum rewards, KYC flags, technologies, tags and end dates.
- Scores for explicit mobile/testing signals while penalizing specialist security requirements, expired competitions and stale source data.
- Deduplicates by normalized programme name.
- Saves `data/latest.json` and `data/latest.md`.
- Can send a Telegram digest when repository secrets are configured.

## Important limitations

This is **not yet a broad opportunity crawler**. Its first source adapter is a third-party GitHub snapshot mirror, not a live official API. The scanner checks the newest record update date and excludes a source from the actionable shortlist if its newest update is more than 30 days old. A stale or empty shortlist is intentional; it must never make old campaigns look active.

The source data does not reliably establish India eligibility, Android support, payout probability, gas costs or whether every programme remains open. Check the official programme rules before participating. A listed maximum reward is not an expected or guaranteed payment.

## Run locally

Requires Python 3.10+ and no third-party Python packages:

```bash
python -m unittest discover -s tests -v
python src/radar.py
```

## GitHub Actions

The workflow runs daily at 19:00 India Standard Time (GitHub may delay scheduled runs) and can also be started manually from the Actions tab using **ChainField Radar → Run workflow**.

## Telegram (optional)

Add these as repository Actions secrets; never commit credentials:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

Without both secrets, reports are still committed to `data/`.

## Safety boundaries

- Discovery only: no wallet connections, signing, transactions, deposits, trading, KYC automation, exploit attempts or bounty submissions.
- Never store seed phrases or private keys.
- Do not pay to unlock a reward or share wallet secrets.
- Token-denominated rewards are variable and are not guaranteed cash.
