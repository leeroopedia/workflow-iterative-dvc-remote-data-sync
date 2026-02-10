"""Workspace checkout from local cache.

Restores DVC-tracked files from the local cache to the workspace using the
configured link type (reflink, hardlink, symlink, or copy).

Reference: dvc/repo/checkout.py:L109-214
"""

import logging
from dataclasses import dataclass, field
from typing import Optional

from dvc.repo import Repo

logger = logging.getLogger(__name__)


@dataclass
class CheckoutResult:
    """Result of a workspace checkout operation.

    Attributes:
        added: Files added to the workspace.
        modified: Files modified in the workspace.
        deleted: Files deleted from the workspace.
        failed: Files that failed to checkout.
    """

    added: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)

    @property
    def total_changes(self) -> int:
        """Total number of workspace changes."""
        return len(self.added) + len(self.modified) + len(self.deleted)

    @property
    def success(self) -> bool:
        """Whether checkout completed without failures."""
        return len(self.failed) == 0

    def summary(self) -> str:
        """Generate a human-readable checkout summary.

        Returns:
            Formatted summary string.
        """
        parts = []
        if self.added:
            parts.append(f"{len(self.added)} added")
        if self.modified:
            parts.append(f"{len(self.modified)} modified")
        if self.deleted:
            parts.append(f"{len(self.deleted)} deleted")
        if self.failed:
            parts.append(f"{len(self.failed)} failed")
        return f"Checkout: {', '.join(parts) or 'no changes'}"


class WorkspaceCheckout:
    """Restores DVC-tracked files from cache to the workspace.

    After data has been fetched to the local cache, checkout materializes the
    actual files in the workspace by creating links (reflink/hardlink/symlink)
    or copies from the cache directory.

    Args:
        repo: An initialized DVC repository instance.
    """

    def __init__(self, repo: Repo) -> None:
        self._repo = repo

    def checkout(
        self,
        targets: Optional[list[str]] = None,
        with_deps: bool = False,
        force: bool = False,
        relink: bool = False,
        recursive: bool = False,
        allow_missing: bool = False,
    ) -> CheckoutResult:
        """Checkout DVC-tracked files from cache to workspace.

        Compares the expected data index (from .dvc and dvc.lock files) with
        the actual workspace state and applies the necessary changes to bring
        the workspace in sync.

        Args:
            targets: Specific files/directories to checkout.
            with_deps: Include upstream dependencies.
            force: Overwrite modified workspace files without prompting.
            relink: Recreate file links even if content hasn't changed.
            recursive: Recurse into subdirectories.
            allow_missing: Skip missing cache entries without error.

        Returns:
            CheckoutResult with lists of changed files.

        Raises:
            CheckoutError: If files cannot be checked out and allow_missing
                is False.

        Example:
            >>> checkout = WorkspaceCheckout(repo)
            >>> result = checkout.checkout(force=True)
            >>> print(result.summary())
            Checkout: 3 added, 1 modified
        """
        logger.info(
            "Starting checkout (targets=%s, force=%s, relink=%s, allow_missing=%s)",
            targets,
            force,
            relink,
            allow_missing,
        )

        raw_result = self._repo.checkout(
            targets=targets,
            with_deps=with_deps,
            force=force,
            relink=relink,
            recursive=recursive,
            allow_missing=allow_missing,
        )

        result = CheckoutResult(
            added=raw_result.get("added", []),
            modified=raw_result.get("modified", []),
            deleted=raw_result.get("deleted", []),
            failed=raw_result.get("failed", []),
        )

        logger.info(result.summary())
        return result
