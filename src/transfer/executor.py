"""Data transfer execution engine.

Performs the actual data transfer between local cache and remote storage,
supporting push (upload), fetch (download to cache), and pull (fetch + checkout)
operations with parallel execution and progress reporting.

Reference: dvc/repo/push.py:L63-178, dvc/repo/fetch.py:L100-207, dvc/repo/pull.py:L9-56
"""

import logging
from dataclasses import dataclass
from typing import Optional

from dvc.exceptions import DvcException
from dvc.repo import Repo

logger = logging.getLogger(__name__)


@dataclass
class TransferResult:
    """Result of a data transfer operation.

    Attributes:
        transferred: Number of files successfully transferred.
        failed: Number of files that failed to transfer.
        operation: The transfer operation type (push/fetch/pull).
    """

    transferred: int = 0
    failed: int = 0
    operation: str = ""

    @property
    def success(self) -> bool:
        """Whether the transfer completed without failures."""
        return self.failed == 0

    def summary(self) -> str:
        """Generate a human-readable transfer summary.

        Returns:
            Formatted summary string.
        """
        status = "completed" if self.success else "completed with errors"
        return (
            f"{self.operation.capitalize()} {status}: "
            f"{self.transferred} file(s) transferred, "
            f"{self.failed} failed"
        )


