import uuid

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr

app = FastAPI()
security = HTTPBearer(auto_error=False)

USERS: dict[str, dict] = {}
TOKENS: dict[str, str] = {}


class RegisterIn(BaseModel):
    username: str
    password: str
    email: EmailStr
    name: str


class LoginIn(BaseModel):
    username: str
    password: str


class ProfileUpdate(BaseModel):
    email: EmailStr | None = None
    name: str | None = None


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(security)) -> str:
    if creds is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No token")
    username = TOKENS.get(creds.credentials)
    if not username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    return username


def public_profile(username: str) -> dict:
    user = USERS[username]
    return {"username": user["username"], "email": user["email"], "name": user["name"]}


@app.post("/api/register", status_code=201)
def register(payload: RegisterIn):
    if payload.username in USERS:
        raise HTTPException(status_code=409, detail="User already exists")
    if not payload.password:
        raise HTTPException(status_code=422, detail="Password is required")
    USERS[payload.username] = payload.model_dump()
    token = uuid.uuid4().hex
    TOKENS[token] = payload.username
    return {"access_token": token, **public_profile(payload.username)}


@app.post("/api/login")
def login(payload: LoginIn):
    user = USERS.get(payload.username)
    if not user or user["password"] != payload.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = uuid.uuid4().hex
    TOKENS[token] = payload.username
    return {"access_token": token}


@app.get("/api/profile")
def get_profile(username: str = Depends(current_user)):
    return public_profile(username)


@app.put("/api/profile")
def update_profile(payload: ProfileUpdate, username: str = Depends(current_user)):
    user = USERS[username]
    if payload.email is not None:
        user["email"] = payload.email
    if payload.name is not None:
        user["name"] = payload.name
    return public_profile(username)