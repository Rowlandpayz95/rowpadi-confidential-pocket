# Dry-quote spike 2026-12-18 (no funds, dry=true)
Fix: identifying User-Agent + Accept header resolved Cloudflare 403/1010 (python-urllib default UA blocked); valid refund placeholder resolved 400.
- public BSC USDT->NEAR USDT: 201, in 10.0 ($9.99), out 9.994152 ($9.984), minOut 9.894210, timeEstimate 37s, withdrawFee 2828 (NEAR USDT base units), refundFee 10054498946304970 (BSC base units ~0.01005 USDT).
- basic: 401 User authentication is required for confidential intent quotes
- advanced: 401 same
- shield CONFIDENTIAL_INTENTS: 401 same
Blocker: Partner JWT + confidential enablement required. Apply partners.near-intents.org, request access/KYC-KYB, ask NEAR team enable Confidential Intents on JWT (invite/whitelist per terms), store server-side X-API-Key.

## Authenticated rerun 2026-12-18 evening (partner key, dry=true, no funds)
Rowland registered at partners.near-intents.org as Rowlandpayz Exchange Ltd (Rowpadi), Wallet distribution, generated Distribution Channel key labelled rowpadi-hackathon, stored in Secure Vault (never in chat/repo).
- public BSC USDT->NEAR USDT: 201, in 10.0, out 9.994052, 37s
- basic confidential: 201, out 9.994052, 37s (was 401 unauthenticated)
- advanced confidential: 201, out 9.994052, 37s (was 401)
- shield CONFIDENTIAL_INTENTS: 201, out 10.0, withdrawFee 0, 35s (was 401)
Conclusion: Confidential Intents is enabled on the self-serve partner key. Gate cleared for building shield/private/unshield. Real deposit execution still untested.

## Agent API check 2026-12-18 evening (read-only)
Rowland generated Agent API key labelled rowpadi-agent, stored in Secure Vault.
- GET /v1/whoami: 200, key + tenant IDs returned
- GET /v1/network: 200, mainnet, contract outlayer.near, owner types near/passkey, one_click/custody/near operational
- GET /v1/quotas: 200, daily_agents 1000, 4000 req/min partner, 1500 req/min key, usage 0 agents
Agent creation/grants/funds untested.
