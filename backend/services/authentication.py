import secrets
import time

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

app = FastAPI(title="authentication")
bearer = HTTPBearer(auto_error=False)

TOKEN_LIFETIME_SECONDS = 3600

# Fake accounts for the simulation. Never put real passwords in code.
USERS = {"ada": "ada-demo", "grace": "grace-demo"}

# token -> (username, expiry time)
sessions: dict[str, tuple[str, float]] = {}


class LoginRequest(BaseModel):
    username: str
    password: str


@app.get("/health")
async def health():
    return {"status": "ok", "service": "authentication"}


@app.post("/login")
async def login(request: LoginRequest):
    if USERS.get(request.username) != request.password:
        raise HTTPException(401, "Wrong username or password")

    token = secrets.token_urlsafe(32)
    sessions[token] = (request.username, time.time() + TOKEN_LIFETIME_SECONDS)
    return {"token": token}


@app.get("/verify")
async def verify(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    session = sessions.get(credentials.credentials) if credentials else None
    if session is None or session[1] < time.time():
        raise HTTPException(401, "Invalid or expired token")
    return {"username": session[0]}