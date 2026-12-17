"""Payment routes (test mode)."""
from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, HTTPException
from database import get_db
from .auth import get_current_user
from models import PaymentRequest, PaymentOut

router = APIRouter(prefix="/payments", tags=["payments"])

TEST_MODE = True  # Set False only with real provider keys


@router.post("", response_model=PaymentOut)
def create_payment(
    payload: PaymentRequest,
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    reference = f"rw_{uuid.uuid4().hex[:12]}"
    with db as conn:
        cur = conn.execute(
            "INSERT INTO payments (user_id, listing_id, amount_ngn, status, test_mode, reference) "
            "VALUES (?, ?, ?, 'succeeded', ?, ?)",
            (current_user["id"], payload.listing_id, payload.amount_ngn, 1 if TEST_MODE else 0, reference),
        )
        conn.commit()
    return {
        "id": cur.lastrowid,
        "status": "succeeded",
        "amount_ngn": payload.amount_ngn,
        "test_mode": TEST_MODE,
        "reference": reference,
    }
