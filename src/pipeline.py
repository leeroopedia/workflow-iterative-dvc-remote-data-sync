"""Remote Data Sync pipeline orchestrator.

Coordinates the six-step workflow for synchronizing DVC-tracked data between
local cache and remote storage backends:

    1. Configure Remote Storage
    2. Collect Transfer Targets
    3. Compare Local and Remote State
    4. Execute Transfer (push/fetch)
    5. Checkout to Workspace (pull only)
    6. Update Data Index
"""

import logging
from typing import Any, Optional

from dvc.repo import Repo

from src.index.collector import TargetCollector
from src.index.comparator import StateComparator
from src.remote.resolver import RemoteResolver
from src.transfer.checkout import WorkspaceCheckout
from src.transfer.executor import TransferExecutor, TransferResult
from src.transfer.index_updater import DataIndexUpdater

logger = logging.getLogger(__name__)


class RemoteDataSyncPipeline:
    """Orchestrates the DVC remote data sync workflow.

    Coordinates remote resolution, target collection, state comparison,
    data transfer, workspace checkout, and index updates into a single
    coherent pipeline.

    Args:
        repo_path: Path to the DVC repository root. Uses current directory if None.
        repo: Pre-initialized Repo instance. Created from repo_path if None.

    Example:
        >>> pipeline = RemoteDataSyncPipeline(repo_path="/path/to/repo")
        >>> result = pipeline.pull(remote="myremote", jobs=8)
        >>> print(f"Fetched {result['fetched']} files")

        >>> result = pipeline.push(targets=["data/train.csv"])
        >>> print(f"Pushed {result.transferred} files")
    """

    def __init__(
        self,
        repo_path: Optional[str] = None,
        repo: Optional[Repo] = None,
    ) -> None:
        self._repo = repo or Repo(repo_path or ".")
        self._remote_resolver = RemoteResolver(self._repo)
        self._collector = TargetCollector(self._repo)
        self._comparator = StateComparator(self._repo)
        self._executor = TransferExecutor(self._repo)
        self._checkout = WorkspaceCheckout(self._repo)
        self._index_updater = DataIndexUpdater(self._repo)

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
        """Execute a full push pipeline.

        Steps executed:
            1. Resolve remote storage configuration
            2. Push data from local cache to remote
            3. Update data index

        Args:
            targets: Specific files/directories to push.
            jobs: Number of parallel upload threads.
            remote: Target remote name.
            all_branches: Include all git branches.
            all_tags: Include all git tags.
            all_commits: Include all git commits.
            with_deps: Include upstream dependencies.
            recursive: Recurse into subdirectories.
            run_cache: Also push the pipeline run cache.
            glob: Expand shell glob patterns.

        Returns:
            TransferResult with transfer statistics.
        """
        logger.info("=== Starting Push Pipeline ===")

        # Step 1: Configure remote storage
        config = self._remote_resolver.resolve(name=remote, command="push")
        logger.info("Step 1/3: Remote configured -> %s", config.url)

        # Steps 2-4: Execute push (DVC handles collection, comparison, and transfer)
        result = self._executor.push(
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
        logger.info("Step 2/3: Transfer complete -> %s", result.summary())

        # Step 6: Update data index
        self._index_updater.drop_index()
        if config.version_aware:
            self._index_updater.update_push_metadata(remote=remote)
        logger.info("Step 3/3: Data index updated")

        logger.info("=== Push Pipeline Complete ===")
        return result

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
        """Execute a full fetch pipeline.

        Downloads data from remote to local cache without modifying the workspace.

        Steps executed:
            1. Resolve remote storage configuration
            2. Fetch data from remote to local cache
            3. Update data index

        Args:
            targets: Specific files/directories to fetch.
            jobs: Number of parallel download threads.
            remote: Source remote name.
            all_branches: Include all git branches.
            all_tags: Include all git tags.
            all_commits: Include all git commits.
            with_deps: Include upstream dependencies.
            recursive: Recurse into subdirectories.
            run_cache: Also fetch the pipeline run cache.
            max_size: Skip files larger than this many bytes.
            types: Filter to specific output types.

        Returns:
            TransferResult with transfer statistics.
        """
        logger.info("=== Starting Fetch Pipeline ===")

        # Step 1: Configure remote storage
        config = self._remote_resolver.resolve(name=remote, command="fetch")
        logger.info("Step 1/3: Remote configured -> %s", config.url)

        # Steps 2-4: Execute fetch
        result = self._executor.fetch(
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
        logger.info("Step 2/3: Transfer complete -> %s", result.summary())

        # Step 6: Update data index
        self._index_updater.drop_index()
        logger.info("Step 3/3: Data index updated")

        logger.info("=== Fetch Pipeline Complete ===")
        return result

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
    ) -> dict[str, Any]:
        """Execute a full pull pipeline (fetch + checkout).

        Downloads data from remote to local cache, then checks out files to
        the workspace.

        Steps executed:
            1. Resolve remote storage configuration
            2. Fetch data from remote to local cache
            3. Checkout files from cache to workspace
            4. Update data index

        Args:
            targets: Specific files/directories to pull.
            jobs: Number of parallel download threads.
            remote: Source remote name.
            all_branches: Include all git branches.
            all_tags: Include all git tags.
            all_commits: Include all git commits.
            with_deps: Include upstream dependencies.
            force: Overwrite modified workspace files.
            recursive: Recurse into subdirectories.
            run_cache: Also pull the pipeline run cache.
            glob: Expand shell glob patterns.
            allow_missing: Tolerate missing cache entries.

        Returns:
            Dictionary with fetch count and checkout details.
        """
        logger.info("=== Starting Pull Pipeline ===")

        # Step 1: Configure remote storage
        config = self._remote_resolver.resolve(name=remote, command="pull")
        logger.info("Step 1/4: Remote configured -> %s", config.url)

        # Steps 2-5: Execute pull (fetch + checkout in one call)
        result = self._executor.pull(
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
        logger.info(
            "Step 2-3/4: Fetch and checkout complete -> "
            "added=%d, modified=%d, deleted=%d",
            len(result.get("added", [])),
            len(result.get("modified", [])),
            len(result.get("deleted", [])),
        )

        # Step 6: Update data index
        self._index_updater.drop_index()
        logger.info("Step 4/4: Data index updated")

        logger.info("=== Pull Pipeline Complete ===")
        return result

    def status(
        self,
        targets: Optional[list[str]] = None,
        jobs: Optional[int] = None,
        remote: Optional[str] = None,
        with_deps: bool = False,
        recursive: bool = False,
    ) -> dict[str, Any]:
        """Check synchronization status between local cache and remote.

        Compares local and remote state without transferring any data.

        Args:
            targets: Specific targets to check.
            jobs: Number of parallel status check threads.
            remote: Remote name to check against.
            with_deps: Include upstream dependencies.
            recursive: Recurse into subdirectories.

        Returns:
            Dictionary with sync status details.
        """
        logger.info("=== Checking Sync Status ===")

        config = self._remote_resolver.resolve(name=remote, command="status")
        objs = self._collector.collect_status_objects(
            targets=targets, with_deps=with_deps, recursive=recursive
        )
        status = self._comparator.compare(objs=objs, jobs=jobs, remote=remote)

        return {
            "remote": config.name,
            "url": config.url,
            "ok": len(status.ok),
            "new": len(status.new),
            "deleted": len(status.deleted),
            "missing": len(status.missing),
            "synced": status.is_synced,
            "summary": status.summary(),
        }

    def close(self) -> None:
        """Close the pipeline and release resources."""
        self._repo.close()
