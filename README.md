# ChainField Radar

An automated, read-only radar for discovering legitimate Web3 earning opportunities.

## What it will do
- Collect opportunities from configured public sources.
- Filter for India eligibility, Android/mobile feasibility, low or zero upfront cost, and meaningful rewards.
- Score and deduplicate findings.
- Send a concise daily digest when Telegram notifications are configured.

## Safety boundaries
- Discovery only: no wallet connections, signing, transactions, deposits, trading, KYC automation, exploit attempts, or bounty submissions.
- Never store seed phrases or private keys.
- Treat token rewards as variable, not guaranteed cash.
- Verify every opportunity on its official page before participating.

## Status
Initial repository setup. The first implementation will use a small, auditable source list and conservative filtering. Unsupported eligibility or reward details will be marked **unverified**, not guessed.

## Configuration
Telegram credentials, if enabled later, belong in GitHub Actions repository secrets:
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

Do not put credentials in source files or commit them.
