# DVC Remote Data Sync

> Synchronize DVC-tracked data between local cache and remote cloud storage with content-addressable transfers.

## Overview

### What is this?

A structured workflow for syncing data files managed by [DVC](https://dvc.org) between your local machine and remote storage backends like Amazon S3, Google Cloud Storage, Azure Blob Storage, SSH servers, and others. It handles uploading, downloading, and status checking using DVC's content-hash comparison protocol so only changed files are transferred.

### Why use this?

When working with large datasets or ML artifacts tracked by DVC, you need a reliable way to share data across machines and team members. Without a sync workflow, you'd manually manage cloud storage uploads, track which files are current, and handle partial transfers yourself. This workflow automates all of that through DVC's built-in transfer engine, which compares hash inventories between local and remote storage to transfer only what's missing.

### When to use this?

- You need to **share tracked data** with team members via a shared remote (push)
- You're **setting up a new workspace** and need to download project data (pull)
- You want to **pre-cache data** locally without modifying your workspace (fetch)
- A **CI/CD pipeline** needs access to DVC-tracked data artifacts
- You're **backing up** data artifacts to cloud storage

**Example use cases:**

- Push newly trained model weights to S3 for team access
- Pull the latest dataset version when cloning a project
- Fetch data from all branches before running cross-branch comparisons
- Check sync status to see what needs uploading before a release

---

## Quick Start

### Prerequisites

- Python 3.10+
- An initialized DVC repository (`dvc init`)
- At least one configured DVC remote (`dvc remote add`)

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-iterative-dvc-remote-data-sync.git
cd workflow-iterative-dvc-remote-data-sync
pip install -r requirements.txt
```

### Basic Usage

```bash
# Pull all tracked data from the default remote
python scripts/sync.py pull

# Push data to a specific remote
python scripts/sync.py push --remote myremote

# Fetch data to cache without workspace checkout
python scripts/sync.py fetch

# Check sync status
python scripts/sync.py status
```

---

## Project Structure

```
workflow-iterative-dvc-remote-data-sync/
├── README.md
├── requirements.txt
├── config/
│   └── default.yaml              # Default workflow configuration
├── src/
│   ├── __init__.py
│   ├── pipeline.py               # Pipeline orchestrator (main workflow)
│   ├── remote/
│   │   ├── __init__.py
│   │   ├── config.py             # Remote storage configuration model
│   │   └── resolver.py           # Remote resolution from DVC config
│   ├── index/
│   │   ├── __init__.py
│   │   ├── collector.py          # Transfer target collection
│   │   └── comparator.py         # Local vs. remote state comparison
│   ├── transfer/
│   │   ├── __init__.py
│   │   ├── executor.py           # Push/pull/fetch execution
│   │   ├── checkout.py           # Cache-to-workspace file restoration
│   │   └── index_updater.py      # Post-transfer index maintenance
│   └── utils/
│       ├── __init__.py
│       ├── config_loader.py      # YAML configuration loader
│       └── logging_setup.py      # Logging configuration
├── scripts/
│   ├── sync.py                   # Main CLI entry point
│   └── check_remote.py           # Remote configuration checker
└── tests/
    ├── __init__.py
    ├── test_remote_config.py     # Remote config and data model tests
    └── test_config_loader.py     # Config loading tests
```

**Why this structure?**

This is organized as a **data sync pipeline** with responsibilities separated by concern:

- **`remote/`** handles storage backend configuration and resolution
- **`index/`** handles target collection and local-vs-remote state comparison
- **`transfer/`** handles the actual data movement and workspace materialization
- **`utils/`** provides shared configuration and logging infrastructure
- **`scripts/`** provides CLI entry points that compose the pipeline

Each directory maps to a distinct phase in the six-step sync workflow, making it straightforward to understand, extend, or debug individual stages.

---

## Configuration

### Config File

The default configuration lives in `config/default.yaml`. Override values via CLI flags or provide a custom config file:

```bash
python scripts/sync.py pull --config config/custom.yaml
```

### Key Parameters

| Parameter | CLI Flag | Description | Default |
|-----------|----------|-------------|---------|
| `remote.name` | `--remote`, `-r` | Remote storage name | Default from `.dvc/config` |
| `remote.jobs` | `--jobs`, `-j` | Parallel transfer threads | Auto (4 x CPU count) |
| `transfer.operation` | subcommand | `push`, `pull`, `fetch`, or `status` | `pull` |
| `transfer.run_cache` | `--run-cache` | Transfer pipeline run cache | `false` |
| `scope.all_branches` | `--all-branches`, `-a` | Include all git branches | `false` |
| `scope.all_tags` | `--all-tags`, `-T` | Include all git tags | `false` |
| `scope.all_commits` | `--all-commits`, `-A` | Include all git commits | `false` |
| `scope.with_deps` | `--with-deps`, `-d` | Include upstream deps | `false` |
| `scope.recursive` | `--recursive`, `-R` | Recurse subdirectories | `false` |
| `pull.force` | `--force`, `-f` | Overwrite modified files | `false` |
| `pull.allow_missing` | `--allow-missing` | Skip missing without error | `false` |
| `fetch.max_size` | `--max-size` | Max file size in bytes | No limit |
| `fetch.types` | `--type` | Filter by `metrics`/`plots` | All types |

---

## Detailed Usage

### Step-by-Step Guide

The workflow follows six steps internally:

1. **Configure Remote Storage** -- Resolves the target remote from DVC's layered config system (system, global, repo, local)
2. **Collect Transfer Targets** -- Scans the repository index across specified revisions to build a transfer manifest
3. **Compare Local and Remote State** -- Compares content-hash inventories to identify missing objects on either side
4. **Execute Transfer** -- Transfers missing objects in parallel using the fsspec filesystem abstraction
5. **Checkout to Workspace** (pull only) -- Restores files from cache using configured link type (reflink/hardlink/symlink/copy)
6. **Update Data Index** -- Drops and rebuilds the persistent data index; updates version metadata for versioned remotes

### Operations

**Push** uploads local cache objects to a remote:

```bash
# Push everything
python scripts/sync.py push

# Push specific targets with 8 parallel jobs
python scripts/sync.py push data/model.pkl data/features/ --jobs 8

# Push including pipeline run cache
python scripts/sync.py push --run-cache
```

**Pull** fetches from remote and checks out to workspace:

```bash
# Pull all tracked data
python scripts/sync.py pull

# Pull with force (overwrite local changes)
python scripts/sync.py pull --force

# Pull tolerating missing entries
python scripts/sync.py pull --allow-missing
```

**Fetch** downloads to cache only (no workspace changes):

```bash
# Fetch all data from all branches
python scripts/sync.py fetch --all-branches

# Fetch only metrics files under 10MB
python scripts/sync.py fetch --type metrics --max-size 10485760
```

**Status** checks synchronization without transferring:

```bash
python scripts/sync.py status
python scripts/sync.py status --remote myremote
```

### Programmatic Usage

```python
from src.pipeline import RemoteDataSyncPipeline

pipeline = RemoteDataSyncPipeline(repo_path="/path/to/repo")

# Push
result = pipeline.push(remote="s3remote", jobs=8)
print(f"Pushed {result.transferred} files")

# Pull
result = pipeline.pull(force=True)
print(f"Added {len(result.get('added', []))} files")

# Status
status = pipeline.status()
print(status["summary"])

pipeline.close()
```

### Checking Remote Configuration

```bash
# Verify the default remote is configured correctly
python scripts/check_remote.py

# Check a specific remote
python scripts/check_remote.py --remote s3prod

# List all configured remotes
python scripts/check_remote.py --list
```

---

## Supported Storage Backends

| Protocol | URL Format | Example |
|----------|------------|---------|
| Amazon S3 | `s3://bucket/path` | `s3://my-data/dvc-cache` |
| Google Cloud Storage | `gs://bucket/path` | `gs://my-project/data` |
| Azure Blob Storage | `azure://container/path` | `azure://mycontainer/dvc` |
| SSH/SFTP | `ssh://user@host/path` | `ssh://user@server/data` |
| HDFS | `hdfs://host/path` | `hdfs://namenode/dvc` |
| HTTP/HTTPS | `https://host/path` | `https://example.com/data` |
| Google Drive | `gdrive://folder-id` | `gdrive://1BxGh...` |
| Local | `/absolute/path` | `/mnt/shared/dvc-cache` |

Install the corresponding DVC plugin for your storage backend (e.g., `dvc[s3]`, `dvc[gs]`, `dvc[azure]`).

---

## Development

### Running Tests

```bash
pytest tests/ -v
```

### Code Style

This project follows standard Python conventions with type hints on all function signatures and Google-style docstrings.

---

## References

- [DVC Documentation](https://dvc.org/doc) -- Official DVC documentation
- [DVC Push Reference](https://dvc.org/doc/command-reference/push) -- `dvc push` command details
- [DVC Pull Reference](https://dvc.org/doc/command-reference/pull) -- `dvc pull` command details
- [DVC Fetch Reference](https://dvc.org/doc/command-reference/fetch) -- `dvc fetch` command details
- [DVC Remote Configuration](https://dvc.org/doc/user-guide/data-management/remote-storage) -- Remote setup guide
- [DVC Source Repository](https://github.com/iterative/dvc) -- Original implementation

---

## License

Apache License 2.0
