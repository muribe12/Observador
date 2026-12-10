"""
Observador de Gasto Público — Shared Azure Authentication
Uses InteractiveBrowserCredential so the user logs in via browser once,
then the token is cached for subsequent calls.
"""

import logging
from azure.identity import InteractiveBrowserCredential, TokenCachePersistenceOptions

log = logging.getLogger(__name__)

_credential = None


def get_azure_credential() -> InteractiveBrowserCredential:
    """Return a cached InteractiveBrowserCredential.

    First call opens the browser for Microsoft login.
    Subsequent calls reuse the cached credential.
    """
    global _credential
    if _credential is None:
        log.info("Initializing Azure credential — browser login may be required")
        _credential = InteractiveBrowserCredential(
            cache_persistence_options=TokenCachePersistenceOptions(allow_unencrypted_storage=True),
        )
        # Pre-acquire token immediately so the browser flow completes before
        # any SDK client tries to use it (avoids "state mismatch" errors)
        log.info("Acquiring initial token...")
        _credential.get_token("https://cognitiveservices.azure.com/.default")
        log.info("Token acquired successfully")
    return _credential
