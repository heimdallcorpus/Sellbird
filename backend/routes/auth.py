"""Auth routes: register, login, me."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from database import get_db
from auth import hash_password, verify_password, create_access_token, decode_token
from models import UserRegister, UserLogin, TokenOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db=Depends(get_db)):
    sub = decode_token(token)
    if sub is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    with db as conn:
        cur = conn.execute("SELECT id, email, name FROM users WHERE id = ?", (int(sub),))
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return {"id": row[0], "email": row[1], "name": row[2]}


@router.post("/register", response_model=TokenOut)
def register(payload: UserRegister, db=Depends(get_db)):
    with db as conn:
        cur = conn.execute("SELECT id FROM users WHERE email = ?", (payload.email,))
        if cur.fetchone():
            raise HTTPException(status_code=400, detail="Email already registered")
        cur = conn.execute(
            "INSERT INTO users (email, password_hash, name) VALUES (?, ?, ?)",
            (payload.email, hash_password(payload.password), payload.name),
        )
        conn.commit()
        user_id = cur.lastrowid
    return {"access_token": create_access_token(user_id), "token_type": "bearer"}


@router.post("/login", response_model=TokenOut)
def login(payload: UserLogin, db=Depends(get_db)):
    with db as conn:
        cur = conn.execute(
            "SELECT id, password_hash FROM users WHERE email = ?", (payload.email,)
        )
        row = cur.fetchone()
    if row is None or not verify_password(payload.password, row[1]):
        raise HTTPException(status_code=400, detail="Invalid email or password")
    return {"access_token": create_access_token(row[0]), "token_type": "bearer"}


@router.get("/me", response_model=UserOut)
def me(current_user=Depends(get_current_user)):
    return current_user
