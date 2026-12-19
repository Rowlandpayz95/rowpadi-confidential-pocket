#!/usr/bin/env python3
"""NEAR Intents Agent API client/builders. Mainnet, real funds: guarded.

Owner signs twice to go live: agent_create (complete policy) then grant_issue
(commitment of backend-created grant token). Backend actions then carry
X-API-Key + X-Grant-Token + Idempotency-Key and are checked against policy.
Agent unshield is always refused (public_balance_exit_only); withdraw from the
confidential balance is the exit. Dry swap/withdraw previews are supported;
shield/transfer have no dry mode in docs, so builders only + guarded execution.
Docs: https://docs.near-intents.org/integration/agent-api/quickstart/create-an-agent
      https://docs.near-intents.org/integration/agent-api/quickstart/issue-a-grant
      https://docs.near-intents.org/integration/agent-api/executions
"""
import base64, hashlib, os, secrets, urllib.parse, uuid
from common import http_json, require_real_funds

BASE = "https://api.agentsonintents.com"
ACTIONS = {"swap", "transfer", "withdraw", "limit_order"}

def new_idempotency_key(prefix="rowpadi"):
    key = f"{prefix}-{uuid.uuid4().hex}"
    assert 8 <= len(key) <= 128
    return key

def create_grant_token():
    """Backend-created grant secret: ngt_ + 32 random bytes base64url.
    Returns (token, sha256_hex_commitment). Store token encrypted server-side;
    only the commitment goes to the owner-signing request. Confirm commitment
    encoding against live docs/SDK before first real grant (open question)."""
    token = "ngt_" + base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("=")
    return token, hashlib.sha256(token.encode()).hexdigest()

def build_policy(*, assets, destinations, daily_usd=None, per_transaction=None,
                 actions=("transfer", "withdraw"), max_actions_per_hour=10,
                 timelock_ms=0, owner_approval=False):
    """Complete owner-signed policy. confidential must be true for new policies.
    destinations: list of destination dicts (mode only); empty = funds stay in.
    Amounts are atomic-unit strings; budget caps are USD strings or None."""
    bad = set(actions) - ACTIONS
    if bad:
        raise ValueError(f"unsupported actions: {sorted(bad)}")
    return {
        "frozen": False, "actions": list(actions), "confidential": True,
        "owner_approval": bool(owner_approval), "assets": assets,
        "limits": {"per_transaction": per_transaction or {}, "hourly": {},
                   "daily": {}, "monthly": {}},
        "max_actions_per_hour": max_actions_per_hour,
        "destinations": {"mode": "only", "list": list(destinations)},
        "budget": {"daily_usd": daily_usd, "weekly_usd": None, "monthly_usd": None},
        "timelock_ms": int(timelock_ms),
    }

def build_agent_create_request(name, owner, policy, external_user_id=None):
    """POST /v1/generate-intent body, type agent_create. Owner is public data
    only (NEAR account + public key, or passkey descriptor); never a private key."""
    if not isinstance(owner, dict) or not owner:
        raise ValueError("owner descriptor dict required")
    if policy.get("confidential") is not True:
        raise ValueError("new policy must set confidential: true")
    body = {"type": "agent_create", "name": name, "owner": owner, "policy": policy}
    if external_user_id:
        body["external_user_id"] = external_user_id
    return body

def build_grant_issue_request(agent_id, commitment, label, expires_at):
    if len(label) > 64:
        raise ValueError("grant label max 64 characters")
    return {"type": "grant_issue", "agent_id": agent_id,
            "commitment": commitment, "label": label, "expires_at": expires_at}

def build_submit_owner_intent(intent_type, correlation_id, signed_data):
    return {"type": intent_type, "correlation_id": correlation_id, "signed_data": signed_data}

def _positive_atomic(amount):
    if int(amount) <= 0:
        raise ValueError("amount must be greater than zero (atomic units)")
    return str(amount)

def build_shield_request(asset, amount_atomic):
    return {"asset": asset, "amount": _positive_atomic(amount_atomic)}

def build_transfer_request(asset, amount_atomic, recipient, reference=None, note=None):
    body = {"asset": asset, "amount": _positive_atomic(amount_atomic),
            "recipient": recipient, "confidential": True}
    if reference:
        body["reference"] = reference
    if note:
        body["note"] = note
    return body

def build_withdraw_request(asset, amount_atomic, chain, recipient, dry=True,
                           reference=None, note=None, memo=None):
    body = {"asset": asset, "amount": _positive_atomic(amount_atomic),
            "chain": chain, "recipient": recipient, "confidential": True,
            "dry": bool(dry)}
    if reference:
        body["reference"] = reference
    if note:
        body["note"] = note
    if memo:
        body["memo"] = memo
    return body

