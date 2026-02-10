"""Transfer target collection from the DVC repository index.

Scans the repository index to collect hash information from tracked outputs
across the specified revisions, applying target and type filters.

Reference: dvc/repo/fetch.py:L28-97, dvc/repo/index.py:L946-991
"""

import logging
from typing import Any, Optional

from dvc.repo import Repo

logger = logging.getLogger(__name__)


class TargetCollector:
    """Collects DVC-tracked data objects that need to be transferred.

    Scans the repository index across specified revisions to build a manifest
    of data objects (identified by content hashes) that should participate in
    the transfer operation.

    Args:
        repo: An initialized DVC repository instance.
    """

    def __init__(self, repo: Repo) -> None:
        self._repo = repo

    def collect(
        self,
        targets: Optional[list[str]] = None,
        all_branches: bool = False,
        all_tags: bool = False,
        all_commits: bool = False,
        with_deps: bool = False,
        recursive: bool = False,
        glob: bool = False,
        revs: Optional[list[str]] = None,
        workspace: bool = True,
        push: bool = False,
    ) -> dict[str, Any]:
        """Collect data indexes across revisions for transfer.

        Iterates over the specified revisions using the DVC brancher, collecting
        IndexView objects that map tracked outputs to their storage locations.

        Args:
            targets: Specific file/directory paths to sync. Syncs all if None.
            all_branches: Include outputs from all git branches.
            all_tags: Include outputs from all git tags.
            all_commits: Include outputs from all git commits.
            with_deps: Include upstream dependency outputs.
            recursive: Recurse into subdirectories for targets.
            glob: Expand shell glob patterns in targets.
            revs: Specific git revisions to include.
            workspace: Include the current workspace state.
            push: If True, apply push-specific filtering (skip imports).

        Returns:
            Dictionary mapping revision names to their IndexView objects,
            each containing filtered data indexes with storage maps.

        Example:
            >>> collector = TargetCollector(repo)
            >>> indexes = collector.collect(targets=["data/"], recursive=True)
            >>> print(f"Collected {len(indexes)} revision(s)")
        """
        logger.info(
            "Collecting transfer targets (targets=%s, all_branches=%s, "
            "all_tags=%s, all_commits=%s)",
            targets,
            all_branches,
            all_tags,
            all_commits,
        )

        from dvc.repo.fetch import _collect_indexes

        used = _collect_indexes(
            self._repo,
            targets=targets,
            remote=None,
            all_branches=all_branches,
            all_tags=all_tags,
            all_commits=all_commits,
            with_deps=with_deps,
            recursive=recursive,
            revs=revs,
            workspace=workspace,
            push=push,
        )

        total_entries = sum(
            len(list(idx.data_keys())) if hasattr(idx, "data_keys") else 0
            for idx in used.values()
        )
        logger.info(
            "Collected %d index(es) with approximately %d entries",
            len(used),
            total_entries,
        )
        return used

    def collect_status_objects(
        self,
        targets: Optional[list[str]] = None,
        with_deps: bool = False,
        recursive: bool = False,
    ) -> list[Any]:
        """Collect hash info objects for status comparison.

        Gathers HashInfo objects from the repository index for use in
        local-vs-remote status comparisons.

        Args:
            targets: Specific targets to check status for.
            with_deps: Include dependencies.
            recursive: Recurse into subdirectories.

        Returns:
            List of HashInfo objects representing tracked data.
        """
        logger.info("Collecting status objects for comparison")
        index = self._repo.index
        if targets:
            view = index.targets_view(
                targets, with_deps=with_deps, recursive=recursive
            )
        else:
            view = index

        objs = []
        for out in view.outs:
            if out.hash_info:
                objs.append(out.hash_info)
        logger.info("Collected %d hash objects for status", len(objs))
        return objs
