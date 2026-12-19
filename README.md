# Rowpadi — Confidential Pocket (BNB Privacy Hackathon)

Naira-first stablecoin wallet; Private pocket via NEAR Confidential Intents.
Track: NEAR Intents — Confidential Intents. Demo: https://demo.rowpadi.com

## Prior-work disclosure
Rowpadi design/demo/testnet prototype (simulated pockets, Safety PIN, payment links, agent mode, aggregator UI, deck/roadmap) began 2026-12-15 by Rowland / Rowlandpayz Exchange Ltd. No real Confidential Intents integration existed; Private pocket was simulated.
Judged hackathon work: working 1Click Confidential Intents integration (BSC USDT/USDC -> shield -> Private pocket -> private/agent payment -> unshield BSC), public codebase, docs, demo proof.

## Privacy honesty
Basic/advanced foreign-to-foreign confidential swaps settle privately but BSC deposit/payout remain public/pairable; not unlinkable. Rowpadi uses embedded confidential balance: shield in (recipientType CONFIDENTIAL_INTENTS), signed-intent spends, unshield out. Privacy from public, never anonymity from regulators; high-KYC gate, ingress screening.

## Status 2026-12-18 evening
- Partner keys generated (Distribution Channel + Agent API), stored in Secure Vault, never in repo/chat.
- Authenticated dry quotes verified: public/basic/advanced 201 (10 BSC USDT -> 9.994052 NEAR USDT), shield CONFIDENTIAL_INTENTS 201 (10 -> 10.0, zero withdraw fee). Confidential gate cleared.
- Agent API read-only verified: whoami/network/quotas 200, mainnet `outlayer.near`, near/passkey owners, operational.
- Foundation built: `src/common.py` (real-funds guard, decimals), `src/oneclick_client.py` (quote/shield/unshield/User-Session builders), `src/agent_client.py` (policy/grant/execution builders), `src/status_client.py` poller. 29 mocked unit tests pass: `python3 -m unittest discover -s tests`.
- No real funds moved, no deposit address created, no agent created. Next: Rowland approves dedicated wallet + tiny BSC USDT test, owner NEAR account/passkey for User-Session + agent_create/grant_issue signatures.
- See docs/architecture.md and docs/spike-results.md.
