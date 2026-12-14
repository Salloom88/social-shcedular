"""Tests for gateway webhook verification — the security-critical part of apps.billing.

Each gateway's verify_webhook() is the only thing standing between an
unauthenticated POST and a free subscription, so these tests focus on:
rejecting anything that doesn't verify, and accepting exactly what the
gateway's own documented scheme would produce.
"""

from __future__ import annotations

import hashlib
import hmac
import json

from django.test import RequestFactory, TestCase

from apps.billing.gateways.paymob import PaymobGateway, _HMAC_FIELD_PATHS, _dig


def _signed_paymob_request(secret: str, obj: dict, *, tamper=False):
    source = "".join(_dig(obj, path) for path in _HMAC_FIELD_PATHS)
    signature = hmac.new(secret.encode(), source.encode(), hashlib.sha512).hexdigest()
    if tamper:
        signature = "0" * len(signature)
    rf = RequestFactory()
    body = json.dumps({"type": "TRANSACTION", "obj": obj}).encode()
    return rf.post(f"/webhooks/billing/paymob/?hmac={signature}", data=body, content_type="application/json")


_SAMPLE_OBJ = {
    "amount_cents": 1000,
    "created_at": "2026-12-14T12:00:00Z",
    "currency": "EGP",
    "error_occured": False,
    "has_parent_transaction": False,
    "id": 55,
    "integration_id": 12345,
    "is_3d_secure": True,
    "is_auth": False,
    "is_capture": False,
    "is_refunded": False,
    "is_standalone_payment": True,
    "is_voided": False,
    "order": {"id": 999},
    "owner": 7,
    "pending": False,
    "source_data": {"pan": "1234", "sub_type": "MASTERCARD", "type": "card"},
    "success": True,
}


class PaymobWebhookVerificationTests(TestCase):
    def setUp(self):
        self.gw = PaymobGateway(
            {"api_key": "x", "integration_id": "12345", "iframe_id": "1", "hmac_secret": "test_secret"},
            is_sandbox=True,
        )

    def test_valid_signature_is_accepted_and_normalized(self):
        request = _signed_paymob_request("test_secret", _SAMPLE_OBJ)
        event = self.gw.verify_webhook(request)
        self.assertIsNotNone(event)
        self.assertEqual(event.status, "paid")
        self.assertEqual(event.gateway_reference, "999")
        self.assertEqual(event.currency, "EGP")

    def test_failed_transaction_normalizes_to_failed(self):
        obj = {**_SAMPLE_OBJ, "success": False}
        request = _signed_paymob_request("test_secret", obj)
        event = self.gw.verify_webhook(request)
        self.assertEqual(event.status, "failed")

    def test_tampered_signature_is_rejected(self):
        request = _signed_paymob_request("test_secret", _SAMPLE_OBJ, tamper=True)
        self.assertIsNone(self.gw.verify_webhook(request))

    def test_wrong_secret_is_rejected(self):
        request = _signed_paymob_request("a_different_secret", _SAMPLE_OBJ)
        self.assertIsNone(self.gw.verify_webhook(request))

    def test_missing_hmac_param_is_rejected(self):
        rf = RequestFactory()
        request = rf.post(
            "/webhooks/billing/paymob/",
            data=json.dumps({"type": "TRANSACTION", "obj": _SAMPLE_OBJ}).encode(),
            content_type="application/json",
        )
        self.assertIsNone(self.gw.verify_webhook(request))

    def test_malformed_body_is_rejected_not_raised(self):
        rf = RequestFactory()
        request = rf.post("/webhooks/billing/paymob/?hmac=abc", data=b"not json", content_type="application/json")
        self.assertIsNone(self.gw.verify_webhook(request))
