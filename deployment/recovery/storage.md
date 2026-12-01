# Core release accumulation and disk pressure

Core used 19% of its root filesystem with 41 GiB in deployment releases.
Release counts and the per-release Python environments explained the burst
of growth. Journals and temporary directories were small.

- Diagnose on each host with `df -h /`, `journalctl --disk-usage`, and
  filesystem-local `du -xh -d1` on the relevant ASTRA directories.
  Investigate active logs, caches, or backup staging separately if they grow.
- On Core, run `sudo bash deployment/ubuntu/prune-releases.sh --preview`
  from trusted deployment source. Review each release and verify the active
  pointer and rollback options before approving `--apply`.
- The operation requires root, shares the deployment lock, and makes one
  pass without retries. Abort and investigate if it exceeds 5 minutes.
  It retains five complete releases by default and protects the active
  release. Deployment additionally protects its explicit rollback target.
  Only completed, root-owned timestamped releases qualify. No backups,
  packages, media, databases, models, or other directories are candidates.
- Verify `df -h /`, the current pointer, and local Core readiness at
  `http://127.0.0.1:8765/ready`. Repeat only after new deployments or to
  address a confirmed incident. A healthy deployment runs retention once.
- The independent watchdogs classify root disk pressure at 80/90/95%
  or 10/5/2 GiB available, whichever gives the most severe result.
  Host configuration can override percentages under `storage_thresholds`.
  Hourly samples expire after 168 hours. The watchdog never deletes files.
