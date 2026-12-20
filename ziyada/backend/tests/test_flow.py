"""Pitch path: register, verify, post security, bid, and keep the reserve hidden from the operator."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / ".test-data"
ROOT.mkdir(parents=True, exist_ok=True)
os.environ["ZIYADA_DATA_DIR"] = str(ROOT)
os.environ["DATABASE_URL"] = f"sqlite:///{ROOT / 'flow.db'}"
os.environ["ZIYADA_DISABLE_WORKER"] = "1"
for stale in ROOT.glob("*"):
    if stale.is_file():
        stale.unlink()

from fastapi.testclient import TestClient

from ziyada.main import app
from ziyada.domain.money import sar


def test_register_verify_fund_and_bid_without_leaking_the_reserve():
    with TestClient(app) as client:
        otp = client.post(
            "/api/v1/auth/otp",
            json={"mobile": "+966500000001", "termsAccepted": True, "privacyAccepted": True, "marketingConsent": False},
        )
        assert otp.status_code == 200, otp.text
        code = otp.json()["demoCode"]
        session = client.post("/api/v1/auth/otp/verify", json={"mobile": "+966500000001", "code": code}).json()
        headers = {"Authorization": f"Bearer {session['accessToken']}"}
        assert session["status"] == "REGISTERED"

        client.app_state = None
        from ziyada.db import session_scope
        from ziyada.models import AppSetting

        with session_scope() as db:
            db.get(AppSetting, 1).nafath_delay_s = 0

        started = client.post("/api/v1/identity/nafath", json={"nationalId": "2012345678"}, headers=headers)
        assert started.status_code == 200, started.text
        polled = client.get(f"/api/v1/identity/nafath/{started.json()['transactionId']}", headers=headers)
        assert polled.json()["bidderStatus"] == "VERIFIED"

        payment = client.post("/api/v1/wallet/security-payments", json={"amountHalalas": str(sar(10_000))}, headers=headers)
        assert payment.status_code == 200, payment.text
        paid = client.post(
            f"/api/v1/mock-gateway/{payment.json()['paymentId']}/submit",
            data={"cardNumber": "4111111111111111"},
        )
        assert paid.status_code == 200
        wallet = client.get("/api/v1/wallet", headers=headers).json()
        assert wallet["status"] == "QUALIFIED"
        assert wallet["limit"]["amountHalalas"] == str(sar(200_000))

        catalogue = client.get("/api/v1/catalogue/lots").json()["items"]
        lot = next(item for item in catalogue if item["code"] == "ZY-DEMO-01")
        assert "reserve" not in lot
        assert lot["reserveStatus"] == "RESERVE_NOT_MET"
        bid = client.post(
            f"/api/v1/lots/{lot['id']}/bids",
            json={"kind": "MANUAL", "amountHalalas": str(sar(98_500)), "acceptTerms": True},
            headers={**headers, "Idempotency-Key": "bid-sara-1"},
        )
        assert bid.status_code == 200, bid.text
        assert bid.json()["leading"] is True
        again = client.post(
            f"/api/v1/lots/{lot['id']}/bids",
            json={"kind": "MANUAL", "amountHalalas": str(sar(98_500)), "acceptTerms": True},
            headers={**headers, "Idempotency-Key": "bid-sara-1"},
        )
        assert again.json()["seq"] == bid.json()["seq"]

        totp = client.get("/api/v1/auth/demo-totp").json()["code"]
        staff = client.post(
            "/api/v1/auth/staff/login",
            json={"email": "operator@demo.ziyada", "password": "ZiyadaDemo!2026", "totp": totp},
        )
        assert staff.status_code == 200, staff.text
        operator = {"Authorization": f"Bearer {staff.json()['accessToken']}"}
        dashboard = client.get("/api/v1/admin/dashboard", headers=operator).json()
        row = next(item for item in dashboard["lots"] if item["code"] == "ZY-DEMO-01")
        assert row["reserveSet"] is True
        assert "reserve" not in row

        pricing_totp = client.get("/api/v1/auth/demo-totp").json()["code"]
        pricing = client.post(
            "/api/v1/auth/staff/login",
            json={"email": "pricing@demo.ziyada", "password": "ZiyadaDemo!2026", "totp": pricing_totp},
        )
        pricing_headers = {"Authorization": f"Bearer {pricing.json()['accessToken']}"}
        seen = client.get("/api/v1/admin/dashboard", headers=pricing_headers).json()
        priced = next(item for item in seen["lots"] if item["code"] == "ZY-DEMO-01")
        assert priced["reserve"]["amountHalalas"] == str(sar(110_000))

        kpis = client.get("/api/v1/admin/reports/kpis", headers=pricing_headers)
        assert kpis.status_code == 200
        assert kpis.json()["sold"] == 48


def test_demo_reset_keeps_signed_in_staff_and_buyers():
    with TestClient(app) as client:
        operator = client.post("/api/v1/demo/personas/operator/session").json()
        sara = client.post("/api/v1/demo/personas/sara/session").json()
        presenter = client.post("/api/v1/demo/personas/demo/session").json()
        reset = client.post("/api/v1/demo/reset", headers={"Authorization": f"Bearer {presenter['accessToken']}"})
        assert reset.status_code == 200, reset.text

        staff = client.get("/api/v1/me", headers={"Authorization": f"Bearer {operator['accessToken']}"})
        assert staff.status_code == 200, staff.text
        assert staff.json()["email"] == "operator@demo.ziyada"

        buyer = client.get("/api/v1/me", headers={"Authorization": f"Bearer {sara['accessToken']}"})
        assert buyer.status_code == 200, buyer.text
        assert buyer.json()["mobile"] == "+966511110001"

        renewed = client.post("/api/v1/auth/refresh", json={"refreshToken": operator["refreshToken"]})
        assert renewed.status_code == 200, renewed.text
        again = client.get("/api/v1/me", headers={"Authorization": f"Bearer {renewed.json()['accessToken']}"})
        assert again.status_code == 200, again.text