def build_swap_request(origin_asset, destination_asset, amount_atomic, dry=True,
                       min_amount_out=None):
    if origin_asset == destination_asset:
        raise ValueError("origin and destination assets must differ")
    body = {"origin_asset": origin_asset, "destination_asset": destination_asset,
            "amount": _positive_atomic(amount_atomic), "confidential": True,
            "dry": bool(dry)}
    if min_amount_out is not None:
        body["min_amount_out"] = str(min_amount_out)
    return body

class AgentClient:
    def __init__(self, api_key=None, opener=None, timeout=65):
        self._api_key = api_key if api_key is not None else os.environ.get("NEAR_INTENTS_AGENT_API_KEY")
        self._opener = opener
        self._timeout = timeout

    def _headers(self, grant_token=None, idempotency_key=None):
        headers = {}
        if self._api_key:
            headers["X-API-Key"] = self._api_key
        if grant_token:
            headers["X-Grant-Token"] = grant_token
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    # Read-only
    def whoami(self):
        return http_json("GET", BASE + "/v1/whoami", headers=self._headers(),
                         timeout=self._timeout, opener=self._opener)
    def network(self):
        return http_json("GET", BASE + "/v1/network", headers={},
                         timeout=self._timeout, opener=self._opener)
    def quotas(self):
        return http_json("GET", BASE + "/v1/quotas", headers=self._headers(),
                         timeout=self._timeout, opener=self._opener)
    def tokens(self):
        return http_json("GET", BASE + "/v1/tokens", headers={},
                         timeout=self._timeout, opener=self._opener)
    def status(self, correlation_id, wait_ms=None):
        url = BASE + "/v1/status?" + urllib.parse.urlencode(
            {"correlation_id": correlation_id, **({"wait_ms": wait_ms} if wait_ms else {})})
        return http_json("GET", url, headers=self._headers(),
                         timeout=self._timeout, opener=self._opener)

    # Owner-intent generation creates PENDING records: guarded.
    def generate_owner_intent(self, body, idempotency_key=None, confirm_real_funds=False):
        require_real_funds(confirm_real_funds)
        return http_json("POST", BASE + "/v1/generate-intent", body,
                         headers=self._headers(idempotency_key=idempotency_key or new_idempotency_key()),
                         timeout=self._timeout, opener=self._opener)
    def submit_owner_intent(self, intent_type, correlation_id, signed_data,
                            confirm_real_funds=False):
        require_real_funds(confirm_real_funds)
        return http_json("POST", BASE + "/v1/submit-intent",
                         build_submit_owner_intent(intent_type, correlation_id, signed_data),
                         headers=self._headers(), timeout=self._timeout, opener=self._opener)

    # Executions. Dry previews where docs support them; live = guarded.
    def _execute(self, agent_id, action, body, grant_token, idempotency_key,
                 confirm_real_funds):
        if not body.get("dry", False):
            require_real_funds(confirm_real_funds)
        return http_json("POST", f"{BASE}/v1/agents/{agent_id}/{action}", body,
                         headers=self._headers(grant_token=grant_token,
                                               idempotency_key=idempotency_key or new_idempotency_key()),
                         timeout=150, opener=self._opener)

    def shield(self, agent_id, asset, amount_atomic, grant_token,
               idempotency_key=None, confirm_real_funds=False):
        return self._execute(agent_id, "shield", build_shield_request(asset, amount_atomic),
                             grant_token, idempotency_key, confirm_real_funds)
    def transfer(self, agent_id, asset, amount_atomic, recipient, grant_token,
                 idempotency_key=None, confirm_real_funds=False, **kw):
        return self._execute(agent_id, "transfer",
                             build_transfer_request(asset, amount_atomic, recipient, **kw),
                             grant_token, idempotency_key, confirm_real_funds)
    def withdraw(self, agent_id, asset, amount_atomic, chain, recipient, grant_token,
                 dry=True, idempotency_key=None, confirm_real_funds=False, **kw):
        return self._execute(agent_id, "withdraw",
                             build_withdraw_request(asset, amount_atomic, chain, recipient, dry=dry, **kw),
                             grant_token, idempotency_key, confirm_real_funds)
    def swap(self, agent_id, origin_asset, destination_asset, amount_atomic,
             grant_token=None, dry=True, idempotency_key=None,
             confirm_real_funds=False, **kw):
        # Dry swap quote needs only partner key; live needs grant + guard.
        return self._execute(agent_id, "swap",
                             build_swap_request(origin_asset, destination_asset, amount_atomic, dry=dry, **kw),
                             grant_token, idempotency_key, confirm_real_funds)
