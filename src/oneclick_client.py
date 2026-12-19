#!/usr/bin/env python3
"""NEAR Intents 1Click client: quotes, signed-intent builders, User-Session reads.

Safety: quotes are dry=True by default. Any dry=False quote (which creates a
real deposit address) and any submit-intent call requires the real-funds guard
in common.require_real_funds. Partner key is passed in by the caller / env and
never stored or logged here. User-Session bearer tokens are passed in per call
and never stored.
Docs: https://docs.near-intents.org/integration/distribution-channels/1click-api/quickstart/confidential-swaps
      https://docs.near-intents.org/integration/distribution-channels/1click-api/quickstart/signed-intent-execution
      https://docs.near-intents.org/api-reference/user-auth/authenticate-user-with-signed-data
"""
import base64, datetime, json, os, secrets, urllib.parse
from common import http_json, require_real_funds, to_atomic

BASE = "https://1click.chaindefuser.com"
# Verified in 1Click token list / dry quotes 2026-12-18. BSC = 18dp, NEAR = 6dp.
BSC_USDT = "nep141:bnb-0x55d398326f99059ff775485246999027b3197955.omdep.near"
NEAR_USDT = "nep141:usdt.tether-token.near"
BSC_DECIMALS = 18
NEAR_DECIMALS = 6
CONFIDENTIALITY = {"public", "basic", "advanced"}
SIGNING_STANDARDS = {"nep413", "erc191", "raw_ed25519", "webauthn", "ton_connect", "sep53", "tip191"}
# Production versioned-nonce salt from official docs.
VERSIONED_NONCE_SALT = bytes.fromhex("e110f317")