class TransferExecutor:
    """Executes data transfer operations between local cache and remote storage.

    Wraps DVC's repo.push(), repo.fetch(), and repo.pull() methods to provide
    a unified transfer interface with structured results and error handling.

    Args:
        repo: An initialized DVC repository instance.
    """

    def __init__(self, repo: Repo) -> None:
        self._repo = repo

    def push(
        self,
        targets: Optional[list[str]] = None,
        jobs: Optional[int] = None,
        remote: Optional[str] = None,
        all_branches: bool = False,
        all_tags: bool = False,
        all_commits: bool = False,
        with_deps: bool = False,
        recursive: bool = False,
        run_cache: bool = False,
        glob: bool = False,
    ) -> TransferResult:
        """Push data from local cache to remote storage.

        Uploads DVC-tracked data objects that are present in the local cache
        but missing on the remote. Only transfers the diff -- objects already
        on the remote are skipped.

        Args:
            targets: Specific files/directories to push. Pushes all if None.
            jobs: Number of parallel upload threads.
            remote: Target remote name. Uses default if None.
            all_branches: Include data from all git branches.
            all_tags: Include data from all git tags.
            all_commits: Include data from all git commits.
            with_deps: Include upstream dependency outputs.
            recursive: Recurse into subdirectories.
            run_cache: Also push the pipeline run cache.
            glob: Expand shell glob patterns in targets.

        Returns:
            TransferResult with count of transferred and failed files.

        Raises:
            DvcException: On transfer failure (partial or complete).

        Example:
            >>> executor = TransferExecutor(repo)
            >>> result = executor.push(targets=["data/train.csv"], remote="myremote")
            >>> print(result.summary())
            Push completed: 1 file(s) transferred, 0 failed
        """
        logger.info(
            "Starting push (targets=%s, remote=%s, jobs=%s)",
            targets,
            remote or "default",
            jobs,
        )
        try:
            count = self._repo.push(
                targets=targets,
                jobs=jobs,
                remote=remote,
                all_branches=all_branches,
                all_tags=all_tags,
                all_commits=all_commits,
                with_deps=with_deps,
                recursive=recursive,
                run_cache=run_cache,
                glob=glob,
            )
            result = TransferResult(transferred=count, failed=0, operation="push")
            logger.info(result.summary())
            return result
        except DvcException as exc:
            failed = getattr(exc, "amount", 1)
            result = TransferResult(transferred=0, failed=failed, operation="push")
            logger.error("Push failed: %s", exc)
            raise

    def fetch(
        self,
        targets: Optional[list[str]] = None,
        jobs: Optional[int] = None,
        remote: Optional[str] = None,
        all_branches: bool = False,
        all_tags: bool = False,
        all_commits: bool = False,
        with_deps: bool = False,
        recursive: bool = False,
        run_cache: bool = False,
        max_size: Optional[int] = None,
        types: Optional[list[str]] = None,
    ) -> TransferResult:
        """Fetch data from remote storage to local cache.

        Downloads DVC-tracked data objects from the remote to the local cache
        without modifying the workspace. This is useful for pre-caching data
        before a checkout.

        Args:
            targets: Specific files/directories to fetch. Fetches all if None.
            jobs: Number of parallel download threads.
            remote: Source remote name. Uses default if None.
            all_branches: Include data from all git branches.
            all_tags: Include data from all git tags.
            all_commits: Include data from all git commits.
            with_deps: Include upstream dependency outputs.
            recursive: Recurse into subdirectories.
            run_cache: Also fetch the pipeline run cache.
            max_size: Skip files larger than this many bytes.
            types: Filter to specific output types (e.g., ["metrics", "plots"]).

        Returns:
            TransferResult with count of transferred and failed files.

        Raises:
            DvcException: On transfer failure (partial or complete).

        Example:
            >>> executor = TransferExecutor(repo)
            >>> result = executor.fetch(all_branches=True, jobs=8)
            >>> print(result.summary())
            Fetch completed: 15 file(s) transferred, 0 failed
        """
        logger.info(
            "Starting fetch (targets=%s, remote=%s, jobs=%s)",
            targets,
            remote or "default",
            jobs,
        )
        try:
            count = self._repo.fetch(
                targets=targets,
                jobs=jobs,
                remote=remote,
                all_branches=all_branches,
                all_tags=all_tags,
                all_commits=all_commits,
                with_deps=with_deps,
                recursive=recursive,
                run_cache=run_cache,
                max_size=max_size,
                types=types,
            )
            result = TransferResult(transferred=count, failed=0, operation="fetch")
            logger.info(result.summary())
            return result
        except DvcException as exc:
            failed = getattr(exc, "amount", 1)
            result = TransferResult(transferred=0, failed=failed, operation="fetch")
            logger.error("Fetch failed: %s", exc)
            raise

    def pull(
        self,
        targets: Optional[list[str]] = None,
        jobs: Optional[int] = None,
        remote: Optional[str] = None,
        all_branches: bool = False,
        all_tags: bool = False,
        all_commits: bool = False,
        with_deps: bool = False,
        force: bool = False,
        recursive: bool = False,
        run_cache: bool = False,
        glob: bool = False,
        allow_missing: bool = False,
    ) -> dict:
        """Pull data from remote and check out to workspace.

        Combines fetch (remote -> cache) and checkout (cache -> workspace)
        into a single operation. This is the most common sync command for
        restoring tracked files in a new or updated workspace.

        Args:
            targets: Specific files/directories to pull. Pulls all if None.
            jobs: Number of parallel download threads.
            remote: Source remote name. Uses default if None.
            all_branches: Include data from all git branches.
            all_tags: Include data from all git tags.
            all_commits: Include data from all git commits.
            with_deps: Include upstream dependency outputs.
            force: Overwrite modified workspace files.
            recursive: Recurse into subdirectories.
            run_cache: Also pull the pipeline run cache.
            glob: Expand shell glob patterns in targets.
            allow_missing: Tolerate missing cache entries without error.

        Returns:
            Dictionary with transfer stats and checkout details:
            - "fetched": Number of files downloaded
            - "added": List of files added to workspace
            - "modified": List of files modified in workspace
            - "deleted": List of files deleted from workspace

        Raises:
            DvcException: On transfer or checkout failure.

        Example:
            >>> executor = TransferExecutor(repo)
            >>> result = executor.pull(force=True, remote="myremote")
            >>> print(f"Fetched {result['fetched']}, "
            ...       f"added {len(result.get('added', []))} files")
        """
        logger.info(
            "Starting pull (targets=%s, remote=%s, force=%s)",
            targets,
            remote or "default",
            force,
        )
        result = self._repo.pull(
            targets=targets,
            jobs=jobs,
            remote=remote,
            all_branches=all_branches,
            all_tags=all_tags,
            all_commits=all_commits,
            with_deps=with_deps,
            force=force,
            recursive=recursive,
            run_cache=run_cache,
            glob=glob,
            allow_missing=allow_missing,
        )
        stats = result.get("stats", {})
        logger.info(
            "Pull complete: fetched=%s, added=%d, modified=%d, deleted=%d",
            stats.get("fetched", 0),
            len(result.get("added", [])),
            len(result.get("modified", [])),
            len(result.get("deleted", [])),
        )
        return result
