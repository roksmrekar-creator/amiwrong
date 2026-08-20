"""Connects to Outlook calendars via Microsoft Graph.

Two auth modes are supported, both via MSAL:

* App-only (client credentials): set OUTLOOK_CLIENT_ID, OUTLOOK_TENANT_ID and
  OUTLOOK_CLIENT_SECRET. Requires the Calendars.Read application permission
  (with admin consent) and OUTLOOK_MAILBOX set to the shared/dispatch
  mailbox's user principal name or object id.
* Delegated device-code flow: set OUTLOOK_CLIENT_ID and OUTLOOK_TENANT_ID
  only (no secret). On first run you'll be shown a code to enter at
  https://microsoft.com/devicelogin; the resulting token is cached to
  MSAL_TOKEN_CACHE_PATH so subsequent runs don't require re-auth as long as
  the refresh token stays valid.

A MockOutlookClient is also provided for local development/demo/testing so
the rest of the pipeline can be exercised without any Azure setup.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

import requests

GRAPH_BASE = "https://graph.microsoft.com/v1.0"
GRAPH_SCOPES_DELEGATED = ["Calendars.Read"]
GRAPH_SCOPES_APP_ONLY = ["https://graph.microsoft.com/.default"]


class OutlookAuthError(RuntimeError):
    pass


class OutlookClient:
    """Thin wrapper over Microsoft Graph calendar events."""

    def __init__(
        self,
        client_id: str,
        tenant_id: str,
        client_secret: Optional[str] = None,
        mailbox: Optional[str] = None,
        token_cache_path: Optional[str] = None,
    ):
        import msal  # imported lazily so the mock client has no hard dependency

        self._msal = msal
        self.client_id = client_id
        self.tenant_id = tenant_id
        self.client_secret = client_secret
        self.mailbox = mailbox
        self.authority = f"https://login.microsoftonline.com/{tenant_id}"

        self._cache = msal.SerializableTokenCache()
        self._cache_path = Path(token_cache_path) if token_cache_path else None
        if self._cache_path and self._cache_path.exists():
            self._cache.deserialize(self._cache_path.read_text())

        if client_secret:
            self._app = msal.ConfidentialClientApplication(
                client_id,
                authority=self.authority,
                client_credential=client_secret,
                token_cache=self._cache,
            )
        else:
            self._app = msal.PublicClientApplication(
                client_id, authority=self.authority, token_cache=self._cache
            )

    def _save_cache(self) -> None:
        if self._cache_path and self._cache.has_state_changed:
            self._cache_path.write_text(self._cache.serialize())

    def _acquire_token(self) -> str:
        if self.client_secret:
            result = self._app.acquire_token_for_client(scopes=GRAPH_SCOPES_APP_ONLY)
        else:
            accounts = self._app.get_accounts()
            result = None
            if accounts:
                result = self._app.acquire_token_silent(GRAPH_SCOPES_DELEGATED, account=accounts[0])
            if not result:
                flow = self._app.initiate_device_flow(scopes=GRAPH_SCOPES_DELEGATED)
                if "user_code" not in flow:
                    raise OutlookAuthError(f"Failed to start device flow: {flow}")
                print(flow["message"])  # noqa: T201 - user-facing auth instructions
                result = self._app.acquire_token_by_device_flow(flow)

        self._save_cache()
        if "access_token" not in result:
            raise OutlookAuthError(
                f"Failed to acquire Graph token: {result.get('error_description', result)}"
            )
        return result["access_token"]

    def _events_url(self, calendar_id: Optional[str]) -> str:
        base = f"{GRAPH_BASE}/users/{self.mailbox}" if self.mailbox else f"{GRAPH_BASE}/me"
        if calendar_id:
            return f"{base}/calendars/{calendar_id}/events"
        return f"{base}/events"

    def fetch_events(
        self,
        start: Optional[str] = None,
        end: Optional[str] = None,
        calendar_id: Optional[str] = None,
        top: int = 50,
    ) -> List[dict]:
        """Fetch events, optionally within [start, end) ISO-8601 bounds.

        Uses the calendarView endpoint when a date range is given (which
        correctly expands recurring events), otherwise falls back to the
        plain events listing.
        """
        token = self._acquire_token()
        headers = {"Authorization": f"Bearer {token}", "Prefer": 'outlook.timezone="UTC"'}

        if start and end:
            base = f"{GRAPH_BASE}/users/{self.mailbox}" if self.mailbox else f"{GRAPH_BASE}/me"
            url = f"{base}/calendarView"
            params = {"startDateTime": start, "endDateTime": end, "$top": top}
        else:
            url = self._events_url(calendar_id)
            params = {"$top": top}

        events: List[dict] = []
        while url:
            response = requests.get(url, headers=headers, params=params, timeout=30)
            response.raise_for_status()
            payload = response.json()
            events.extend(payload.get("value", []))
            url = payload.get("@odata.nextLink")
            params = None  # nextLink already includes query params

        return events


class MockOutlookClient:
    """Reads events from a local JSON file, standing in for OutlookClient."""

    def __init__(self, events_path: str):
        self.events_path = events_path

    def fetch_events(self, start=None, end=None, calendar_id=None, top=50) -> List[dict]:
        events = json.loads(Path(self.events_path).read_text())
        return events[:top]
