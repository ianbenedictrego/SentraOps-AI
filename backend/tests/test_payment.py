import pytest 
from fastapi.testclient import TestClient
from services.payment import app, charges

client = TestClient(app)

@pytest.fixture(autouse=True)
def empty_charges():
    charges.clear()

def send_charge(key = "key - 1", amount = 2500, card = "token_ok", order_id = "order-1"):
    return client.post(
        "/charge", headers={"Idempotency-Key": key}, 
        json = {"order_id": "order-1", "amount_cents":amount, "card_token": card}
    )

def test_health():
    assert client.get("/health").status_code == 200

def test_charge_succeeded():
    response = send_charge()
    assert response.status_code == 200
    assert response.json()["status"] == "succeeded"
    assert response.json()["amount_cents"] == 2500

def test_same_request_is_charged_once():
    first = send_charge()
    second = send_charge()
    assert first.json()["payment_id"] == second.json()["payment_id"]
    assert len(charges) == 1

def test_reused_key_with_different_amount_is_rejected():
    send_charge(amount=2500)
    assert send_charge(amount=9900).status_code == 409


def test_declined_card():
    assert send_charge(card="token_declined").status_code == 402
    assert len(charges) == 0


def test_zero_amount_is_rejected():
    assert send_charge(amount=0).status_code == 422

def test_missing_idempotency_key():
    response = client.post(
        "/charge", json={
            "order_id": "order-1",
            "amount_cents": 2500,
            "card_token": "token_ok"
        }
    )
    assert response.status_code == 422

def test_missing_order_id():
    response = client.post(
        "/charge",
        headers={"Idempotency-Key": "key-2"},
        json={
            "amount_cents": 2500,
            "card_token": "token_ok"
        }
    )

    assert response.status_code == 422

def test_negative_amount_is_rejected():
    response = send_charge(amount=-500)
    assert response.status_code == 422

def test_repeated_declined_payment():
    first = send_charge(key="declined-001", card="token_declined")

    second = send_charge(key="declined-001", card="token_declined")

    assert first.status_code == 402
    assert second.status_code == 402
    assert len(charges) == 0