import base64, io, json, os, sys, unittest, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from common import (ApiError, ConfidentialAuthRequired, RealFundsRefused,
                    convert_decimals, from_atomic, require_real_funds, to_atomic)
import oneclick_client as oc
import agent_client as ac
from status_client import describe, is_success, poll

class FakeResp:
    def __init__(self, status, payload):
        self.status = status; self._raw = json.dumps(payload).encode()
    def read(self): return self._raw
    def __enter__(self): return self
    def __exit__(self, *a): return False

class Recorder:
    def __init__(self, status=201, payload=None):
        self.calls = []; self.status = status; self.payload = payload or {"quote": {}}
    def __call__(self, req, timeout=None):
        body = json.loads(req.data.decode()) if req.data else None
        self.calls.append({"method": req.get_method(), "url": req.full_url,
                           "headers": dict(req.headers), "body": body})
        if self.status >= 400:
            raise urllib.error.HTTPError(req.full_url, self.status, "err", {},
                                         io.BytesIO(json.dumps(self.payload).encode()))
        return FakeResp(self.status, self.payload)

class TestDecimals(unittest.TestCase):
    def test_bsc_18dp(self):
        self.assertEqual(to_atomic("10", 18), "10000000000000000000")
        self.assertEqual(to_atomic("0.5", 18), "500000000000000000")
    def test_near_6dp(self):
        self.assertEqual(to_atomic("9.994052", 6), "9994052")
        self.assertEqual(from_atomic("9994052", 6), "9.994052")
    def test_excess_precision_and_zero(self):
        with self.assertRaises(ValueError): to_atomic("0.0000001", 6)
        with self.assertRaises(ValueError): to_atomic("0", 6)
    def test_convert(self):
        self.assertEqual(convert_decimals("1000000", 6, 18), "1000000000000000000")
        self.assertEqual(convert_decimals("1000000000000000000", 18, 6), "1000000")
        with self.assertRaises(ValueError): convert_decimals("1", 18, 6)

class TestGuard(unittest.TestCase):
    def test_refuses_by_default(self):
        with self.assertRaises(RealFundsRefused): require_real_funds(environ={})
        with self.assertRaises(RealFundsRefused):
            require_real_funds(True, environ={})
        with self.assertRaises(RealFundsRefused):
            require_real_funds(False, environ={"ROWPADI_ALLOW_REAL_FUNDS": "1"})
    def test_allows_both(self):
        require_real_funds(True, environ={"ROWPADI_ALLOW_REAL_FUNDS": "1"})

class TestOneClickBuilders(unittest.TestCase):
    def test_foreign_modes(self):
        for mode in ("public", "basic", "advanced"):
            b = oc.build_foreign_quote("10", "alice.near", "0xabc", mode)
            self.assertTrue(b["dry"]); self.assertEqual(b["confidentiality"], mode)
            self.assertEqual(b["amount"], "10000000000000000000")
            self.assertEqual(b["depositType"], "ORIGIN_CHAIN")
            self.assertEqual(b["recipientType"], "DESTINATION_CHAIN")
    def test_shield_shape(self):
        b = oc.build_shield_quote("10", "alice.near", "0xabc")
        self.assertEqual(b["originAsset"], b["destinationAsset"])
        self.assertEqual(b["recipientType"], "CONFIDENTIAL_INTENTS")
        self.assertEqual(b["slippageTolerance"], 0); self.assertTrue(b["dry"])
    def test_unshield_shape(self):
        b = oc.build_unshield_quote("10", "alice.near")
        self.assertEqual(b["depositType"], "CONFIDENTIAL_INTENTS")
        self.assertEqual(b["recipientType"], "INTENTS")
        self.assertEqual(b["refundType"], "CONFIDENTIAL_INTENTS")
        c = oc.build_unshield_quote("10", "alice.near", to_destination_chain=True,
                                    destination_recipient="0xabc")
        self.assertEqual(c["recipientType"], "DESTINATION_CHAIN")
    def test_bad_confidentiality(self):
        with self.assertRaises(ValueError):
            oc.build_foreign_quote("10", "a.near", "0xabc", "secret")
    def test_nonce_layout(self):
        import datetime
        now = datetime.datetime(2026, 12, 18, tzinfo=datetime.timezone.utc)
        raw = base64.b64decode(oc.timestamped_versioned_nonce(now, b"\x01"*7))
        self.assertEqual(len(raw), 19); self.assertEqual(raw[:4].hex(), "e110f317")
        self.assertEqual(int.from_bytes(raw[4:12], "little"),
                         int(now.timestamp() * 1_000_000_000))
    def test_user_session_builder(self):
        msg = json.loads(oc.build_empty_intent_message("alice.near"))
        self.assertEqual(msg["intents"], []); self.assertEqual(msg["signer_id"], "alice.near")
        sd = oc.build_nep413_signed_data("m", "bm9uY2U=", "ed25519:pk", "ed25519:sig")
        self.assertEqual(oc.build_user_session_request(sd), {"signedData": sd})
        with self.assertRaises(ValueError): oc.build_user_session_request({"standard": "nope"})

