# Current source and remaining integration

| Area | Implemented source | Separate evidence/work |
| --- | --- | --- |
| Updater bootstrap | Package/bundle launcher, dedicated Web account, three units, local peer helper, empty-app startup | Install reviewed artifact on a disposable/real host |
| Web first setup | Immediate catalog screen, multiple repository sources, displayed storage root | Browser/access/proxy deployment acceptance |
| Per-app installation | Recipe settings, prebuilt Native/Docker, app-owned new DB initialization, `awaiting_setup` → verification | Real first setup for every app/external connection |
| Updates | Same registry/Jobs, staged code, retained settings/data, declared compatibility/dependencies, switch/health | Real supported next-release acceptance |
| Web/MCP/CLI | Shared typed managed operations and durable status/history; credential-free operator interface | Client reconnect/access operational acceptance |
| Installation-support transfers | Fixed manager-owned root, reserved quotas, chunk/full digests, crash-safe exact retries, readback and explicit release through shared MCP/HTTP/CLI | Publication, deployed service/tool discovery and physical-host transfer acceptance |
| Media directory configuration | Known YuE2 output binding, durable operator choice, runtime/idle checks, retained across updates | Real-host output configuration/publication acceptance |
| Updater self-update | Indexed compatible bundle; independent supervisor replaces Web/manager and preserves control stores | Real systemd acceptance; pinned bootstrap supervisor maintenance |
| Diagnostic logs | Durable app/self effect timelines, typed command failures and recorded layout via scoped read-only MCP; private offline mirrors | Real-host observations/AI-authored recovery procedure and manual recovery when Updater stops |
| Pre-cutover closure | Read-only check and digest-bound terminal receipt for failed Docker updates, plus offline blocked-host command | Publication and real-host recovery acceptance; other recovery remains manual |
| Old versions | Current plus one previous; post-success executable/cache cleanup and explicit previous deletion | Actual host capacity/ownership verification |
| Data changes | Standalone app-owned migration runner; no backup/restore prerequisite | App-specific new schema handlers and matching Owner SDK when needed |
| Releases | Exact candidate builds, portable catalog generator, CI/manual artifacts | Maintainer review/distribution/publication |

No DB/system backup, unmanaged adoption, private CA or per-owner client certificate feature remains. PostgreSQL/external runtimes/models and Server Manager remain independent. Generation Controller is embedded in the Generation package.

Publication and full-host certification are not prerequisites for controlled first-install tests. CI/source evidence must not be called live deployment. The old detailed design documents preserve design history; [running](RUNNING.md), [installation](INSTALL.md), [self-update](SELF_UPDATE.md), exported models and [progress](../PROGRESS.md) define current behavior. The pinned bootstrap supervisor remains separate maintenance, outside app executable cleanup.

