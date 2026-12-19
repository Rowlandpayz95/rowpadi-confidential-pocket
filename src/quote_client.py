#!/usr/bin/env python3
"""Dry-quote CLI only. Never creates a deposit address (dry=True always).
Partner key via ONECLICK_API_KEY env (server-side) or Secure Vault connector
helper outside this repo. Confidential routes 401 without the key."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from oneclick_client import OneClickClient

def main():
    client = OneClickClient()
    recipient = os.environ.get("NEAR_ACCOUNT_ID", "example.near")
    refund = os.environ.get("BSC_REFUND_ADDRESS", "0x0000000000000000000000000000000000000001")
    for label, (code, payload) in client.dry_quotes(recipient, refund).items():
        q = payload.get("quote", {}) if isinstance(payload, dict) else {}
        print(label, code, {k: q.get(k) for k in
              ("amountInFormatted", "amountOutFormatted", "timeEstimate", "withdrawFee")})

if __name__ == "__main__":
    main()
