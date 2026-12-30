"""
TONE3000 REST API & OAuth 2.0 PKCE (S256) client for PocketMaster Tone Studio.

Key distinction (per official TONE3000 API docs):
  - Publishable Key (`t3k_pub_...`): safe OAuth `client_id` used to sign in via
    browser OAuth PKCE flow and obtain a Bearer `access_token` + `refresh_token`.
  - Secret Key (`t3k_cs_...`): server-only secret — NEVER needed in a desktop app.
"""
from __future__ import annotations

import base64
import hashlib
import secrets
import time
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlencode

import httpx

TONE3000_BASE_URL = "https://www.tone3000.com"


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def create_pkce_pair() -> dict[str, str]:
    verifier = _b64url(secrets.token_bytes(32))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    state = _b64url(secrets.token_bytes(16))
    return {"codeVerifier": verifier, "codeChallenge": challenge, "state": state}


def build_oauth_authorize_url(
    publishable_key: str,
    redirect_uri: str,
    code_challenge: str,
    state: str,
    prompt: Optional[str] = None,
    gears: Optional[str] = None,
    base_url: str = TONE3000_BASE_URL,
) -> str:
    params: dict[str, str] = {
        "client_id": publishable_key.strip(),
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "state": state,
    }
    if prompt:
        params["prompt"] = prompt
    if gears:
        params["gears"] = gears
        params["format"] = "nam"
        params["preview"] = "true"
    return f"{base_url.rstrip('/')}/api/v1/oauth/authorize?{urlencode(params)}"


def exchange_oauth_code(
    publishable_key: str,
    redirect_uri: str,
    code: str,
    code_verifier: str,
    base_url: str = TONE3000_BASE_URL,
) -> dict[str, Any]:
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.post(
            f"{base_url.rstrip('/')}/api/v1/oauth/token",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "grant_type": "authorization_code",
                "code": code,
                "code_verifier": code_verifier,
                "redirect_uri": redirect_uri,
                "client_id": publishable_key.strip(),
            },
        )
        resp.raise_for_status()
        data = resp.json()
    return {
        "access_token": data["access_token"],
        "refresh_token": data.get("refresh_token", ""),
        "expires_at": int(time.time() + int(data.get("expires_in", 3600))),
    }


def refresh_oauth_token(
    publishable_key: str,
    refresh_token: str,
    base_url: str = TONE3000_BASE_URL,
) -> dict[str, Any]:
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.post(
            f"{base_url.rstrip('/')}/api/v1/oauth/token",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": publishable_key.strip(),
            },
        )
        resp.raise_for_status()
        data = resp.json()
    return {
        "access_token": data["access_token"],
        "refresh_token": data.get("refresh_token", refresh_token),
        "expires_at": int(time.time() + int(data.get("expires_in", 3600))),
    }


def classify_gear_ir_need(gear_type: Optional[str], title: str = "", tags: list[str] | None = None) -> dict[str, Any]:
    g = (gear_type or "").strip().lower()
    text = f"{title} {' '.join(tags or [])}".lower()

    if g in ("full-rig", "full_rig", "rig", "amp-cab", "combo"):
        return {"isFullRig": True, "needsPocketMasterIR": False, "reason": f"gear={gear_type}"}
    if g in ("amp", "head", "preamp", "pedal"):
        if any(k in text for k in ("full rig", "fullrig", "w/ cab", "with cab", "sm57", "v30 cab", "4x12")):
            return {"isFullRig": True, "needsPocketMasterIR": False, "reason": "title/tags indicate baked-in cab"}
        return {"isFullRig": False, "needsPocketMasterIR": True, "reason": f"gear={gear_type} (head/DI capture)"}

    if any(k in text for k in ("di capture", "head only", "amp only", "no cab", "direct")):
        return {"isFullRig": False, "needsPocketMasterIR": True, "reason": "title indicates DI/head only"}
    if any(k in text for k in ("full rig", "fullrig", "cab", "sm57", "4x12", "2x12", "1x12")):
        return {"isFullRig": True, "needsPocketMasterIR": False, "reason": "title indicates cab/mic included"}

    return {"isFullRig": True, "needsPocketMasterIR": False, "reason": "default assumption (verify by ear)"}


class Tone3000Client:
    def __init__(self, access_token: Optional[str] = None, base_url: str = TONE3000_BASE_URL) -> None:
        self.access_token = access_token
        self.base_url = base_url.rstrip("/")

    def _headers(self) -> dict[str, str]:
        h = {"Accept": "application/json", "User-Agent": "PocketMasterToneStudio/3.0"}
        if self.access_token:
            h["Authorization"] = f"Bearer {self.access_token}"
        return h

    def get_tone(self, tone_id: str | int) -> dict[str, Any]:
        with httpx.Client(timeout=20.0, follow_redirects=True) as client:
            resp = client.get(f"{self.base_url}/api/v1/tones/{tone_id}", headers=self._headers())
            resp.raise_for_status()
            item = resp.json()
        gear_val = item.get("gear") or item.get("gear_type")
        title = item.get("title") or item.get("name") or ""
        tags = [str(t) for t in (item.get("tags") or [])]
        return {**item, **classify_gear_ir_need(gear_val, title, tags)}

    def search_tones(
        self,
        query: str = "",
        gear: Optional[str] = None,
        sort: str = "trending",
        page: int = 1,
        page_size: int = 12,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"page": page, "page_size": page_size}
        if query:
            params["query"] = query
        if gear:
            params["gears"] = gear
        if sort:
            params["sort"] = sort

        with httpx.Client(timeout=20.0, follow_redirects=True) as client:
            resp = client.get(f"{self.base_url}/api/v1/tones/search", params=params, headers=self._headers())
            resp.raise_for_status()
            payload = resp.json()

        items = payload.get("data") or payload.get("tones") or (payload if isinstance(payload, list) else [])
        enriched = []
        for item in items:
            if not isinstance(item, dict):
                continue
            gear_val = item.get("gear") or item.get("gear_type")
            title = item.get("title") or item.get("name") or ""
            tags = [str(t) for t in (item.get("tags") or [])]
            enriched.append({**item, **classify_gear_ir_need(gear_val, title, tags)})

        return {"items": enriched, "rawCount": len(enriched)}

    def list_models(self, tone_id: str | int, architecture: Optional[str] = None) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"tone_id": str(tone_id)}
        if architecture:
            params["architecture"] = architecture
        with httpx.Client(timeout=20.0, follow_redirects=True) as client:
            resp = client.get(f"{self.base_url}/api/v1/models", params=params, headers=self._headers())
            if resp.status_code == 404:
                resp = client.get(
                    f"{self.base_url}/api/v1/tones/{tone_id}/models",
                    params={"architecture": architecture} if architecture else {},
                    headers=self._headers(),
                )
            resp.raise_for_status()
            data = resp.json()
        if isinstance(data, list):
            return data
        return data.get("data") or data.get("models") or []

    def download_model(self, model_url: str, dest_path: Path) -> Path:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        with httpx.Client(timeout=45.0, follow_redirects=True) as client:
            resp = client.get(model_url, headers=self._headers())
            resp.raise_for_status()
            dest_path.write_bytes(resp.content)
        return dest_path
