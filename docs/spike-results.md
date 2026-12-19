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

## Real tiny test 2026-12-19 (real funds, Rowland approved)
Shield: 2.0 USDC BSC (BEP20) -> confidential balance rowlandpayz.near, out 2.0, fee 0, SUCCESS 12:01 UTC. BSC tx 0x2254e76df61ed1532f95155cd29ed24916d0002855293ed3137375339bf9eee7, intent BT3a9jfXpccg6B5C2gmydUvz9uGWEQRqAbAXJQ7qAQ4D. Verified near.com overview 2 USDC confidential.
Unshield: 2.0 USDC confidential -> 1.989955883971184827 USDC BSC wallet 0xF932991648b729fc375Dc2757D8C002825c36BCD, fee ~0.01004, SUCCESS 13:32 UTC via near.com Universal Send (USDC, BNB Smart Chain), tx 66A3AB31mgfBwk1hhvEWtYxYxiHGmp4gtoVuawU2LiDN. Verified BSC balance 2.977170232733759 USDC, confidential $0.
API lesson: POST /v0/generate-intent requires "type":"swap_transfer" (400 without, 201 with); client fixed. Mobile near-connect signing pages failed; official near.com completed unshield. nearcom CLI connected read-only; payment requests not yet offered for account.
