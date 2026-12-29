from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import User
from app.schemas import OTPRequest, OTPVerify, TokenResponse
from app.security import create_access_token
from app.services import otp_store, send_sms

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/otp/request", status_code=status.HTTP_202_ACCEPTED)
async def request_otp(payload: OTPRequest) -> dict[str, str]:
    try:
        code = await otp_store.request(payload.phone)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc

    await send_sms(
        payload.phone,
        f"Your Save me buddy verification code is {code}. It expires in 5 minutes.",
    )
    return {"status": "code_sent"}


@router.post("/otp/verify", response_model=TokenResponse)
async def verify_otp(
    payload: OTPVerify,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    if not await otp_store.verify(payload.phone, payload.code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired code",
        )

    user = await session.scalar(select(User).where(User.phone == payload.phone))
    if not user:
        user = User(phone=payload.phone)
        session.add(user)
        await session.commit()
        await session.refresh(user)

    return TokenResponse(access_token=create_access_token(str(user.id)))
