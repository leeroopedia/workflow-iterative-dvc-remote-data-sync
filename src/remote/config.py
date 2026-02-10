"""Remote storage configuration management.

Loads and validates DVC remote configuration from the layered config system
(system -> global -> repo -> local precedence). Supports all DVC-compatible
storage backends: S3, GCS, Azure, SSH, HDFS, HTTP, WebDAV, and local storage.

Reference: dvc/config.py, dvc/config_schema.py
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Supported remote storage protocols
SUPPORTED_PROTOCOLS = {
    "s3": "Amazon S3",
    "gs": "Google Cloud Storage",
    "azure": "Azure Blob Storage",
    "ssh": "SSH/SFTP",
    "hdfs": "Hadoop HDFS",
    "http": "HTTP",
    "https": "HTTPS",
    "webdav": "WebDAV",
    "webdavs": "WebDAVS",
    "gdrive": "Google Drive",
    "oss": "Alibaba OSS",
    "": "Local filesystem",
}

# Default configuration values from dvc/config_schema.py
REMOTE_DEFAULTS = {
    "jobs": None,
    "checksum_jobs": None,
    "worktree": False,
    "version_aware": False,
    "verify": False,
}

S3_DEFAULTS = {
    "use_ssl": True,
    "allow_anonymous_login": False,
}

GCS_DEFAULTS = {
    "allow_anonymous_login": False,
}

CACHE_DEFAULTS = {
    "type": None,  # reflink > hardlink > symlink > copy (auto-detected)
    "slow_link_warning": True,
    "verify": False,
}


@dataclass
class RemoteConfig:
    """Configuration for a single DVC remote storage backend.

    Attributes:
        name: Remote name as configured in .dvc/config.
        url: Storage URL (e.g., s3://bucket/path, gs://bucket).
        protocol: Storage protocol extracted from the URL.
        jobs: Number of parallel transfer threads.
        worktree: Whether this is a worktree-enabled remote.
        version_aware: Whether the remote supports object versioning.
        verify: Whether to verify transfers after completion.
        extra: Additional protocol-specific configuration options.
    """

    name: str
    url: str
    protocol: str = ""
    jobs: Optional[int] = None
    worktree: bool = False
    version_aware: bool = False
    verify: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.protocol:
            self.protocol = self._detect_protocol(self.url)
        if self.worktree and not self.version_aware:
            self.version_aware = True
            logger.debug(
                "Enabling version_aware for worktree remote '%s'", self.name
            )

    @staticmethod
    def _detect_protocol(url: str) -> str:
        """Extract the protocol from a storage URL.

        Args:
            url: Remote storage URL.

        Returns:
            Protocol string (e.g., "s3", "gs", "azure").
            Returns empty string for local paths.
        """
        if "://" in url:
            return url.split("://", 1)[0].lower()
        return ""

    @property
    def protocol_display_name(self) -> str:
        """Human-readable name for the storage protocol."""
        return SUPPORTED_PROTOCOLS.get(self.protocol, f"Unknown ({self.protocol})")

    def validate(self) -> None:
        """Validate the remote configuration.

        Raises:
            ValueError: If the configuration is invalid.
        """
        if not self.url:
            raise ValueError(f"Remote '{self.name}' has no URL configured")
        if self.protocol not in SUPPORTED_PROTOCOLS:
            logger.warning(
                "Unrecognized protocol '%s' for remote '%s'. "
                "This may work if appropriate fsspec backend is installed.",
                self.protocol,
                self.name,
            )
        if self.jobs is not None and self.jobs < 1:
            raise ValueError(
                f"Remote '{self.name}' has invalid jobs={self.jobs}. Must be >= 1."
            )
