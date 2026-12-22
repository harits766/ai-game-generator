"""Cek login host. Browser login lewat Firebase Auth (Google dkk), API cuma verifikasi ID token-nya."""
from __future__ import annotations

import jwt
from fastapi import Header, HTTPException

from . import settings
from .db import Session, User

JWKS_URL = "https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com"
_jwks = jwt.PyJWKClient(JWKS_URL, cache_keys=True, lifespan=3600)


def verify_token(token: str, guest: bool = False) -> dict:
    """Return klaim token kalau sah. Login anonim (pemain di arena) ditolak kecuali guest=True: host wajib punya akun."""
    try:
        key = _jwks.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], audience=settings.FIREBASE_PROJECT_ID,
                            issuer=f"https://securetoken.google.com/{settings.FIREBASE_PROJECT_ID}",
                            options={"require": ["exp", "iat", "sub"]})
    except jwt.PyJWKClientConnectionError as e:
        raise HTTPException(503, "Server login lagi ga bisa dihubungi, coba lagi sebentar.") from e
    except jwt.PyJWTError as e:
        raise HTTPException(401, "Sesi login ga valid atau udah habis. Login lagi ya.") from e
    if not claims["sub"] or not guest and claims.get("firebase", {}).get("sign_in_provider") == "anonymous":
        raise HTTPException(401, "Host harus login pakai akun Google.")
    return claims


def _bearer(authorization: str) -> str:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Login dulu ya.")
    return token


def guest(authorization: str = Header("")) -> tuple[str, str]:
    """(uid, token) siapa pun yang lagi di arena, termasuk login anonim. Cuma buat ngirim penilaian."""
    token = _bearer(authorization)
    return verify_token(token, guest=True)["sub"], token


def current_user(authorization: str = Header("")) -> User:
    claims = verify_token(_bearer(authorization))
    email, name = claims.get("email", ""), claims.get("name", "")[:200]
    with Session.begin() as s:
        user = s.get(User, claims["sub"])
        if user is None:
            user = User(id=claims["sub"])
            s.add(user)
        user.email, user.name = email, name
    user.is_admin = claims.get("email_verified") is True and email.lower() in settings.ADMIN_EMAILS
    return user


def consented_user(authorization: str = Header("")) -> User:
    user = current_user(authorization)
    if not user.consent_at:
        raise HTTPException(403, "Setujui syarat layanan dulu ya.")
    return user


def admin_user(authorization: str = Header("")) -> User:
    user = current_user(authorization)
    if not user.is_admin:
        raise HTTPException(403, "Halaman ini khusus admin.")
    return user
