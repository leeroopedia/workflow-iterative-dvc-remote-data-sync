"""Local-remote state comparison.

Compares hash inventories between local cache and remote storage to determine
which objects are missing on either side and need to be transferred.

Reference: dvc/data_cloud.py:L290-328
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from dvc.repo import Repo

logger = logging.getLogger(__name__)


@dataclass
class SyncStatus:
    """Result of comparing local cache state with remote storage.

    Attributes:
        ok: Objects present in both local cache and remote.
        missing: Objects not present in either location.
        new: Objects present locally but not on remote (candidates for push).
        deleted: Objects present on remote but not locally (candidates for fetch).
    """

    ok: list[Any] = field(default_factory=list)
    missing: list[Any] = field(default_factory=list)
    new: list[Any] = field(default_factory=list)
    deleted: list[Any] = field(default_factory=list)

    @property
    def needs_push(self) -> int:
        """Count of objects that need to be pushed to remote."""
        return len(self.new)

    @property
    def needs_fetch(self) -> int:
        """Count of objects that need to be fetched from remote."""
        return len(self.deleted)

    @property
    def is_synced(self) -> bool:
        """Whether local and remote are fully synchronized."""
        return not self.new and not self.deleted and not self.missing

    def summary(self) -> str:
        """Generate a human-readable status summary.

        Returns:
            Formatted status string.
        """
        return (
            f"Sync status: {len(self.ok)} synced, "
            f"{len(self.new)} to push, "
            f"{len(self.deleted)} to fetch, "
            f"{len(self.missing)} missing"
        )


class StateComparator:
    """Compares local cache and remote storage states.

    Uses DVC's DataCloud.status() to perform content-hash comparison between
    the local object database and the configured remote storage.

    Args:
        repo: An initialized DVC repository instance.
    """

    def __init__(self, repo: Repo) -> None:
        self._repo = repo

    def compare(
        self,
        objs: list[Any],
        jobs: Optional[int] = None,
        remote: Optional[str] = None,
    ) -> SyncStatus:
        """Compare local and remote state for the given objects.

        Delegates to DataCloud.status() which uses dvc_data's compare_status
        to check which hash objects exist locally vs. on the remote.

        Args:
            objs: List of HashInfo objects to compare.
            jobs: Number of parallel comparison threads.
            remote: Remote name to compare against.

        Returns:
            SyncStatus with categorized objects.

        Example:
            >>> comparator = StateComparator(repo)
            >>> status = comparator.compare(hash_objects)
            >>> print(status.summary())
            Sync status: 10 synced, 2 to push, 0 to fetch, 0 missing
        """
        logger.info(
            "Comparing local and remote state for %d objects (remote=%s)",
            len(objs),
            remote or "default",
        )

        result = self._repo.cloud.status(
            objs, jobs=jobs, remote=remote
        )

        status = SyncStatus(
            ok=list(result.ok),
            missing=list(result.missing),
            new=list(result.new),
            deleted=list(result.deleted),
        )

        logger.info(status.summary())
        return status
