from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="payment")

class ChargeRequest(BaseModel):
    order_id: str =  Field(min_length=1, max_length=64)
    amount_cents: int = Field(gt=0)
    card_token: str = Field(min_length=1)

class ChargeResponse(BaseModel):
    payment_id: str
    order_id: str
    amount_cents: int
    status: str

charges: dict[str, tuple[ChargeRequest, ChargeResponse]] = {}

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/charge", response_model=ChargeResponse)
async def charge(request: ChargeRequest, idempotency_key: str = Header(min_length=1, max_length=128)):
    if idempotency_key in charges:
        original, result = charges[idempotency_key]
        if original != request:
            raise HTTPException(409, "Key already used in a different charge")
        return result

    if request.card_token == "token_declined":
        raise HTTPException(402, "Card Declined")

    result = ChargeResponse(
        payment_id= str(uuid4()), order_id = request.order_id, amount_cents=request.amount_cents, status="succeeded"
    )

    charges[idempotency_key] = (request, result)
    return result