class TestOneClickClientMocked(unittest.TestCase):
    def test_dry_quote_sends_key_and_dry(self):
        rec = Recorder(201, {"quote": {"amountOutFormatted": "9.994052"}})
        client = oc.OneClickClient(api_key="test-key", opener=rec)
        code, _ = client.quote(oc.build_foreign_quote("10", "a.near", "0xabc", "basic"))
        self.assertEqual(code, 201)
        call = rec.calls[0]
        self.assertTrue(call["body"]["dry"])
        self.assertEqual(call["headers"].get("X-api-key"), "test-key")
    def test_non_dry_refused_without_guard(self):
        rec = Recorder()
        client = oc.OneClickClient(api_key="k", opener=rec)
        body = oc.build_foreign_quote("10", "a.near", "0xabc", "basic", dry=False)
        with self.assertRaises(RealFundsRefused): client.quote(body)
        self.assertEqual(rec.calls, [])
    def test_submit_refused_without_guard(self):
        client = oc.OneClickClient(api_key="k", opener=Recorder())
        with self.assertRaises(RealFundsRefused):
            client.submit_intent({"standard": "nep413"})
    def test_401_confidential_mapping(self):
        rec = Recorder(401, {"message": "User authentication is required for confidential intent quotes"})
        client = oc.OneClickClient(api_key=None, opener=rec)
        with self.assertRaises(ConfidentialAuthRequired):
            client.quote(oc.build_foreign_quote("10", "a.near", "0xabc", "basic"))
    def test_balances_bearer_not_stored(self):
        rec = Recorder(200, {"balances": []})
        client = oc.OneClickClient(api_key="k", opener=rec)
        client.balances("session-token", token_ids=[oc.BSC_USDT])
        self.assertEqual(rec.calls[0]["headers"].get("Authorization"), "Bearer session-token")
        self.assertIn("tokenIds=", rec.calls[0]["url"])

class TestAgentBuilders(unittest.TestCase):
    def test_policy_confidential(self):
        p = ac.build_policy(assets=[oc.NEAR_USDT], destinations=[], daily_usd="5")
        self.assertTrue(p["confidential"]); self.assertEqual(p["destinations"]["mode"], "only")
        body = ac.build_agent_create_request("rowpadi", {"type": "near"}, p)
        self.assertEqual(body["type"], "agent_create")
        bad = dict(p, confidential=False)
        with self.assertRaises(ValueError):
            ac.build_agent_create_request("x", {"type": "near"}, bad)
    def test_grant_token_shape(self):
        token, commitment = ac.create_grant_token()
        self.assertTrue(token.startswith("ngt_")); self.assertEqual(len(commitment), 64)
        req = ac.build_grant_issue_request("agent1", commitment, "rowpadi", "2027-01-15T00:00:00Z")
        self.assertEqual(req["type"], "grant_issue")
        self.assertNotIn(token, json.dumps(req))
    def test_execution_builders(self):
        self.assertEqual(ac.build_shield_request("a", "100"), {"asset": "a", "amount": "100"})
        t = ac.build_transfer_request("a", "100", "alice.near")
        self.assertTrue(t["confidential"])
        w = ac.build_withdraw_request("a", "100", "bnb", "0xabc")
        self.assertTrue(w["dry"])
        with self.assertRaises(ValueError): ac.build_transfer_request("a", "0", "alice.near")
        with self.assertRaises(ValueError): ac.build_swap_request("a", "a", "100")

class TestAgentClientMocked(unittest.TestCase):
    def test_reads(self):
        rec = Recorder(200, {"ok": True})
        client = ac.AgentClient(api_key="k", opener=rec)
        client.whoami(); client.network(); client.quotas()
        urls = [c["url"] for c in rec.calls]
        self.assertTrue(urls[0].endswith("/v1/whoami"))
        self.assertTrue(urls[1].endswith("/v1/network"))
        self.assertTrue(urls[2].endswith("/v1/quotas"))
    def test_live_execution_refused_dry_withdraw_ok(self):
        rec = Recorder(200, {"dry": True})
        client = ac.AgentClient(api_key="k", opener=rec)
        with self.assertRaises(RealFundsRefused):
            client.transfer("agent1", "a", "100", "alice.near", "ngt_x")
        with self.assertRaises(RealFundsRefused):
            client.shield("agent1", "a", "100", "ngt_x")
        code, _ = client.withdraw("agent1", "a", "100", "bnb", "0xabc", "ngt_x", dry=True)
        self.assertEqual(code, 200)
        headers = rec.calls[0]["headers"]
        self.assertEqual(headers.get("X-grant-token"), "ngt_x")
        self.assertTrue(headers.get("Idempotency-key"))
    def test_generate_owner_intent_guarded(self):
        client = ac.AgentClient(api_key="k", opener=Recorder())
        with self.assertRaises(RealFundsRefused):
            client.generate_owner_intent({"type": "agent_create"})

class TestStatus(unittest.TestCase):
    def test_refunded_failed_never_success(self):
        for s in ("REFUNDED", "FAILED", "PROCESSING", "UNKNOWN"):
            self.assertFalse(is_success({"status": s}))
        self.assertTrue(is_success({"status": "SUCCESS"}))
        self.assertEqual(describe({"status": "REFUNDED"}), ("REFUNDED", True))
    def test_poll_refunded_final(self):
        seq = iter([(200, {"status": "PROCESSING"}), (200, {"status": "REFUNDED"})])
        status, _ = poll("addr", interval=0, sleep=lambda s: None, fetch=lambda a: next(seq))
        self.assertEqual(status, "REFUNDED")

if __name__ == "__main__":
    unittest.main()
