"""Environment-driven configuration for connecting to Outlook."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class OutlookConfig:
    client_id: Optional[str]
    tenant_id: Optional[str]
    client_secret: Optional[str]
    mailbox: Optional[str]
    token_cache_path: Optional[str]

    @property
    def is_configured(self) -> bool:
        return bool(self.client_id and self.tenant_id)

    @classmethod
    def from_env(cls) -> "OutlookConfig":
        return cls(
            client_id=os.environ.get("OUTLOOK_CLIENT_ID"),
            tenant_id=os.environ.get("OUTLOOK_TENANT_ID"),
            client_secret=os.environ.get("OUTLOOK_CLIENT_SECRET"),
            mailbox=os.environ.get("OUTLOOK_MAILBOX"),
            token_cache_path=os.environ.get("MSAL_TOKEN_CACHE_PATH", ".msal_token_cache.json"),
        )
