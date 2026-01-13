import httpx
import os
from typing import Dict, Any, Optional

BRAIN_URL = os.getenv("BRAIN_API_URL", "http://brain:8000")

class BrainClient:
    async def identify(self, channel: str, payload: Dict[str, Any]):
        return await self._post("/api/v2/auth/identify", {
            "channel": channel,
            "payload": payload
        })

    async def invoke(self, user_id: int, message: str, attachments: list = []):
        try:
            return await self._post("/api/v2/brain/invoke", {
                "user_id": user_id,
                "message_content": message,
                "attachments": attachments
            }, timeout=30.0)
        except Exception as e:
             print(f"❌ Brain Invoke Error: {e}")
             return {"response": "Brain overloaded.", "error": str(e)}

    # --- GENERIC HELPERS ---
    async def _post(self, path: str, json_body: Dict[str, Any], timeout: float = 10.0, headers: Dict = None):
        async with httpx.AsyncClient() as client:
            try:
                resp = await client.post(f"{BRAIN_URL}{path}", json=json_body, timeout=timeout, headers=headers)
                resp.raise_for_status()
                return resp.json()
            except httpx.HTTPStatusError as e:
                # Forward error details if available
                try:
                    detail = e.response.json().get("detail")
                    raise Exception(detail)
                except:
                    raise e
            except Exception as e:
                print(f"❌ Brain Request Error ({path}): {e}")
                raise e
    
    async def _get(self, path: str, headers: Dict = None, timeout: float = 10.0):
        async with httpx.AsyncClient() as client:
            try:
                resp = await client.get(f"{BRAIN_URL}{path}", headers=headers, timeout=timeout)
                resp.raise_for_status()
                return resp.json()
            except httpx.HTTPStatusError as e:
                try:
                    detail = e.response.json().get("detail")
                    raise Exception(detail)
                except:
                    raise e
            except Exception as e:
                print(f"❌ Brain Request Error ({path}): {e}")
                raise e

    # --- AUTH PROXIES ---
    async def login_guest(self):
        return await self._post("/api/v2/auth/guest", {})

    async def register(self, data: Dict, guest_jwt: str):
        return await self._post("/api/v2/auth/register", data, headers={"guest_jwt": guest_jwt})

    async def login(self, data: Dict):
        # NOTE: If using FastAPI Users, path might be /jwt/login. Assuming legacy or wrapper exists.
        return await self._post("/api/v2/auth/login", data)

    async def login_admin(self, data: Dict):
        return await self._post("/api/v2/auth/admin/login", data)

    async def login_google(self, data: Dict, auth_header: Optional[str]):
        headers = {}
        if auth_header:
            headers["Authorization"] = auth_header
        return await self._post("/api/v2/auth/google", data, headers=headers)

    async def get_me(self, token: str):
        # Pass tokens in headers
        return await self._get("/api/v2/auth/me", headers={"Authorization": f"Bearer {token}"})

    async def get_admin_me(self, token: str):
        # Validate admin token
        return await self._get("/api/v2/auth/admin/me", headers={"Authorization": f"Bearer {token}"})
