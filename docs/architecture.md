# Architecture — Rowpadi Confidential Pocket

Updated 2026-12-18. Status: dry quotes + read-only Agent checks verified with
partner keys (Secure Vault). No real funds moved, no deposit address created,
no agent created. All code defaults to dry/preview and refuses real calls
without env flag + explicit confirmation (see Safety).

## Exact flow

1. **BSC deposit (public).** User sends BSC USDT/USDC (18 decimals) to the
   1Click deposit address from a non-dry quote. This leg is a public BSC
   transaction. Refund address is the user's own BSC address.
2. **Shield (public -> confidential).** Quote same asset in/out,
   `depositType: ORIGIN_CHAIN`, `recipientType: CONFIDENTIAL_INTENTS`,
   `confidentiality: basic`, `slippageTolerance: 0`. 1Click credits the
   recipient's embedded confidential balance (`intents.far`, IMT balance)
   in one hop; no generate/submit-intent needed for origin-chain shield.
   Verified dry 2026-12-18: 10 BSC USDT -> 10.0 shielded, zero withdraw fee.
   Alternative INTENTS-funded shield needs signed-intent execution.
3. **Confidential balance (private).** Balance/history are not on public
   NEAR and there is no public `intents.far` RPC. Read via 1Click
   `GET /v0/account/balances` / `GET /v0/account/history` (history
   invite-only) with a User-Session bearer token. Entries with
   `source: private` are confidential balances, reported under public asset
   ids (`imt:` prefix stripped).
4. **Private / agent spend (confidential).** Two routes:
   - Wallet route: quote with `depositType: CONFIDENTIAL_INTENTS`, then
     signed-intent execution: `POST /v0/generate-intent` (depositAddress,
     signerId, standard) -> owner wallet signs payload unchanged ->
     `POST /v0/submit-intent` (`type: swap_transfer`, signedData) ->
     poll `GET /v0/status`.
   - Agent route: Agent API agent holds its own confidential balance.
     Owner signs `agent_create` (complete policy: actions/assets/limits/
     destinations/budget, `confidential: true`) then `grant_issue`
     (commitment of backend grant token). Backend then calls
     transfer/withdraw/swap/shield with partner key + grant token +
     Idempotency-Key; policy decides, owner does not sign each action.
     This is Rowpadi agent mode: limits, allowlist destinations, budget,
     revoke grant / freeze agent.
5. **Unshield / exit (confidential -> public).** Wallet route: quote
   `depositType: CONFIDENTIAL_INTENTS`, `recipientType: INTENTS` (or
   `DESTINATION_CHAIN` for BSC payout), `refundType: CONFIDENTIAL_INTENTS`,
   same asset, signed-intent execution, poll status. Agent route:
   `unshield` is always refused (`public_balance_exit_only`); `withdraw`
   from confidential balance to BSC/NEAR is the exit (dry preview first).
6. **BSC payout (public).** Final leg is a public BSC transaction to the
   user's address. Shield-in and payout legs can be paired by timing/value
   by an observer; holding/spending inside the confidential balance between
   them is what breaks the simple pairing. Never market unlinkability.

## Public vs confidential

- Public: BSC deposit, BSC payout, shield/unshield bridge legs on NEAR
  (`nearTxHashes` carries shield/unshield hashes), foreign-to-foreign
  basic/advanced swap deposit+payout.
- Confidential: balance, history, swaps/transfers inside `intents.far`,
  agent actions on confidential balance.
- Basic/advanced foreign-to-foreign mode settles the swap privately but
  deposit/payout stay public/pairable. Rowpadi's Private pocket is the
  embedded-balance path above, not that mode alone.
- Privacy from the public, never anonymity from regulators: high-level KYC
  before Private pocket, ingress screening, monitoring. Safety PIN decoy
  hides the Private pocket in-app.

## Auth pieces (none interchangeable)

- Partner key (`X-API-Key`, server-side, Secure Vault): authenticates the
  integration; required for confidential quotes (401 without it, verified),
  generate/submit-intent, Agent API backend calls.
