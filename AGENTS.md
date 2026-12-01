# ASTRA build workflow

The user wants each new Android APK build to push the matching ASTRA Core backend
to Ubuntu automatically. Use `./tools/build-and-push` from the Mac terminal for
normal Android builds. The CMake APK hook is enabled by default and deploys to
`dadmin@192.168.68.85` using the existing checked release deployer. See
`docs/build-and-push.md`. Backend deployment through this workflow is authorized;
tablet APK installation remains manual unless the user requests it.

Do not modify or disclose .env files, existing keys or credentials. Preserve Android
package identity, Keystore storage, terminal identity, Ubuntu service hardening,
database migration, backups and rollback. Do not install new server services as part
of routine builds. For isolated local verification use tests or configure a separate
build with ASTRA_AUTO_DEPLOY_CORE=OFF; do not trigger production deployment merely to
check a code change. Report any build/deploy failure clearly.

# Interface direction

The user rejected slogans and inspirational/marketing copy. Use direct functional
labels and status messages. No lines such as “Beyond the ordinary”, “A mind at your
command”, or similar filler. The November 19 reference calls for a compact media-first
command layout (large observation preview, AI/playback beside it, status below),
conversation-first AI, image-first Observatory, and categorized Settings. A palette
change or equal dashboard cards alone does not satisfy this direction. Keep imagery,
telemetry, provider availability and playback claims real.

The user also rejected build 11: reusing flat controls with a new layout was not enough.
The supplied image is retained at docs/design-reference.png (design reference only, never an app backdrop). Use its actual control language: bundled technical typography,
beveled header, rounded layered black frames, lit amber selections, and icon transport
controls. Check real renders against the reference before claiming visual completion.
Do not substitute generated screen art for functioning native controls.

# Recovery Library

After fixing a production defect or outage, evaluate whether the verified fix
belongs in `deployment/recovery`. Record detection, diagnostics, permissions,
bounded retries, and verification. Use diagnostic-only procedures where the
corrective action is unproven. Unattended execution requires separate validation
and authorization.

# NEXUS administration

Every new ASTRA subsystem or feature must expose appropriate administrative
configuration, operational status, and management through NEXUS. Centralize
supported routine controls there. Reuse existing administrator authorization
and narrowly scoped privileged operations.


# DEVELOPMENT EFFICIENCY

The administrator has a limited weekly Codex usage allowance. Minimize unnecessary token consumption and tool execution without compromising production safety.

- Read only files relevant to the requested change.
- Use existing documentation instead of rediscovering architecture.
- Reuse existing components and established implementations.
- Avoid broad repository scans unless necessary.
- Do not repeatedly verify unrelated services.
- Run targeted tests appropriate to the actual changes.
- Avoid redundant builds and deployments.
- Batch related commands and file inspections.
- Do not refactor unrelated code.
- Do not implement unrequested improvements.
- Do not generate lengthy documentation unless requested.
- Keep completion reports concise.
- Preserve existing functionality, security, and persistent data.
- Verify affected production functionality after deployment.
- Stop when the requested task is complete.

If implementation reveals substantial unexpected complexity, report the blocker rather than automatically expanding the scope.
