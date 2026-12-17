# ASTRA

- Search by task-specific symbol, route, label or filename with `rg` inside the likely component. Follow a concrete dependency to widen scope. Skip unrelated repository-wide exploration, generated output and vendored code by default.
- Read only applicable instructions and matching files. Reuse existing code, batch related reads, and test only affected behavior. Report substantial scope changes before expanding the task.
- Never modify or disclose .env files, keys or credentials. Preserve identities, persistent data, service hardening, migrations, backups and rollback.
- For normal Android releases use `./tools/build-and-push` on the Mac. Its matching Core deployment is authorized. Tablet installation is manual unless requested. For local build checks use a separate build with `ASTRA_AUTO_DEPLOY_CORE=OFF`.
- Give new features appropriate controls and diagnostics in NEXUS using existing admin authorization. For terminal interface work follow `ui/AGENTS.md`. For release or recovery work follow `deployment/AGENTS.md`.
- Verify affected production behavior after deployment. Report results, failures and blockers briefly.
