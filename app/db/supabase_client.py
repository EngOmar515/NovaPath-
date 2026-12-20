from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional


class SupabaseRestClient:
    """Lightweight PostgREST client for Supabase using Python stdlib."""

    def __init__(
        self,
        url: Optional[str] = None,
        service_role_key: Optional[str] = None,
    ) -> None:
        self.url = (url or os.getenv("SUPABASE_URL", "")).strip().rstrip("/")
        self.key = (service_role_key or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")).strip()

    @property
    def is_configured(self) -> bool:
        return bool(self.url and self.key)

    def _headers(self, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if extra:
            headers.update(extra)
        return headers

    def health_check(self) -> Dict[str, Any]:
        if not self.is_configured:
            return {"configured": False, "connected": False, "detail": "SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY not set"}
        endpoint = f"{self.url}/rest/v1/novapath_interactions?select=id&limit=1"
        req = urllib.request.Request(endpoint, headers=self._headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                return {"configured": True, "connected": resp.status == 200, "status": resp.status}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            return {"configured": True, "connected": False, "status": exc.code, "detail": body[:300]}
        except Exception as exc:
            return {"configured": True, "connected": False, "detail": str(exc)}

    def insert_row(self, table: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not self.is_configured:
            return None
        endpoint = f"{self.url}/rest/v1/{urllib.parse.quote(table)}"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=data,
            headers=self._headers({"Prefer": "return=representation"}),
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
            return rows[0] if isinstance(rows, list) and rows else None

    def select_rows(
        self,
        table: str,
        select: str = "*",
        limit: int = 20,
        order: str = "created_at.desc",
    ) -> List[Dict[str, Any]]:
        if not self.is_configured:
            return []
        qs = urllib.parse.urlencode({"select": select, "limit": str(limit), "order": order})
        endpoint = f"{self.url}/rest/v1/{urllib.parse.quote(table)}?{qs}"
        req = urllib.request.Request(endpoint, headers=self._headers(), method="GET")
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
            return rows if isinstance(rows, list) else []
