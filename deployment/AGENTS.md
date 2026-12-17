# Deployment and recovery

Use the existing checked release procedure in `docs/build-and-push.md`. Preserve maintenance gates, backups and rollback. Routine builds must not install new server services.
After a production repair, assess whether it belongs in `deployment/recovery`. Record detection, diagnostics, permissions, bounded retries and verification. Keep unproven corrections diagnostic-only. Unattended execution requires separate validation and authorization.
