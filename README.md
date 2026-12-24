# Rowpadi — Confidential Pocket

**Your money padi.** A naira-first stablecoin wallet for everyday people in Nigeria: hold dollars, think in naira, get things done in a few taps — without putting your whole financial life on display.

[![CI](https://github.com/Rowlandpayz95/rowpadi-confidential-pocket/actions/workflows/ci.yml/badge.svg)](https://github.com/Rowlandpayz95/rowpadi-confidential-pocket/actions/workflows/ci.yml)

- **Live demo (test money only):** https://demo.rowpadi.com
- **Demo repo:** https://github.com/Rowlandpayz95/rowpadi-demo
- **Hackathon:** BNB Privacy Hackathon — one Rowpadi project applying to the NEAR Intents Confidential Intents and Hinkal tracks.

> ⚠️ Not audited. Demo/test foundation only — do not use with real funds beyond the documented tiny tests. Never enter a real PIN, seed phrase, password or API key in the demo.

## Quickstart (tests, no keys, no funds)
Requires Python 3.12 (standard library only, nothing to install).
```bash
git clone https://github.com/Rowlandpayz95/rowpadi-confidential-pocket.git
cd rowpadi-confidential-pocket
python3 -m unittest discover -s tests   # 29 mocked tests, no network
```
Dry quotes (optional, needs your own NEAR Intents partner key, server-side only — see `.env.example` placeholders; never commit real values):
```bash
ONECLICK_API_KEY=... NEAR_ACCOUNT_ID=you.near BSC_REFUND_ADDRESS=0xYourBscAddress python3 src/quote_client.py
```
All code defaults to dry/preview. Real-funds calls refuse to run unless `ROWPADI_ALLOW_REAL_FUNDS=1` **and** `confirm_real_funds=True` are both set for an approved tiny test.

## Architecture
```text
BSC USDT/USDC (public deposit)
        │
        ▼  shield — recipientType: CONFIDENTIAL_INTENTS
NEAR confidential balance (balance/history confidential)
        │
        ├── signed-intent private/agent spends inside the balance
        │
        ▼  unshield — two legs: confidential → public Intents → BSC
BSC USDT/USDC (public payout)
```
- **Main pocket** — everyday spending, public settlement.
- **Private pocket** — embedded NEAR Confidential Intents balance: shield in, signed-intent spends, unshield out. Balance confidential, legs public — deposit/payout stay visible and can be paired by amount/timing. We never call it anonymous or untraceable.
- **Saving pocket** — goal/lock segregation only. No interest, not a bank deposit, not NDIC-insured.
- **Safety PIN** — decoy balance hiding Private/Saving/AI Vault.
- **Payment links** — request/send, including Private Link (72-hour expiry) using Hinkal on BNB Chain; in-app creation is preview in the demo, the rail behind it was tested for real (below).
- **AI Vault** — on-device user-key encryption in the demo today; private AI inside a sealed TEE is Phase 2, not live.

Privacy is gated behind identity verification: private from the public, not from regulators. Screening and user-authorised disclosure are part of the model. Full detail: `docs/architecture.md`.

## Proof (real tiny tests)
- BSC → NEAR confidential balance shield, fee $0; two-leg unshield back to BSC returned **0.990037 USDT** (20 Dec 2026, ~1 cent fees).
- Repeat cycle 21 Dec: **0.990039 USDT** and **0.989996 USDC** returned. Settlement timing varies (29 seconds to ~18 minutes observed); we never promise instant payout.
- Hinkal Private Link rail via Partner API: **1.4 USDT sent, 1.350859 USDT paid out in 65 seconds** (22 Dec, fee ~5 cents + gas).
- Naira collection tested in **sandbox only** (Paystack/Monnify, fake money). No live ramp or gift-card partner is signed yet.

## Code map
- `src/common.py` — real-funds guard, decimal helpers, HTTP/error mapping.
- `src/oneclick_client.py` — quote/shield/unshield/User-Session builders.
- `src/agent_client.py` — agent policy/grant/execution builders.
- `src/status_client.py` — status poller (SUCCESS only is success).
- `src/quote_client.py` — dry-quote CLI only.
- `tests/` — 29 mocked unit tests, no network, no funds.
- `docs/` — architecture, spike results, judge test script.

## Prior-work disclosure
Rowpadi design/demo/testnet prototype (simulated pockets, Safety PIN, payment links, agent mode, aggregator UI, deck/roadmap) began 2026-12-15 by Rowland / Rowlandpayz Exchange Ltd. No real Confidential Intents integration existed; Private pocket was simulated.
Judged hackathon work: working 1Click Confidential Intents integration (BSC USDT/USDC -> shield -> Private pocket -> private/agent payment -> unshield BSC), public codebase, docs, demo proof.

## Privacy honesty
Basic/advanced foreign-to-foreign confidential swaps settle privately but BSC deposit/payout remain public. Same-chain BSC->BSC confidential swap is NOT supported today. Payout legs can be paired by timing/amount; "private from the public, not from regulators"; screening/disclosure apply. See docs/architecture.md.

## Architecture
- Main pocket: BSC USDT/USDC (public settlement).
- Private pocket: NEAR Confidential Intents balance via 1Click API. Shield in with recipientType CONFIDENTIAL_INTENTS; private/agent payments via signed intents; unshield via two legs (confidential -> public Intents -> BSC).
- Agent mode: scoped private payments (see src/agent_client.py).

## Run tests (no keys, no funds)
`python3 -m unittest discover -s tests` (29 mocked tests).

## Dry quote (optional, your key server-side only)
`ONECLICK_API_KEY=... NEAR_ACCOUNT_ID=you.near BSC_REFUND_ADDRESS=0xYourBscAddress python3 src/quote_client.py`

## Real-funds guard
All code defaults to dry/preview. Real-funds calls refuse unless `ROWPADI_ALLOW_REAL_FUNDS=1` AND `confirm_real_funds=True` for an approved tiny test.

## Proof
See docs/spike-results.md: BSC->NEAR confidential shield (fee $0) and two-leg unshield back to BSC completed (0.990037 USDT returned, 20 Dec 2026). Repeat cycle 21 Dec: 0.990039 USDT and 0.989996 USDC returned (settlement timing varies, 29 seconds to ~18 minutes observed). Demo UI: demo.rowpadi.com (test money only).

## Judge test script
See docs/judge-test-script.md
