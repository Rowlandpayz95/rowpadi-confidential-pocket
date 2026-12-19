"""Shared safety, HTTP and decimal helpers. Stdlib only, no secrets stored."""
import json, os, urllib.error, urllib.request
from decimal import Decimal, InvalidOperation

REAL_FUNDS_ENV = "ROWPADI_ALLOW_REAL_FUNDS"
REAL_FUNDS_CONFIRMATION = "I_UNDERSTAND_REAL_FUNDS_MAINNET"

class RealFundsRefused(RuntimeError):
    pass

class ApiError(RuntimeError):
    def __init__(self, status, body, message=None):
        self.status = status
        self.body = body
        self.code = None
        if isinstance(body, dict):
            self.code = body.get("code") or body.get("error") or body.get("errorCode")
        super().__init__(message or f"HTTP {status}: {str(body)[:300]}")

class ConfidentialAuthRequired(ApiError):
    pass

def require_real_funds(confirm_real_funds=False, environ=None):
    """Gate every non-dry / fund-moving call.

    Both are required: env ROWPADI_ALLOW_REAL_FUNDS=1 AND explicit
    confirm_real_funds=True argument at the call site. Default refuses.
    """
    env = os.environ if environ is None else environ
    if env.get(REAL_FUNDS_ENV) != "1" or confirm_real_funds is not True:
        raise RealFundsRefused(
            "Refusing real-funds call: set ROWPADI_ALLOW_REAL_FUNDS=1 and pass "
            "confirm_real_funds=True only after explicit approval for a tiny mainnet test."
        )

def to_atomic(amount, decimals):
    """Decimal string/number -> atomic integer string. Rejects excess precision."""
    if not isinstance(decimals, int) or decimals < 0:
        raise ValueError("decimals must be a non-negative int")
    try:
        value = Decimal(str(amount))
    except InvalidOperation as exc:
        raise ValueError(f"invalid amount: {amount!r}") from exc
    if value <= 0:
        raise ValueError("amount must be greater than zero")
    scaled = value * (Decimal(10) ** decimals)
    if scaled != scaled.to_integral_value():
        raise ValueError(f"amount {amount} has more than {decimals} decimal places")
    return str(int(scaled))

def from_atomic(atomic, decimals):
    value = Decimal(str(atomic)) / (Decimal(10) ** decimals)
    return format(value.normalize(), "f")

def convert_decimals(atomic, from_decimals, to_decimals):
    """Convert atomic units between decimal scales, refusing silent truncation."""
    value = int(str(atomic))
    if from_decimals == to_decimals:
        return str(value)
    if from_decimals < to_decimals:
        return str(value * 10 ** (to_decimals - from_decimals))
    divisor = 10 ** (from_decimals - to_decimals)
    if value % divisor:
        raise ValueError("conversion would truncate non-zero dust")
    return str(value // divisor)

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused on API request")

def http_json(method, url, body=None, headers=None, timeout=60, opener=None):
    """JSON HTTP call. `opener` is injectable for mocked tests.

    opener(request, timeout=...) must return a context manager with
    .status and .read() like urllib responses.
    """
    hdrs = {"Accept": "application/json",
            "User-Agent": "Rowpadi-Hackathon/0.2 (+https://demo.rowpadi.com)"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        hdrs["Content-Type"] = "application/json"
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    open_fn = opener or urllib.request.build_opener(_NoRedirect()).open
    try:
        with open_fn(req, timeout=timeout) as resp:
            raw = resp.read()
            parsed = json.loads(raw.decode() or "{}") if raw else {}
            return resp.status, parsed
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            parsed = json.loads(raw.decode() or "{}")
        except Exception:
            parsed = {"message": raw.decode(errors="replace")[:500]}
        raise map_error(exc.code, parsed) from None

def map_error(status, body):
    text = json.dumps(body).lower() if not isinstance(body, str) else body.lower()
    if status in (401, 403) and "confidential" in text:
        return ConfidentialAuthRequired(
            status, body,
            "Confidential route requires authenticated partner key (X-API-Key); "
            f"HTTP {status}: {str(body)[:300]}")
    return ApiError(status, body)
