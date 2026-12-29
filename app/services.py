import secrets

import httpx
from redis.asyncio import Redis

from app.config import settings


class OTPStore:
    def __init__(self) -> None:
        self.redis = Redis.from_url(settings.redis_url, decode_responses=True)

    async def request(self, phone: str) -> str:
        normalized_phone = phone.strip()
        cooldown_key = f"otp:cooldown:{normalized_phone}"
        if await self.redis.get(cooldown_key):
            raise ValueError("OTP was recently requested")

        code = f"{secrets.randbelow(1_000_000):06d}"
        pipeline = self.redis.pipeline()
        pipeline.setex(f"otp:{normalized_phone}", settings.otp_ttl_seconds, code)
        pipeline.setex(cooldown_key, settings.otp_request_cooldown_seconds, "1")
        pipeline.setex(f"otp:attempts:{normalized_phone}", settings.otp_ttl_seconds, "0")
        await pipeline.execute()
        return code

    async def verify(self, phone: str, code: str) -> bool:
        normalized_phone = phone.strip()
        otp_key = f"otp:{normalized_phone}"
        attempts_key = f"otp:attempts:{normalized_phone}"

        expected_code = await self.redis.get(otp_key)
        attempts = int(await self.redis.get(attempts_key) or 0)

        if attempts >= settings.otp_max_attempts:
            await self.redis.delete(otp_key)
            return False

        if not expected_code or not secrets.compare_digest(expected_code, code):
            await self.redis.incr(attempts_key)
            return False

        await self.redis.delete(otp_key, attempts_key)
        return True


otp_store = OTPStore()


async def send_sms(phone: str, message: str) -> None:
    if settings.environment == "development":
        print(f"[Development SMS to {phone}] {message}")
        return

    credentials = (
        settings.twilio_account_sid,
        settings.twilio_auth_token,
        settings.twilio_from_number,
    )
    if not all(credentials):
        raise RuntimeError("Twilio SMS provider is not configured")

    account_sid, auth_token, from_number = credentials
    async with httpx.AsyncClient(auth=(account_sid, auth_token)) as client:
        response = await client.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json",
            data={"From": from_number, "To": phone, "Body": message},
        )
        response.raise_for_status()