def _deadline(hours=2):
    return (datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")

def build_quote(*, origin_asset, destination_asset, amount_atomic, recipient,
                deposit_type="ORIGIN_CHAIN", recipient_type="DESTINATION_CHAIN",
                refund_to=None, refund_type=None, confidentiality="public",
                dry=True, slippage_bps=100, deadline=None, swap_type="EXACT_INPUT"):
    if confidentiality not in CONFIDENTIALITY:
        raise ValueError(f"confidentiality must be one of {sorted(CONFIDENTIALITY)}")
    if int(amount_atomic) <= 0:
        raise ValueError("amount_atomic must be greater than zero")
    body = {
        "dry": bool(dry), "swapType": swap_type, "slippageTolerance": int(slippage_bps),
        "originAsset": origin_asset, "destinationAsset": destination_asset,
        "amount": str(amount_atomic), "depositType": deposit_type,
        "recipient": recipient, "recipientType": recipient_type,
        "confidentiality": confidentiality, "deadline": deadline or _deadline(),
    }
    if refund_to is not None:
        body["refundTo"] = refund_to
        body["refundType"] = refund_type or deposit_type
    return body

def build_foreign_quote(amount_usdt, recipient, refund_bsc_address,
                        confidentiality="public", dry=True, **kw):
    """BSC USDT (18dp) -> NEAR USDT (6dp). basic/advanced = confidential swap,
    but BSC deposit/payout legs stay public and pairable; never call unlinkable."""
    return build_quote(origin_asset=BSC_USDT, destination_asset=NEAR_USDT,
                       amount_atomic=to_atomic(amount_usdt, BSC_DECIMALS),
                       recipient=recipient, refund_to=refund_bsc_address,
                       refund_type="ORIGIN_CHAIN", confidentiality=confidentiality,
                       dry=dry, **kw)

def build_shield_quote(amount_usdt, recipient_account, refund_bsc_address,
                       dry=True, from_origin_chain=True, **kw):
    """Shield into embedded confidential balance. Same asset in/out, slippage 0.
    Origin-chain form: BSC deposit -> confidential mint in one hop (verified dry
    201, 10 -> 10.0, zero withdraw fee). INTENTS form funds from public balance
    and then needs signed-intent execution."""
    return build_quote(
        origin_asset=BSC_USDT, destination_asset=BSC_USDT,
        amount_atomic=to_atomic(amount_usdt, BSC_DECIMALS),
        recipient=recipient_account, recipient_type="CONFIDENTIAL_INTENTS",
        deposit_type="ORIGIN_CHAIN" if from_origin_chain else "INTENTS",
        refund_to=refund_bsc_address if from_origin_chain else recipient_account,
        refund_type="ORIGIN_CHAIN" if from_origin_chain else "INTENTS",
        confidentiality="basic", dry=dry, slippage_bps=0, **kw)

def build_unshield_quote(amount_usdt, recipient_account, dry=True,
                         to_destination_chain=False, destination_recipient=None, **kw):
    """Unshield: confidential balance -> public Intents (default) via signed
    intent, or -> destination chain. Same BSC-USDT asset id; amount is 18dp
    atomic because the confidential balance holds the BSC-origin asset.
    Confirm asset/decimals with NEAR before any real unshield (open question)."""
    if to_destination_chain:
        if not destination_recipient:
            raise ValueError("destination_recipient required for chain unshield")
        recipient, recipient_type = destination_recipient, "DESTINATION_CHAIN"
    else:
        recipient, recipient_type = recipient_account, "INTENTS"
    return build_quote(
        origin_asset=BSC_USDT, destination_asset=BSC_USDT,
        amount_atomic=to_atomic(amount_usdt, BSC_DECIMALS),
        recipient=recipient, recipient_type=recipient_type,
        deposit_type="CONFIDENTIAL_INTENTS",
        refund_to=recipient_account, refund_type="CONFIDENTIAL_INTENTS",
        confidentiality="basic", dry=dry, slippage_bps=0, **kw)

def build_private_spend_quote(amount_usdt, recipient_account, dry=True, **kw):
    """Spend from confidential balance to another confidential balance.
    Execution is signed-intent (generate-intent -> wallet signs -> submit-intent).
    Whether recipientType CONFIDENTIAL_INTENTS credits another user directly is
    an open NEAR question; builder is shape-only until confirmed."""
    return build_quote(
        origin_asset=BSC_USDT, destination_asset=BSC_USDT,
        amount_atomic=to_atomic(amount_usdt, BSC_DECIMALS),
        recipient=recipient_account, recipient_type="CONFIDENTIAL_INTENTS",
        deposit_type="CONFIDENTIAL_INTENTS",
        refund_to=recipient_account, refund_type="CONFIDENTIAL_INTENTS",
        confidentiality="basic", dry=dry, slippage_bps=0, **kw)

def timestamped_versioned_nonce(now=None, random_bytes=None):
    """Base64 versioned nonce: salt(4) + start_ns LE(8) + random(7), per docs.
    Server rejects start times >5 minutes off; plain random nonce is invalid."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    start_ns = int(now.timestamp() * 1_000_000_000)
    inner = start_ns.to_bytes(8, "little") + (random_bytes or secrets.token_bytes(7))
    if len(inner) != 15:
        raise ValueError("random_bytes must be 7 bytes")
    return base64.b64encode(VERSIONED_NONCE_SALT + inner).decode()

def build_empty_intent_message(signer_id, deadline=None):
    """Unsigned message string the wallet signs for User-Session auth."""
    return json.dumps({
        "signer_id": signer_id,
        "deadline": deadline or (datetime.datetime.now(datetime.timezone.utc)
                     + datetime.timedelta(seconds=60)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "intents": [],
    }, separators=(",", ":"))

def build_user_session_request(signed_data):
    """POST /v0/auth/authenticate body. signed_data must already be signed by
    the account owner's wallet; this builder holds no signing keys."""
    if not isinstance(signed_data, dict) or "standard" not in signed_data:
        raise ValueError("signed_data must be a MultiPayload dict with 'standard'")
    if signed_data["standard"] not in SIGNING_STANDARDS:
        raise ValueError(f"unsupported signing standard: {signed_data['standard']}")
    return {"signedData": signed_data}

def build_nep413_signed_data(message, nonce_b64, public_key, signature,
                             recipient="intents.near"):
    """Assemble NEP-413 MultiPayload from wallet output. Sign payload unchanged."""
    return {"standard": "nep413",
            "payload": {"message": message, "nonce": nonce_b64, "recipient": recipient},
            "public_key": public_key, "signature": signature}

def build_generate_intent_request(deposit_address, signer_id, standard="nep413"):
    if standard not in SIGNING_STANDARDS:
        raise ValueError(f"unsupported signing standard: {standard}")
    # Live API requires "type" (verified 2026-12-19: 400 without it, 201 with it).
    return {"type": "swap_transfer", "depositAddress": deposit_address,
            "signerId": signer_id, "standard": standard}

def build_submit_intent_request(signed_data):
    if not isinstance(signed_data, dict) or "standard" not in signed_data:
        raise ValueError("signed_data must be a signed MultiPayload dict")
    return {"type": "swap_transfer", "signedData": signed_data}

class OneClickClient:
    def __init__(self, api_key=None, opener=None, timeout=60):
        self._api_key = api_key if api_key is not None else os.environ.get("ONECLICK_API_KEY") or os.environ.get("ONECLICK_JWT")
        self._opener = opener
        self._timeout = timeout

    def _headers(self, bearer=None):
        headers = {}
        if self._api_key:
            headers["X-API-Key"] = self._api_key
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        return headers

    def quote(self, body, confirm_real_funds=False):
        if not body.get("dry", True):
            require_real_funds(confirm_real_funds)
        return http_json("POST", BASE + "/v0/quote", body,
                         headers=self._headers(), timeout=self._timeout, opener=self._opener)

    def dry_quotes(self, recipient="example.near",
                   refund_bsc="0x0000000000000000000000000000000000000001", amount_usdt="10"):
        """Public/basic/advanced/shield/unshield dry quotes. Creates nothing."""
        out = {}
        for mode in ("public", "basic", "advanced"):
            out[mode] = self.quote(build_foreign_quote(amount_usdt, recipient, refund_bsc, mode))
        out["shield"] = self.quote(build_shield_quote(amount_usdt, recipient, refund_bsc))
        out["unshield"] = self.quote(build_unshield_quote(amount_usdt, recipient))
        return out

    def generate_intent(self, deposit_address, signer_id, standard="nep413"):
        """Builds unsigned payload only; safe without real-funds guard."""
        return http_json("POST", BASE + "/v0/generate-intent",
                         build_generate_intent_request(deposit_address, signer_id, standard),
                         headers=self._headers(), timeout=self._timeout, opener=self._opener)

    def submit_intent(self, signed_data, confirm_real_funds=False):
        require_real_funds(confirm_real_funds)
        return http_json("POST", BASE + "/v0/submit-intent",
                         build_submit_intent_request(signed_data),
                         headers=self._headers(), timeout=self._timeout, opener=self._opener)

    def authenticate_user(self, signed_data):
        """Exchange owner-signed empty intent for User-Session tokens.
        Caller stores refreshToken securely; never log the response."""
        return http_json("POST", BASE + "/v0/auth/authenticate",
                         build_user_session_request(signed_data),
                         headers=self._headers(), timeout=self._timeout, opener=self._opener)

    def balances(self, access_token, token_ids=None):
        url = BASE + "/v0/account/balances"
        if token_ids:
            url += "?" + urllib.parse.urlencode({"tokenIds": ",".join(token_ids)})
        return http_json("GET", url, headers=self._headers(bearer=access_token),
                         timeout=self._timeout, opener=self._opener)

    def history(self, access_token, limit=None, next_cursor=None, prev_cursor=None, statuses=None):
        """Invite-only per docs; cursors from previous response."""
        params = {}
        if limit is not None:
            params["limit"] = limit
        if next_cursor:
            params["nextCursor"] = next_cursor
        if prev_cursor:
            params["prevCursor"] = prev_cursor
        if statuses:
            params["status"] = ",".join(statuses)
        url = BASE + "/v0/account/history"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        return http_json("GET", url, headers=self._headers(bearer=access_token),
                         timeout=self._timeout, opener=self._opener)
