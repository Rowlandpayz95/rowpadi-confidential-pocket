#!/usr/bin/env python3
"""Poll 1Click swap status by depositAddress. Read-only; moves no funds.
GET https://1click.chaindefuser.com/v0/status?depositAddress=<addr>
Final: SUCCESS / REFUNDED / FAILED. Unknown/non-final = keep polling, never success.
Shield mint on intents.far has no public hash; nearTxHashes carries shield leg.
"""
import json, os, time, urllib.parse
from common import ApiError, http_json

BASE = "https://1click.chaindefuser.com/v0/status"
FINAL = {"SUCCESS", "REFUNDED", "FAILED"}
SUCCESS = {"SUCCESS"}

def fetch_status(deposit_address, api_key=None, timeout=30, opener=None, deposit_memo=None):
    params = {"depositAddress": deposit_address}
    if deposit_memo:
        params["depositMemo"] = deposit_memo
    url = BASE + "?" + urllib.parse.urlencode(params)
    key = api_key if api_key is not None else os.environ.get("ONECLICK_API_KEY") or os.environ.get("ONECLICK_JWT")
    headers = {"X-API-Key": key} if key else {}
    try:
        return http_json("GET", url, headers=headers, timeout=timeout, opener=opener)
    except ApiError as exc:
        return exc.status, exc.body if isinstance(exc.body, dict) else {"message": str(exc.body)}

def describe(payload):
    status = (payload or {}).get("status", "UNKNOWN")
    return status, status in FINAL

def is_success(payload):
    return describe(payload)[0] in SUCCESS

def poll(deposit_address, interval=5, max_polls=60, sleep=time.sleep, fetch=None):
    fetch = fetch or (lambda addr: fetch_status(addr))
    last = ("UNKNOWN", {})
    for i in range(max_polls):
        code, payload = fetch(deposit_address)
        last = ("PENDING_DEPOSIT", payload) if code == 404 else (describe(payload)[0], payload)
        if last[0] in FINAL:
            return last
        if i < max_polls - 1:
            sleep(interval)
    return last

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        raise SystemExit("usage: status_client.py <depositAddress>")
    status, payload = poll(sys.argv[1])
    print(status, json.dumps(payload)[:1000])