- User-Session (`Authorization: Bearer`): proves account ownership for
  balances/history. Owner wallet signs an empty intent (`intents: []`,
  timestamped versioned nonce, salt `e110f317`, start time within 5 min)
  and backend posts it as `signedData` to `POST /v0/auth/authenticate`.
  NEAR signer: `nep413`, signer_id = NEAR account, public key registered
  on `intents.near` via `add_public_key` first. Passkey: `webauthn`.
  Refresh token is a credential: store securely, never log.
- Agent grant token (`X-Grant-Token`, `ngt_...`): backend-created secret,
  owner signs only its commitment. Policy = what, grant = who.

## Decimals (explicit everywhere)

BSC USDT/USDC = 18dp. NEAR USDT/USDC = 6dp. Confidential balance holding
BSC-origin asset uses that asset id; confirm unshield asset/decimals with
NEAR before real exit. `src/common.py` converts and refuses truncation.

## Code map

- `src/common.py` — real-funds guard, decimal helpers, HTTP + error mapping
  (401 confidential -> ConfidentialAuthRequired).
- `src/oneclick_client.py` — quote builders (public/basic/advanced/shield/
  unshield/private-spend, dry default), versioned nonce, User-Session
  request builders, balances/history reads, generate/submit intent.
- `src/agent_client.py` — whoami/network/quotas/tokens/status reads, policy
  + agent_create/grant_issue builders, shield/transfer/withdraw/swap
  builders + guarded execution, idempotency keys.
- `src/status_client.py` — status poller; SUCCESS only is success,
  REFUNDED/FAILED final, unknown keeps polling.
- `src/quote_client.py` — dry-quote CLI only.
- `tests/` — 29 mocked unit tests, no network, no funds.

## Safety checklist before any real test

- Dedicated hackathon wallet/NEAR account, never Rowland's main funds.
- Tiny cap approved by Rowland in advance (e.g. 5-10 USDT total), refund
  BSC address = same dedicated wallet, verified character by character.
- Dry quote first, check amountOut/fees/ETA, screenshot for record.
- Guard: `ROWPADI_ALLOW_REAL_FUNDS=1` + `confirm_real_funds=True` only for
  the approved call, unset immediately after.
- Poll status to final; REFUNDED/FAILED is failure, investigate, do not retry
  blindly with a new quote. Keep depositAddress + tx hashes as judge proof.
- Keys/tokens never in chat, repo, screenshots, logs or frontend.

## Judge demo sequence (tiny amounts)

1. demo.rowpadi.com, simulated vs live labels, privacy honesty.
2. Dry quotes live: public/basic/advanced/shield numbers.
3. Shield tiny BSC USDT into Private pocket; show public BSC leg + status
   SUCCESS, balance visible only in-app via User-Session.
4. Private transfer or agent payment inside policy limits; show log, then
   revoke grant / freeze.
5. Safety PIN decoy: Private pocket absent.
6. Unshield/withdraw tiny amount to BSC; explorer receipt for payout leg.
7. Explainer: public legs vs confidential balance, KYC/screening.

## Open questions for NEAR

1. Private send: does `recipientType: CONFIDENTIAL_INTENTS` credit another
   user's confidential balance directly, or must recipient shield first?
2. Unshield to BSC directly (`DESTINATION_CHAIN`) vs via public Intents:
   asset id, decimals, fees, refund behaviour on failure?
3. User-Session for passkey/NEAR Auth MPC signers: exact signer_id and
   add_public_key flow for consumer onboarding?
4. History invite-only: can hackathon partner key access it?
5. Agent grant commitment encoding (SHA-256 hex vs base64url) and owner
   descriptor exact shape for passkey owners?
6. Agent funding from BSC: deposit address asset/chain support for BSC USDT?
7. Nigeria eligibility/payout and NEAR track judging criteria (HackQuest).

Sources: docs.near-intents.org confidential-swaps, confidential-liquidity,
signed-intent-execution, authenticate-user-with-signed-data, signing-intents,
agent-api create-an-agent / issue-a-grant / executions / policies-and-limits
(accessed 2026-12-18).
