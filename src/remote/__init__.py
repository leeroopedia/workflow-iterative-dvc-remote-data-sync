"""Remote storage configuration and management.

Handles resolution of DVC remote storage backends from layered configuration,
including authentication, transport options, and version-aware storage support.
"""

from src.remote.config import RemoteConfig
from src.remote.resolver import RemoteResolver

__all__ = ["RemoteConfig", "RemoteResolver"]
