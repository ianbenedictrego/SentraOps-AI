import logging
import os
from uuid import NAMESPACE_URL, uuid5

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

app = FastAPI(title="checkout")
bearer = HTTPBearer(auto_error=False)
logger = logging.getLogger("checkout")

URLS = {
    "payment": os.getenv("PAYMENT_URL", "http://127.0.0.1:8001"),
    "authentication": os.getenv("AUTHENTICATION_URL", "http://127.0.0.1:8002"),
    "recommendation": os.getenv("RECOMMENDATION_URL", "http://127.0.0.1:8003"),
}

PRICES_CENTS = {"laptop": 90000, "mouse": 2500, "keyboard": 6000, "monitor": 20000}


class Item(BaseModel):
    sku: str
    quantity: int = Field(gt=0, le=10)


class CheckoutRequest(BaseModel):
    items: list[Item] = Field(min_length=1)
    card_token: str = Field(min_length=1)


async def call(service: str, method: str, path: str, timeout: float, **kwargs):
    try:
        async with httpx.AsyncClient(base_url=URLS[service], timeout=timeout) as client:
            response = await client.request(method, path, **kwargs)
    except httpx.TimeoutException:
        logger.error("%s timed out after %s seconds", service, timeout)
        raise HTTPException(504, f"{service} timed out")
    except httpx.RequestError:
        logger.error("could not connect to %s", service)
        raise HTTPException(503, f"{service} is unavailable")

    if response.status_code >= 500:
        logger.error("%s returned %s", service, response.status_code)
        raise HTTPException(502, f"{service} failed")
    return response


async def get_recommendations(skus: list[str]) -> list[str]:
    try:
        response = await call(
            "recommendation", "GET", "/recommendations", 1, params={"sku": skus}
        )
    except HTTPException:
        return []  # optional, so the order still succeeds
    if response.status_code != 200:
        return []
    return response.json()["recommendations"]


@app.get("/health")
async def health():
    return {"status": "ok", "service": "checkout"}


@app.post("/checkout")
async def checkout(
    request: CheckoutRequest,
    idempotency_key: str = Header(min_length=1, max_length=128),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
):
    if credentials is None:
        raise HTTPException(401, "Please log in")
    auth = await call(
        "authentication", "GET", "/verify", 3,
        headers={"Authorization": f"Bearer {credentials.credentials}"},
    )
    if auth.status_code != 200:
        raise HTTPException(401, "Invalid or expired token")
    username = auth.json()["username"]

    for item in request.items:
        if item.sku not in PRICES_CENTS:
            raise HTTPException(422, f"Unknown product: {item.sku}")
    total = sum(PRICES_CENTS[item.sku] * item.quantity for item in request.items)

    order_id = str(uuid5(NAMESPACE_URL, f"{username}:{idempotency_key}"))
    payment = await call(
        "payment", "POST", "/charge", 3,
        headers={"Idempotency-Key": order_id},
        json={
            "order_id": order_id,
            "amount_cents": total,
            "card_token": request.card_token,
        },
    )
    if payment.status_code in (402, 409):
        raise HTTPException(payment.status_code, payment.json()["detail"])
    if payment.status_code != 200:
        raise HTTPException(502, "payment rejected the request")

    return {
        "order_id": order_id,
        "payment_id": payment.json()["payment_id"],
        "total_cents": total,
        "recommendations": await get_recommendations([i.sku for i in request.items]),
    }