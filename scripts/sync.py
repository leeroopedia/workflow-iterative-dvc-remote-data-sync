#!/usr/bin/env python3
"""DVC Remote Data Sync - Main entry point.

Synchronize DVC-tracked data between local cache and remote storage backends.
Supports push (upload), pull (download + checkout), and fetch (download only)
operations with parallel transfer and progress reporting.

Usage:
    python scripts/sync.py pull                          # Pull all tracked data
    python scripts/sync.py push --remote myremote        # Push to specific remote
    python scripts/sync.py fetch --all-branches --jobs 8 # Fetch from all branches
    python scripts/sync.py pull data/train.csv           # Pull specific file
    python scripts/sync.py --help                        # Show all options
"""

import argparse
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.pipeline import RemoteDataSyncPipeline
from src.utils.logging_setup import setup_logging

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser.

    Returns:
        Configured ArgumentParser with subcommands for push/pull/fetch.
    """
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo", default=".", help="Path to the DVC repository (default: current dir)"
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Enable debug logging"
    )
    parser.add_argument(
        "--config", "-c", default=None, help="Path to YAML config file"
    )

    subparsers = parser.add_subparsers(dest="operation", help="Sync operation")

    # Common arguments for all operations
    def add_common_args(subparser: argparse.ArgumentParser) -> None:
        subparser.add_argument("targets", nargs="*", default=None, help="Specific files/directories to sync")
        subparser.add_argument("--remote", "-r", default=None, help="Remote storage name")
        subparser.add_argument("--jobs", "-j", type=int, default=None, help="Number of parallel transfer jobs")
        subparser.add_argument("--all-branches", "-a", action="store_true", help="Include all git branches")
        subparser.add_argument("--all-tags", "-T", action="store_true", help="Include all git tags")
        subparser.add_argument("--all-commits", "-A", action="store_true", help="Include all git commits")
        subparser.add_argument("--with-deps", "-d", action="store_true", help="Include upstream dependencies")
        subparser.add_argument("--recursive", "-R", action="store_true", help="Recurse into subdirectories")
        subparser.add_argument("--run-cache", action="store_true", help="Also transfer pipeline run cache")

    # Push subcommand
    push_parser = subparsers.add_parser("push", help="Upload data to remote storage")
    add_common_args(push_parser)
    push_parser.add_argument("--glob", action="store_true", help="Expand shell glob patterns")

    # Pull subcommand
    pull_parser = subparsers.add_parser("pull", help="Download data and checkout to workspace")
    add_common_args(pull_parser)
    pull_parser.add_argument("--force", "-f", action="store_true", help="Overwrite modified workspace files")
    pull_parser.add_argument("--glob", action="store_true", help="Expand shell glob patterns")
    pull_parser.add_argument("--allow-missing", action="store_true", help="Tolerate missing cache entries")

    # Fetch subcommand
    fetch_parser = subparsers.add_parser("fetch", help="Download data to cache (no checkout)")
    add_common_args(fetch_parser)
    fetch_parser.add_argument("--max-size", type=int, default=None, help="Skip files larger than N bytes")
    fetch_parser.add_argument(
        "--type", dest="types", action="append", choices=["metrics", "plots"],
        help="Filter by output type (can be repeated)",
    )

    # Status subcommand
    status_parser = subparsers.add_parser("status", help="Check sync status")
    status_parser.add_argument("targets", nargs="*", default=None, help="Specific files/directories to check")
    status_parser.add_argument("--remote", "-r", default=None, help="Remote storage name")
    status_parser.add_argument("--jobs", "-j", type=int, default=None, help="Number of parallel jobs")
    status_parser.add_argument("--with-deps", "-d", action="store_true", help="Include upstream dependencies")
    status_parser.add_argument("--recursive", "-R", action="store_true", help="Recurse into subdirectories")

    return parser


def run_push(pipeline: RemoteDataSyncPipeline, args: argparse.Namespace) -> int:
    """Execute push operation."""
    result = pipeline.push(
        targets=args.targets or None,
        jobs=args.jobs,
        remote=args.remote,
        all_branches=args.all_branches,
        all_tags=args.all_tags,
        all_commits=args.all_commits,
        with_deps=args.with_deps,
        recursive=args.recursive,
        run_cache=args.run_cache,
        glob=args.glob,
    )
    print(result.summary())
    return 0 if result.success else 1


def run_pull(pipeline: RemoteDataSyncPipeline, args: argparse.Namespace) -> int:
    """Execute pull operation."""
    result = pipeline.pull(
        targets=args.targets or None,
        jobs=args.jobs,
        remote=args.remote,
        all_branches=args.all_branches,
        all_tags=args.all_tags,
        all_commits=args.all_commits,
        with_deps=args.with_deps,
        force=args.force,
        recursive=args.recursive,
        run_cache=args.run_cache,
        glob=args.glob,
        allow_missing=args.allow_missing,
    )
    stats = result.get("stats", {})
    added = result.get("added", [])
    modified = result.get("modified", [])
    deleted = result.get("deleted", [])

    print(
        f"Pull complete: {stats.get('fetched', 0)} fetched, "
        f"{len(added)} added, {len(modified)} modified, {len(deleted)} deleted"
    )
    return 0


def run_fetch(pipeline: RemoteDataSyncPipeline, args: argparse.Namespace) -> int:
    """Execute fetch operation."""
    result = pipeline.fetch(
        targets=args.targets or None,
        jobs=args.jobs,
        remote=args.remote,
        all_branches=args.all_branches,
        all_tags=args.all_tags,
        all_commits=args.all_commits,
        with_deps=args.with_deps,
        recursive=args.recursive,
        run_cache=args.run_cache,
        max_size=args.max_size,
        types=args.types,
    )
    print(result.summary())
    return 0 if result.success else 1


def run_status(pipeline: RemoteDataSyncPipeline, args: argparse.Namespace) -> int:
    """Execute status check."""
    result = pipeline.status(
        targets=args.targets or None,
        jobs=args.jobs,
        remote=args.remote,
        with_deps=args.with_deps,
        recursive=args.recursive,
    )
    print(f"Remote: {result['remote']} ({result['url']})")
    print(result["summary"])
    if result["synced"]:
        print("Everything is up to date.")
    return 0


def main() -> int:
    """Main entry point for the sync CLI.

    Returns:
        Exit code (0 for success, 1 for failure).
    """
    parser = build_parser()
    args = parser.parse_args()

    if not args.operation:
        parser.print_help()
        return 1

    setup_logging(level="DEBUG" if args.verbose else "INFO")

    logger.info("DVC Remote Data Sync - %s", args.operation)

    pipeline = RemoteDataSyncPipeline(repo_path=args.repo)
    try:
        operations = {
            "push": run_push,
            "pull": run_pull,
            "fetch": run_fetch,
            "status": run_status,
        }
        handler = operations.get(args.operation)
        if handler is None:
            logger.error("Unknown operation: %s", args.operation)
            return 1
        return handler(pipeline, args)
    except Exception as exc:
        logger.error("Operation failed: %s", exc)
        if args.verbose:
            logger.exception("Full traceback:")
        return 1
    finally:
        pipeline.close()


if __name__ == "__main__":
    sys.exit(main())
