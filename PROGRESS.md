# Generation Files connection — 1.0.21

Issue #64 adds a private Files configuration for Generation MCP 2.7.0 and later.
The managed configuration job retains existing LoRA and media settings and verifies
the runtime environment. Tests use synthetic credentials. Publication, host rollout
and authenticated Files import are separate checks.

# Generation LoRA bindings — 1.0.20

Added opt-in configuration, idle checks, retained signed-client policy, bounded read-only training and dedicated catalog mounts. Covered by synthetic storage, runtime and UI tests. Release and live activation are separate.

# Offline recovery accepts bootstrap configuration — 2026-12-01 / 1.0.19

- Correct the offline pre-cutover command to accept the root-owned, non-writable
  bootstrap setup file, normally 0644 so the dedicated Web account can read it.
  The previous private-file check incorrectly required 0600 before any recovery
  verification. Keep no-follow, root ownership, regular-file, size and write-mode
  checks; private credential files retain their existing checks.
- Add complete offline check coverage for a real 0644 setup file and rejection
  of a writable or symlinked setup. No installed setting, journal format, app
  recovery rule, supervisor or authentication behavior changes.
- Prepare immutable 1.0.19 with predecessors through 1.0.18. Source/CI and
  publication/live recovery remain distinct acceptance evidence.

# Verified pre-cutover closure — 2026-12-01 (Issue #60 / 1.0.18)

- Shared read-only check and digest-bound close for failed managed Docker updates.
  Require complete contiguous bound evidence with no stop/switch/migration intent,
  unchanged succeeded registration, and fresh healthy current-container inspection.
  Recheck under the worker lock and atomically commit `failed_safe` plus a receipt.
- Keep original error/step/failure, immutable requests, staged code, settings and
  application data. No candidate rendering, replay, activation, rollback or cleanup.
  Other blockers, native/install/self-update or unknown evidence remain refused.
- Web exposes separate check/close actions; CLI/MCP/HTTP share the same manager.
  A reviewed offline bundle command requires all three existing services inactive,
  enabling older blocked installations to close before normal self-update.
- Prepare immutable 1.0.18 with predecessors through 1.0.17 and include the offline
  launcher in both indexed bundles. Core, pinned supervisor and journal versions
  remain unchanged. Source/CI and real-host acceptance are separate.

# One verified release publisher — 2026-12-01

- Remove the legacy version-specific publisher, which raced CI for the same tag.
  The CI publisher is the only release writer and remains behind all verification
  jobs. Existing tags are left unchanged; a new release requires a version bump.
  Non-404 release lookup failures still fail the job. The final tag check retains
  its refusal to overwrite a release created during this run.
- Derive 1.0 patch predecessors from the selected release, including 1.0.16 for
  1.0.17. Published 1.0.17 remains immutable at the reviewed merge commit; its
  separate publication succeeded and all verification jobs passed. The duplicate
  CI publisher correctly refused the existing tag.

# Managed Hub catalog activation — 2026-12-01 (Issue #57 / 1.0.17)

- Supports explicit Hub-only `HUB_CATALOG_UPDATES=1/0` on compatible version
  updates through the existing request contract, with the choice bound to its
  durable Job. Fixed private storage and a separate bind retain snapshots across
  later upgrades and disabling; runtime.env, credentials and YAML stay unchanged.
- Validate fixed paths, ownership/modes, mount overlap and actual Docker bindings.
  Fresh authenticated read-only discovery verifies the three Hub catalog tools.
  Preserve failure/unknown blockers and the previous executable; no replay or
  arbitrary settings/mount/shell editor is introduced.
- Prepare immutable 1.0.17 with self-update predecessors through 1.0.16. Core and
  independently pinned supervisor are unchanged. Publication/live acceptance are
  separate from source validation and will be reported from actual receipts.
- Local validation: 349 passed, 183 skipped (root/Docker/PostgreSQL cases
  run in CI), plus lint/format, docs, schema export, sdist and wheel builds.

# Installation-support file transfers — 2026-11-12 (source / 1.0.16 candidate)

- Implements Issue #55: seven shared MCP/HTTP/CLI tools reserve, append, verify,
  inspect, read and explicitly release installation-support uploads. The only
  storage root is `<helper_state_directory>/transfers/`; filenames are metadata,
  never caller-selected paths. Production file operations remain separate.
- Bind UUID/application/name/size/SHA-256 immutably. Persist chunk intent before
  effects, verify an interrupted prefix and resume only its exact pending chunk.
  Verify the whole file before reads; sealed-file fingerprint changes fail.
  Release removes only the known payload/empty UUID directory and keeps a receipt.
- Enforce private directories/files, descriptor-relative no-follow access,
  link/special-file rejection, 128 KiB chunks, 1 GiB/file, 4 GiB and 128 active
  reservations, plus a 256 MiB disk reserve. Existing self-update blockers apply
  to mutations. No execution, extraction, installation/config copy, new auth,
  per-user isolation, auto-expiry or automatic cleanup is introduced.
- Candidate 1.0.16 includes release notes and 1.0.3–1.0.15 self-update predecessors;
  Core/supervisor/bootstrap and v1 journal schemas remain unchanged.
- Local full suite: 334 passed, 176 skipped (root, Docker and PostgreSQL cases
  require the existing CI environments). Transfer/adapter, crash recovery,
  containment, quota and real manager-boundary fixtures are included; the latter
  runs in root CI. Ruff, format, docs, schema export and both package builds pass.
  GitHub CI remains pending. No release publication or live-host changes occurred.

# Security documentation alignment — 2026-10-26

- Correct SECURITY.md to describe the existing ordinary Web/CLI/MCP flow:
  no Updater accounts, login/session, Bearer tokens or persistent integration keys.
  Endpoint reachability grants operations; external connection/proxy/tunnel
  routing owns access. OS peer separation and typed bounded operations remain.
- Document the separate existing private GitHub Release credential path and
  component-specific pinned-supervisor downloader boundary. No accepted policy,
  runtime, API, schema, release or deployment behavior changes.
- Verification: compared README, RUNNING, TRANSPORT and GITHUB_RELEASES with the
  current Web/bootstrap/setup and GitHub downloader source and existing Web path
  tests. Changed root-document local links verified against the repository tree.
  No runtime tests or live infrastructure checks were executed for this
  documentation-only correction.

# Release 1.0.15 preparation — 2026-10-23

- Assign the merged DRM support a new immutable release instead of republishing
  existing v1.0.14. Native bundle CI reads the package version; the self-update
  catalog includes the installed 1.0.14 predecessor along with 1.0.3–1.0.13.
- Add release notes and refresh distribution contracts for 1.0.15. No journal,
  supervisor, application setting or data migration is introduced. Publication
  and real-host self-update remain separate acceptance steps.
- Local distribution/self-update verification: 41 passed; Ruff, documentation
  links, release identity/compatibility and workflow Bash/YAML checks pass.

# DRM render-node access for Kachinco CLI — 2026-10-23 (source only)

- Added optional typed `drm_render_node` to managed Docker profiles. Only one
  root-owned DRM render character device (major 226, matching render minor) can
  be passed read/write to the existing non-root container with its observed
  non-root device group. No privileged mode, arbitrary devices or host chmod.
- Preflight/start validate the actual node; runtime verification rejects device,
  supplementary group, device request or privileged-mode drift. Empty preserves
  CPU deployment and existing profiles/settings retain their defaults.
- Added injected-device and Docker-command tests. Hardware/driver support remains
  application-owned probing and separate physical acceptance. No publication,
  Updater self-update or live device/service change has occurred.
- Local install/managed coverage: 94 passed, 2 integration skips. One offline
  native-venv integration case also fails on unchanged main in this workspace;
  it remains a CI gate. Ruff, formatting and schema export pass. No physical GPU
  device or Docker GPU test was available here.

# Executable cleanup reconciliation (#50) — 2026-10-16

Prepares 1.0.14. Cleanup validates all selected runtimes before deletion, removes
all selected stopped containers before checking images, and retains images used
by current/retained or independently observed containers. Missing targets are
observed, not guessed from failed commands. Explicit cleanup can reconcile an
earlier partial execution; failed/unknown application Jobs still block it.

The cleanup command path no longer creates Installer or reads DB/bootstrap secret
inputs. Active package references (configuration, database, migration, units and
runtime inputs) stay protected. Typed guard/target decisions and effect failures
remain secret-free. Successful cleanup commits app pointers and clears related
successful Jobs' pending flags together without rewriting historical effects.

New fixtures cover shared images, multiple containers, outside references,
partial failures, missing targets, drift before deletion and private-input
preservation. Docker CI adds explicit post-configuration cleanup assertions.
Local verification: 459 tests pass, 7 integration skips and one existing runtime-UID
case cannot execute here (chown UID 10001 returns EINVAL); it remains enforced
without relaxation in root CI. Ruff, format, docs links, schema export and
sdist-to-wheel build pass. CI, publication and real-host cleanup remain pending.

# Updater 1.0.13 published and managed rollout — 2026-10-14

- [PR #48](https://github.com/flamoris-jp/flamoris-updater/pull/48) merged at
  `dd4ddfd5f7418ad3831df50bdde98131531bba0b`, closing Issues #36 and #37.
- [Merged-source CI](https://github.com/flamoris-jp/flamoris-updater/actions/runs/38420316557)
  passed all nine verification jobs and immutable publication. The earlier
  [reviewed-head CI](https://github.com/flamoris-jp/flamoris-updater/actions/runs/38418146047)
  also passed all nine jobs, including protected operator fixtures in root CI.
- [v1.0.13](https://github.com/flamoris-jp/flamoris-updater/releases/tag/v1.0.13)
  is published at the accepted merge, with both native CPU bundles and explicit
  1.0.3–1.0.12 self-update predecessors. Release metadata reports catalog digest
  `sha256:1893242e8c66504148b961e2fdea3f4c8373dc8f40a77815af93b1fb0ee5a9a8`.
- Two managed Linux/amd64 instances self-updated from 1.0.12 to 1.0.13 through
  their existing supervisors. Both durable Jobs succeeded at `verified`; the
  recorded runtime matches the published amd64 artifact digest. Old 1.0.12
  runtime records remain retained. Bootstrap/supervisor were not replaced.
- Existing application installation records, all previously registered catalogs
  and previous Job IDs were checked before/after and remain preserved. The
  official latest catalog was added to each instance for future checks. Server
  Manager returned healthy without warnings after both updates.
- Shipped UI browser fixtures passed in CI. This confirms managed runtime
  deployment, not a production browser walkthrough of catalog discovery/search.
  Host placement and exact Job IDs remain private operational information.

# Compact operator catalogs and Job Search — 2026-10-13

Implements [#36](https://github.com/flamoris-jp/flamoris-updater/issues/36) and
[#37](https://github.com/flamoris-jp/flamoris-updater/issues/37) for 1.0.13:
collapsed catalog management, descending compatible release selection,
server-served per-tab insertion boundaries, and a separate read-only paged
application/creation-period search with durable Job/effect details. Old active
self-update Jobs remain blockers. Local SQLite indexes preserve v1 journal and
supervisor compatibility; no existing Job or immutable recipe is rewritten.

Management opening/reload/manual refresh checks recorded installed origins and
the official Updater source once, with source deduplication, durable failure/
last-success display, saved snapshots, exact-URL removal suppression and manual
registration for unknown origins. Normal progress polling does not fetch remote
catalogs. Settings drafts and explicit operation/replay boundaries remain.

Local verification: 449 Python tests passed; 7 existing integration skips and
one existing runtime-UID test cannot execute because this container rejects
chown to UID 10001 (EINVAL). Its full test remains in root CI, without relaxation.
The relevant 116 tests passed. Browser fixtures pass management/search flows,
30 collapsed sources/removal, latest release default, view reload boundaries,
old active/failed jobs, filtered paging/details/invalid periods, HTTP/JSON
reconnection, no lost-response replay and desktop/mobile overflow checks.
Local browser uses Chromium 134; CI uses its pinned Chromium fixture. Ruff,
format, JS syntax and docs links pass. Updater/Core wheel and sdist builds and schema export passed. The first CI
run exposed new Manager fixtures being executed as the ordinary runner user;
these tests now run in the existing root CI job without weakening protected
path checks. Final GitHub CI is being checked. This source checkpoint is not release publication or live rollout.

The same continuation fixes the missing Studio update migration dispatch. Studio retains schema ownership; Updater invokes its declared image command with verified existing private migration settings. Migration/unknown outcomes remain recorded and block replay.

# Shared reference input binding — 2026-10-13

Prepares Updater 1.0.12 for the production reference-image slice. Extends the existing managed configuration Job with a fixed ComfyUI input binding, runtime access and actual Docker mount/environment verification, preservation across compatible updates, and a dedicated Web field. Existing media, models and runtime.env remain unchanged. Source CI and live acceptance remain pending.

# Updater 1.0.11 published and operator acceptance — 2026-10-13

- [PR #45](https://github.com/flamoris-jp/flamoris-updater/pull/45) merged at
  `d85edef72b6e93633d8312bd4b185234d1fad15a`.
  [v1.0.11](https://github.com/flamoris-jp/flamoris-updater/releases/tag/v1.0.11)
  publishes both CPU bundles and explicit 1.0.3–1.0.10 self-update predecessors.
- The accepted source [CI](https://github.com/flamoris-jp/flamoris-updater/actions/runs/38266910609)
  passed all nine jobs: root/ordinary tests, operator UI, native bundles and four
  Docker architecture/store combinations. Real disposable Docker fixtures install
  published Generation 1.0.2, upgrade to 1.0.4, configure/disable output, verify
  runtime UID writes and SGID, and preserve private settings/existing media.
- An operator deployment verified Web/Manager self-update to 1.0.11, then saved
  an existing media root through the Generation Web card. The configuration Job
  succeeded at verify_running; Server Manager confirmed the replacement container
  running and the previous one stopped.
- A real five-second YuE2 test completed and reported publication written for
  WAV, ABC and replay JSON. Separate private archives were materialized; Controller
  returned to idle. This does not claim new Studio browser generation or an
  operator file-browser/listening check of that new bundle.
- Deployment paths, exact Jobs and permissions remain in private operations
  documentation. No models, media, native runtimes or private Job/Workflow state
  were relocated or manually cleaned. The records below are earlier checkpoints.

# Operator media directory configuration — 2026-10-12

Updater 1.0.11 source adds a bounded YuE2 output directory choice for already
managed Generation/Controller 1.0.1+ deployments. Web, MCP and CLI share durable
configuration Jobs; actual runtime directory access and authenticated idle
status are checked, private settings/data stay untouched, and compatible updates
retain the recorded choice. Root tests cover configure/restart/update/disable,
recovery, path isolation and permissions. CI, release publication and real-host
configuration acceptance are pending; source does not claim them complete.

# Managed component update correction — 2026-10-12

Updater 1.0.10 separates candidate embedded component versions from retained Docker runtime bindings. Required by the authorized Generation update: 1.0.9 rejects a compatible Controller version change as invalid_profile. Three regression cases cover legacy/declared component metadata and continued mount protection. Immutable release and self-update compatibility are prepared; CI/publication/live rollout remain pending.

# Updater 1.0.9 published — 2026-10-12

- [PR #42](https://github.com/flamoris-jp/flamoris-updater/pull/42) merged at `fe5ef0b7e447ab82689cfa32d06350964fc17cff`; Issue #41 is closed.
- [v1.0.9](https://github.com/flamoris-jp/flamoris-updater/releases/tag/v1.0.9) is published with both native CPU bundles, SDK/source/schema assets and the self-update catalog. Explicit predecessors are 1.0.3 through 1.0.8.
- Reviewed PR CI and merged-source CI each passed all nine jobs: PostgreSQL initial installation, both native bundles, all four Docker store/platform combinations, package/schema/documentation checks and operator UI fixtures. Publication passed both architecture builds and exact-byte assembly.
- Published tag matches the accepted merge. Catalog/distribution bytes and all 14 published checksums match GitHub Release asset digests. Catalog SHA-256 is `592a5dc14731c6a3d47d2acb2bcf3303f821cdbe720680d395005fdceb51762d`.
- Docker profiles now declare exact embedded components; legacy Generation catalogs retain Controller 1.0.0 checks. The new Generation consumer was checked in its own distribution CI; its separate reference-feature PR is not merged by this Updater release.
- Current main installation/self-update examples now select 1.0.9, while the installed 1.0.8 launcher example remains valid. The immutable Release attachment retains its earlier pinned 1.0.8 installation example; the current guide explains how to select 1.0.9.
- No real-host rollout, setting/journal change, provider call or GPU transition occurred. Deferred catalog/history/help UI issues are not included. Earlier checkpoints below remain historical records.

# Embedded component release verification (2026-10-12)

- Source prepares Updater 1.0.9 for Generation 1.0.3 with Controller 1.0.1.
- Docker install profiles may declare bounded `components` versions; the inspected image label must match exactly. Application repositories own this contract.
- Legacy Generation profiles without a declaration still require Controller 1.0.0. Artifact digests, runtime image IDs, release/title, platform and volume checks remain required.
- Unit/CI verification is separate from publication and real-host installation. No deferred UI/catalog/history work is included.

## 2026-10-12 — Application input and post-install guides

The six runnable app repositories now receive FIRST_SETUP guides based on their
current release/install-recipe.json definitions: input purpose, value source,
defaults versus generated secrets, paired tokens, app-owned post-install tasks
and completion checks. APPLICATION_SETUP links the six owner guides and explains
DB administration, local secret retrieval and URL/model identities. README links
that entry point. This is documentation; neither published recipes nor deployed
settings are rewritten.

[Issue #39](https://github.com/flamoris-jp/flamoris-updater/issues/39) tracks
field-help/catalog metadata and post-install UI guidance. Current UI still shows
labels plus the existing generate hint. No provider, DB, service or GPU operation
is executed by this documentation work.

Validation: every declared recipe setting has a guide row; keys/defaults and
generation flags checked against current app-owned recipes and Updater source;
relative destinations checked against current repository trees.

## 2026-10-12 — AI-readable installation and self-update guides

Documentation now separates first bootstrap from managed Updater self-update.
DISTRIBUTION uses published 1.0.8 as a pinned example with CPU selection,
download/checksum, protected extraction, bootstrap, catalog registration and
completion checks. SELF_UPDATE describes current Web/CLI catalog refresh,
compatibility, request/Job identity, reconnection and retained original supervisor.
README, documentation index, RUNNING and agent handoff link those entry points.
This is documentation only; no runtime, Release asset, immutable catalog, service,
configuration, provider or deployed version is changed.

Catalog automation is registered in [Issue #37](https://github.com/flamoris-jp/flamoris-updater/issues/37).
Current 1.0.8 initially displays saved catalog information; the refresh button
fetches registered URLs. Automatic source population and opening/reload checks
remain unimplemented, alongside job-history UI #36 and GitHub access UI #32.

Validation covers local Markdown destinations, Bash syntax and documented CLI/tool
names against current source. Release names and checksums were inspected through
the connected GitHub integration; commands were not run on a production host.

## 2026-10-11 — Fresh installation and first accepted managed app update

The operator reported Updater 1.0.8 accepted on both selected hosts and completed
the new app installations/initial setup after the authorized reset. This is
separate from the publication-only checkpoints below.

Studio independently published 1.0.3 in
[#76](https://github.com/flamoris-jp/flamoris-studio/pull/76), declaring compatibility
only from 1.0.2 without schema/migration changes. Its ordinary Updater tool API
update progressed accepted → intent → succeeded and reported release 1.0.3,
environment preserved, no update-time inference and no GPU transition.
The existing update path retained settings/data and the stopped previous executable;
no Updater implementation or immutable initial-install catalog was changed.

After that update, the operator separately confirmed Studio Assistant conversation,
model switching and conversation continuation. These user-level outcomes belong
to [Studio's acceptance](https://github.com/flamoris-jp/flamoris-studio/blob/main/docs/REAL_MACHINE_ACCEPTANCE.md)
and [AI PROGRESS §4.21](https://github.com/flamoris-jp/flamoris-ai/blob/main/PROGRESS.md),
not to installer liveness. Studio Controller generation and remaining account/client
checks stay open. No other app's upgrade compatibility, automatic rollback or
end-to-end provider result is inferred from this update.

## 2026-10-11 — Operator feedback / 1.0.8 published

PR #33 merged at 230a0d90a229d17eca10f92bf0c2d278cd7ee4db. Final-head CI
38109294145 and merged-source CI 38109376712 each passed all nine jobs, including
Chromium operator feedback/reconnection/lost-response/desktop/mobile regression
tests, both CPU Native bundles, disposable PostgreSQL initialization and the
Docker 29 classic/containerd acceptance matrix. Publication 38109376676 passed
both architecture builds and published immutable v1.0.8 with 15 uploaded assets.
Catalog asset SHA-256: 8117159d9b1423f37d64ecd2e05c5745b483ecdf62e0869b2282cad6a46b1208.
Live 1.0.8 rollout remains separate. The checkpoint below describes preparation.

Source adds a sticky header using actual hostname/version from `/health`, bounded
per-host browser colour choices, catalog-switch guidance and recorded runtime
placement. Setup operations show pending/completed/failed feedback with spaced
buttons; generated settings explain empty-input generation without modifying
published application catalogs. Non-JSON API responses are handled without
echoing their bodies. Successful polling clears connection failures only;
operation failures remain dismissible and no mutation is replayed. A changed
runtime version reloads the page to fetch current assets.

GitHub connection UI is deferred in Issue #32. Log-directory changes, user
authentication, backup and app-owned migrations are outside this correction.
Local validation: **377 passed, 7 skipped**, Ruff check/format, documentation
links, JavaScript syntax and 1.0.8 wheel build passed. Environment-gated skips
require disposable Docker/PostgreSQL/sockets. Chromium regression coverage is
added to CI; the local environment cannot download its browser binary. CI and
immutable 1.0.8 publication are pending at this checkpoint; no live 1.0.8 rollout
or provider/GPU execution is claimed.

Previous 1.0.7 status: PR #31 merged and both-CPU/native/Docker image-store CI
and immutable release publication succeeded. A controlled physical-host recovery
preserved the failed installation/settings, reached awaiting_setup, then passed
Generation MCP 1.0.2 running/health and initial_setup_verified. The physical host
also switched Web/manager to the published 1.0.7 bundle. This confirms startup,
not inference or external runtime/provider readiness. The checkpoint below
records the earlier pre-release state.

## 2026-10-11 — Docker image-store correction

A physical-host install completed Docker load, then failed inspection because
the catalog config digest differs from containerd's visible runtime ID. A
read-only export confirmed the exact catalog config SHA-256 and Linux/amd64.

1.0.7 source verifies config content before recording the runtime ID, persists
that binding through setup/layout/update, and retains artifact/CPU/labels and
components checks. Stage-only offline recovery reuses verified inputs and
preserves the failed Job. It refuses changed configuration/artifacts/settings,
databases, later steps and existing target containers. No physical-host settings,
Docker backend or journals were changed by this correction.

Local pre-release suite: **373 passed, 7 skipped**; skips need disposable
PostgreSQL, Docker or named sockets. Published Generation 1.0.2 acceptance on
Docker 29 classic/containerd and amd64/arm64 is added to CI. CI, publication and
physical-host recovery/start are pending here. See
[Docker identity and recovery](docs/DOCKER_IMAGE_STORE.md).

## 2026-10-11 — Corrected initial-install releases and 1.0.3 handoff

Updater 1.0.6 is published after PR #28, successful source/native CI and immutable publication (merge 83deb4d8687482d4c083ae8f0521c11ddd5eadfd). It permits empty optional Studio tokens and authorizes self-update from 1.0.3/1.0.4/1.0.5. Public app repositories now publish Agent, Generation, Intelligence, Hub and Studio 1.0.2; GPU Node Manager publishes 1.2.2. Their own amd64/arm64 workflows load/install the real artifact, start it and pass Updater health/running verification on disposable runners. Database-backed apps use disposable PostgreSQL and their existing app-owned initialization. No independent Updater DB migration is added; next-version app compatibility remains deferred.

The new metadata-only snapshot catalogs/flamoris-install-20261011.json preserves all twelve exact public app recipes and both Updater recipes from independently published catalogs. SHA-256: cf486a0b95a817be4f140782a452da63c6ecafb5c829d5ae33af3c6cbb1189ff. Public catalog bytes agree with SHA256SUMS; all published asset names/digests and catalog download bindings agree with GitHub Release metadata. The previous snapshot is unchanged. The one-time already-configured 1.0.3 maintenance script is pinned to the new bytes and selects 1.0.6 directly. Settings, original supervisor and history remain preserved. Catalog handoff tests/current and original 1.0.3 parsing are checked separately from real-host update.

Private overlays keep their own repository, profile data and release acceptance. No production host, service, database, runtime/model, GitHub login or legacy installation was changed. Installer CI verifies executable startup/liveness, not provider inference, user/personality setup or GPU/model readiness.

## 2026-10-11 — Initial installation correction / 1.0.6

Optional non-generated typed settings accept empty values; supplied values retain format validation. This fixes Studio installation with unused Generation/Agent tokens. Required/generated setting handling and app-owned database initialization are unchanged. Regression coverage uses both omitted and explicit-empty tokens and rejects malformed supplied values. Patch distribution authorizes 1.0.3, 1.0.4 and 1.0.5 self-update. Local/CI/publication and live acceptance are recorded separately; verification and publication are pending at this checkpoint.

## 2026-10-11 — Private repository Release downloads / 1.0.5

Implemented the requested private GitHub Release catalog/payload path using existing operator credentials (GH_TOKEN, GITHUB_TOKEN or fixed GitHub CLI token lookup). A root service can select an existing normal user's login with FLAMORIS_GITHUB_USER; the fixed CLI command runs as that account. No Updater login, token UI, credential database, credential copy, public mirror or cross-repository payload collection is added.

Only an initial GitHub browser-download 404 enters the API path. Release metadata and paginated asset lookup stay on constructed exact api.github.com endpoints; metadata redirects are refused. Binary API responses can stream or redirect to the existing exact asset CDN with Authorization/Cookies removed. Byte limits, closed responses, SHA-256 verification and immutable recipes are preserved. Signed/coordinator/registry fetches retain their original strict path. Public sources need no GitHub credentials or CLI.

Local validation: **357 passed, 7 skipped** (Docker/PostgreSQL environment gates), Ruff check/format, schema export, documentation links and wheel build. Tests cover private catalog registration/refresh, app payload integrity/tampering, direct API streaming/CDN transfer, invalid responses, pagination/byte bounds, credential isolation, existing normal-user CLI lookup and unchanged public/self-update behavior. CI also exercises the real authenticated GitHub Release API against an immutable public fixture; that is not a claim of private-repository permissions on a deployment host.

Version 1.0.5 prepares native amd64/arm64 distributions and an Updater-only catalog with explicit 1.0.3/1.0.4 predecessors. PR #26 passed all CI jobs in run 38096570146 and was merged at f0f50e581afad4414d48029dceb454d10e166ea4. Main CI 38096652034 and immutable publication 38096652053 succeeded. Release v1.0.5 is published with all 15 asset states/digests verified against SHA256SUMS; public catalog/distribution bytes agree with their checksums. The typed catalog contains exactly both Updater platforms, authorizes 1.0.3/1.0.4 while distribution metadata binds the merge revision. Catalog digest: sha256:5d399329f588332b17682035845fd2311bce18f57c58e25ab1ce6c4efcb8ebc2. No actual host, service, GitHub login, runtime/model or installation has been changed. LIME's existing private Release remains owned by its own repository; host GitHub access and LIME's external runtime/identity prerequisites remain deployment acceptance.

## 2026-10-11 — Already configured 1.0.3 catalog handoff

- Corrected the earlier screen-registration instructions: published 1.0.3 permits only first catalog configuration. Added a one-time root operator script using the installed original packages and the exact public snapshot digest; after catalog handoff, the existing supervisor self-update path selects 1.0.4.
- The isolated regression checks cover preserved installation/settings/history, read-only preflight, unfinished Job rejection and atomic immutable-binding conflict rejection. No live services, control stores or app installations were changed.

# Published repository catalogs — 2026-10-11

Updater 1.0.4 and its explicit 1.0.3 self-update catalog are published after PR #23 and successful CI/publication. Each application repository now owns its builds, Release assets and complete installation recipe: Agent, Generation, Intelligence, Hub and Studio 1.0.1; GPU Node Manager Native 1.2.1. Controller publishes its 1.0.0 library separately; it remains embedded in the single Generation MCP process. All owning repository PRs, normal CI and per-platform packaging/profile verification passed; all publication jobs succeeded.

A dated initial-install reference catalog combines metadata only, preserving the exact app-owned release URLs/bindings. Independent repository latest-catalog URLs are documented for future release checking. Public catalog downloads, payload SHA-256 agreement and bounded primary-payload transfers are recorded in catalogs/verification-20261011.json. No live install/update, domain initialization, data/credential/runtime mutation or provider invocation is performed. Actual 1.0.3-to-1.0.4 cutover and app operation remain next-stage acceptance.

---

# Release/catalog preparation (2026-10-11)

The operator requested catalog preparation and then explicitly requested each application repository's own distribution preparation. Updater 1.0.4 packages the merged simplified flow. Its own publisher generates a typed `catalog.json` from both verified native bundle summaries, referencing immutable files in this repository's Release and authorizing 1.0.3 as predecessor. The catalog is checksummed with the other Updater assets. No app builds or payload copies are added here.

Application repository inspection found no published Releases in the seven application repositories at this checkpoint. Existing centrally hosted initial-app artifacts are historical and do not satisfy the new repository-owned distribution requirement. Controller is a library hosted by Generation MCP, not an additional service. Per-repository preparation is in progress; no host install/update is performed.

Local validation: 311 passed, 7 environment-gated integration tests skipped; distribution/catalog, managed install and self-update tests pass. Ruff and documentation links pass. CI/publication evidence is pending. Actual 1.0.3-to-1.0.4 host cutover remains pending.

---

# Current change: independent repository updates (2026-10-11)

Explicit user direction replaces the earlier distribution and authentication decisions. Application repositories own their source/build/release/payloads; Updater presents them together without collecting assets. Removed the cross-repository candidate builder, all-app/two-platform assembly workflow/packager and user authentication store/routes/UI/dependency/commands. Previous preparation below is historical, not current authorization or product behavior.

The screen opens immediately. Web/CLI/MCP share credential-free typed operations. Multiple catalog URLs keep independent checked snapshots; adding/removing a source does not require other repositories online. Refresh failures retain that source's previous snapshot while other sources continue. Release conflicts and changed immutable bindings are rejected. Catalog registration downloads no app payload. Removing a catalog preserves apps/settings/data/history.

Managed records and former single-source catalogs remain readable. Native recipes can declare their own package launcher/distribution; no private deployment names enter public defaults. Settings/data retention, staged versions, stop/switch/start verification, local OS-peer checks and durable failure outcomes remain.

Validation: **309 passed, 7 skipped** (real Docker/PostgreSQL integration fixtures are environment-gated); lint/format, JavaScript syntax, schema export and documentation links pass. The wheel builds, and the indexed Linux amd64 bundle validates all entrypoints/imports and its exact content index after root execution. No arm64 or real-host rollout is claimed. Release publication, per-application repository catalog publication and actual-host rollout have not been performed. Public v1.0.3 artifacts are unchanged. Authentication-dependent advanced Web APIs/CLI account commands are intentionally removed; internal Core/Owner migration contracts remain separate.

---

# Progress

Updated: 2026-10-10 (JST).

## Privileged native-launcher correction / 1.0.3 preparation

Updater 1.0.2 was successfully published from source
`0edb7bb431b162b71a1235e5f6544109f1a41de9`; all 14 published asset digests,
metadata and checksums agreed. No host was upgraded. During authorized maintenance
preparation, review found that root can bypass mode 0555 and Python imports may
write unindexed bytecode into the sealed bundle. The previous bundle verifier
checked before entrypoint execution but omitted a final index check.

Current source disables bytecode generation in every generated launcher before
bundle imports and verifies the exact index again after all entrypoints and the
identity probe. Native CI/publication now exercise actual bundle execution as
both an ordinary user and root on amd64/arm64. Version 1.0.3 packages this fix
and the public redirect correction; published 1.0.1/1.0.2 assets are immutable.
Local/CI evidence is recorded in the correction PR. Publication and live acceptance
remain separate; existing pinned-supervisor maintenance and application/Web setup
are still pending. No journal/config/database schema change is introduced.

## Updater 1.0.2 publication and maintenance preparation

The operator explicitly authorized publishing the corrected distribution and
updating the existing installations on 2026-10-10. Version 1.0.2 includes the
merged public-release redirect correction and catalog assembly support. The
version-scoped publication workflow builds/verifies both native platforms,
assembles exact-byte metadata/checksums and refuses an existing v1.0.2 tag before
publishing. Core SDK remains 1.0.0; no journal/config/database schema changes.

This checkpoint prepares the release; publication success and live three-service
maintenance are not yet accepted. Local/CI evidence is recorded in the release
PR. Existing 1.0.1 assets are immutable. The pinned supervisor requires explicit
administrator maintenance with Job/journal/binding inspection; ordinary self
update alone cannot replace it. Application publication and Web setup remain
separate integration work.

## Public release redirect correction

The operator authorized correcting Updater's download limitation rather than
requiring a deployment-specific mirror. Current source shares one checked
streaming fetcher across first/refresh catalog retrieval, managed app payloads
and the independent supervisor's native-bundle download. Public mode permits
at most five same-origin HTTPS redirects and an exact GitHub Release download
URL-to-`release-assets.githubusercontent.com` exception. Every hop is checked
before sending; no HTTP downgrade, URL credentials, fragments, traversal,
unrelated host, ambient authentication or cookie forwarding is allowed.
Final size limits, SHA-256/index checks, sealed content and immutable recipe
identity bindings remain enforced. The advanced signed/coordinator/registry
path still opts into no redirects by default.

Local verification: **323 passed, 7 skipped**; Ruff lint/format, workflow YAML
and documentation links pass. Latest CI is recorded in the preparing PR.
CI additionally downloads the immutable published v1.0.1 SHA256SUMS asset using
the corrected fetcher/system trust and compares its GitHub-reported SHA-256.
Tests cover real HTTPX
redirect chains, inherited authentication/cookies, URL/host/port rejection,
request-count and byte budgets, sanitized transport failures, catalog/app digest
acceptance and supervised update staging/faults. Existing self-update fixtures
now acquire their indexed bundle through a GitHub/CDN redirect. Test systemd
effects remain isolated; the CI download does not certify deployment on a real
host or application publication.

The already-published 1.0.1 artifacts are unchanged and do not contain this fix.
A corrected distribution and explicit administrator maintenance of the pinned
supervisor as well as Web/manager remain necessary. Ordinary self-update does
not replace that supervisor. No real host, service binding, journal or credential
is changed by this source work. Application builds/publication and Web first
setup remain pending; direct hosting is no longer a product requirement for the
corrected download path. The mirror proposal at the earlier checkpoint below
was a workaround for the published package, not the accepted product direction.

## Initial application catalog distribution preparation

The operator authorized preparation of application payloads and the catalog
needed for first Web setup. The existing candidate workflow built individual
artifacts but had no complete catalog assembly. Its read-only manual workflow
now collects all six applications on both native platforms and assembles a flat
distribution against a maintainer-supplied direct HTTPS directory.

The packager binds reviewed initial commits/versions, validates all input bytes,
refuses incomplete/duplicate identities, symlinks and unlisted files, preserves
package keys, assigns unique public filenames and emits a schema/budget-checked
catalog, source/asset mapping and SHA-256 sums. Existing outputs cannot be
replaced. The installed 1.0.1 managed downloader does not follow redirects, so
GitHub Release attachment URLs are unsuitable without a separate direct HTTPS
hosting step. No runtime source, version, app settings, database or service is
changed by this preparation.

Local verification: **285 passed, 7 skipped**; Ruff lint/format, workflow YAML
and documentation links pass. The new tests exercise
the assembled catalog through the existing manager and download every fixture
payload with its declared digest, plus incomplete/tampered/unsafe inputs. They
run Manager integration in the existing root-owned CI job while pure assembly
checks also run unprivileged. The initial CI attempt identified this test-placement
correction; the latest head's CI is recorded in the PR. The tests
do not substitute for the manual twelve-candidate build, publication, HTTPS
hosting verification, Web administrator setup or real application installation.
Those acceptance stages remain pending.

## v1.0.1 public base-path support

The operator authorized public subpath support and a patch distribution. An
explicit validated `base_path` covers bootstrap/setup, static assets, browser API,
CLI, MCP, self-update health verification and deployment evidence. Origin checks
still use a pure origin; loopback listeners, bearer/session/CSRF checks and the
pinned supervisor boundary remain intact. Existing root configurations default
to an empty path. External nginx/TLS/relay provisioning remains separate.

Local verification: **265 passed, 7 skipped**; Ruff lint/format, documentation
links, JavaScript syntax, workflow YAML/Bash syntax and whitespace checks pass.
Root and prefixed routes cover browser setup/login, static assets, MCP bearer
authorization and supervised self-update success/fault cases. Self-update
fixtures use the actually installed initial package version rather than assuming
1.0.0, so an editable 1.0.1 install exercises compatibility admission correctly.

Updater is 1.0.1; the independently versioned Core SDK remains 1.0.0. The scoped
publication workflow builds both native platforms, tests them and verifies the
14-asset distribution. Publication and real-host acceptance are pending at this
source checkpoint; final evidence belongs to CI and GitHub release metadata.

## v1.0.0 distribution preparation

The user authorized Updater v1.0 and distribution creation. Package version remains
1.0.0, with release tag v1.0.0. The merged main source is verified in CI run
38018447434. Release preparation updates stale notes/security wording to the
current simple-bootstrap, self-update and diagnostic contracts and adds the
version-scoped publication workflow. No product behavior or app feature is added.

The workflow builds/exercises indexed native bundles on amd64/arm64, includes
Updater/Core wheel/source and schemas, statically verifies both archives again,
and creates exact source metadata, installation instructions and SHA-256 sums.
Only its trusted main publication job receives contents-write authority; a
failed upload is not permission to replace a published release asset. The existing
protected advanced signing workflow remains separate. Initial distribution uses
GitHub HTTPS and checksums, not a synthetic signing identity or signed catalog.

Local verification: **234 passed, 7 skipped**; Ruff lint/format, documentation
links, workflow YAML and shell syntax, and whitespace checks pass. Distribution
tests reject digest/version/platform mismatches, missing or unexpected assets,
and replacement of an already assembled output. Publication is still pending
at this source checkpoint; GitHub CI/release metadata provide its final evidence.

This release contains Updater only. Application artifacts and their direct HTTPS
catalog, external infrastructure provisioning and real-host installation remain
separate work. Latest build/publication evidence is recorded in the release/PR.

## PR #11 merged; PR #14 reconciled with main

PR #11 was squash-merged into main at
`c21ef02794ab8c3917a20539e4cf253e1d936136`. Its complete Git tree is identical
to the reviewed PR #11 head `1b12c503630eff29fa394674967578d709c1ce3f`
(`6d4e1247456d77cc5fb94d08f287e5531a07b06f`). The subsequent PR #14 conflict
was caused by changed ancestry, not different installation source contents.

PR #14 now targets main and incorporates that main commit with a merge commit,
preserving the already validated self-update, continuing MCP credentials and
diagnostic/layout source. No application code, configuration or test behavior is
changed by this reconciliation. Documentation links are checked locally; latest
CI and mergeability evidence are recorded in PR #14. PR #14 remains reviewable;
no release publication or real-host changes are performed.

## AI-readable diagnostics — implemented and locally verified

The user's additional authorization covers structured evidence for AI recovery
procedure preparation and installation documentation, plus an explicit manual
recovery guide when Updater is stopped. PR #14 now includes ordinary app and
self-update timelines, bounded exit/errno/SQLSTATE/fixed-hint failure records and
read-only application-scoped MCP log/layout tools. No automatic recovery, external
installation, new DB migration, release publication or real-host change is added.

Intent is durably committed and privately exported before effects. Current,
candidate and previous layout distinguish recorded bindings from live state;
Server Manager remains the current infrastructure observation authority. Offline
JSONL/layout mirrors support manual inspection during Updater downtime. Existing
records tables are reused without a DB schema upgrade. See
[diagnostics and manual recovery](docs/DIAGNOSTICS.md).

Local suite: **227 passed, 7 skipped**. Ruff/format, JavaScript syntax, doc links,
strict schema export, Updater wheel/sdist and the actual amd64 indexed bundle
with all installed entrypoints pass. Tests cover durable pagination/export,
secret exclusion, bounded diagnostic classification, logging-write/quota failure
before effects, install/setup/update interruption and app-scoped read-only MCP.
Self-update still passes both actual read-only SQLite probes. The latest GitHub
CI result is recorded in [PR #14](https://github.com/flamoris-jp/flamoris-updater/pull/14).
The earlier logging investigation below is historical and superseded by this
authorized implementation; its missing features are no longer the source status.

## Previous checkpoint: self-update and MCP continuity — source verified

Implemented on the direct-install source (PR #11) in
[PR #14](https://github.com/flamoris-jp/flamoris-updater/pull/14), targeting that
feature branch so the two authorized additions can be reviewed independently.
Authorized scope is Web/root-manager self-update and persistent MCP credentials,
plus investigation of existing logs. No external software installation, failure
recovery, DB/journal migration, ordinary app log feature, release or live change.

- New bootstrap installs an independently pinned root supervisor alongside Web
  and manager. Indexed compatible self releases are immutable catalog bindings.
  It stages/verifies code, stops those two services, runs actual candidate probes
  of both existing journals read-only, checks bootstrap config/unit bindings,
  switches/starts, and verifies both live versions/runtime paths. Existing config,
  credentials and history remain in place. The original supervisor installation
  stays pinned; staged self bundles are retained, not automatically cleaned.
- Web can issue/read metadata/rotate/revoke read-only or read/execute integration
  keys. Secrets appear once and are hashed at rest; service principals cannot
  issue credentials or grants. Owner changes/disablement invalidate keys. Existing
  24-hour tokens remain. Stateless MCP reconnects with the same valid key after
  update downtime; client retry and proxy/tunnel management remain external.
- Self Jobs record step intents/outcomes/times for MCP Job/history inspection.
  Unknown/interrupted work stops without replay or rollback and blocks local
  operations. The ordinary manager does not execute/reconcile supervisor Jobs.
- Logging investigation finds ordinary MCP exposes latest phase/step/error and
  retained state, but no complete app step timeline, command diagnostics or MCP
  event-log reader. This is insufficient for reliable cause diagnosis through
  Updater MCP alone; enhancements require separate user approval.

Local suite: **216 passed, 7 skipped**. Ruff/format, JavaScript syntax, docs links,
schema export, Updater/Core wheel/sdist builds and actual amd64 indexed bundle
runtime identity/entrypoints pass. [CI run 38010234118](https://github.com/flamoris-jp/flamoris-updater/actions/runs/38010234118)
on implementation commit `d7f5f427a287b29a36aa19f527e795c1d3c8e921` passed all
five jobs: ordinary verification/build/docs/schemas, root managed/self flows with
real PostgreSQL initialization, actual Generation Docker install/start/health,
and amd64/arm64 indexed bundle/runtime identity checks.
Self Job tests use actual indexed staging and
read-only SQLite probes with controlled systemd/runtime identity commands.
Web/MCP tests cover expiry/restart, scope, secret redaction, rotation/revocation
and owner invalidation. Bundle CI adds actual packaged runtime identity checks
on amd64/arm64. These do not certify real service replacement or external clients.
Read [self-update and logging review](docs/SELF_UPDATE.md).

## Simple installation and update — source and CI verified

Current authorization covers the agreed source changes, tests/CI and a reviewable
PR; no live host changes or release publication. PRs #12 and #13 are merged.
[PR #11](https://github.com/flamoris-jp/flamoris-updater/pull/11) carries forward
its direct-install source (`a049b990f872996e5c0c1a38891caac858cf57df`) on current
main, without unmanaged import, client PKI or backup prerequisites.

Implemented:

- Removed DB/system backup and data-restore contracts and implementations.
  App-owned migration/fencing remain in the advanced Core route.
- Empty-host bootstrap installs two services, with unprivileged Web and a local
  OS-peer-checked root manager. Web first setup consumes a one-time code and
  configures the administrator and an ordinary HTTPS release catalog.
- Per-app install allows later independent additions. Required providers and
  installed consumers constrain only their real compatibility dependencies.
- Web, MCP and CLI share eight managed operations, persistent jobs and history.
  Install provisions stopped applications and waits for their first setup;
  explicit start and verification finish installation.
- Schema/settings-compatible updates stage new executables beside the current
  version, retain installed settings, switch and verify. After success, keep one
  previous executable and prune older recorded executables/package caches.
  Failures/unknown outcomes block cleanup and replay. Web allows manual deletion
  of the previous executable. Config/data/DB/shared infrastructure/external AI
  runtimes and models are never cleanup targets.
- Candidate/catalog recipe builders cover six deployment units. Updater package,
  Native bundle launchers, schemas and run/setup documentation include this path.

Local verification: **198 passed, 7 skipped**. The skips are actual PostgreSQL/
Docker integrations and named Unix listeners unavailable in this environment;
CI has dedicated real PostgreSQL and Generation Docker tests. Real offline
Native wheel/venv staging, settings/data retention, socket-pair OS credentials,
Web/MCP/CLI shared jobs, failures and path boundaries pass locally. Ruff/format,
JavaScript syntax, documentation links, schema export and Updater/Core wheel/
sdist builds pass. These results do not certify all app domains or real hosts.

[CI run 37967458776](https://github.com/flamoris-jp/flamoris-updater/actions/runs/37967458776)
on source commit `4e10f7837cba9118f063a060ed443d84c61e52fc` passed all five
jobs: ordinary verification/build/schemas/docs, actual stopped Generation Docker
provision/start/health, new PostgreSQL DB/role initialization plus managed flows,
and amd64/arm64 indexed Native bundle verification. Its first predecessor run
exposed the known OS-peer rejection/reset race; that was corrected and verified,
not suppressed. The final documentation-only commit is also checked on PR #11.

Limits: release candidates/catalogs are not published; six actual application
first setups and external connections have not been accepted on real hosts.
The simple route requires explicit schema/settings compatibility; new app schema
handlers and older SDK pin integration remain separate app-owned work. Root
helper/Updater self replacement remains reviewed maintenance. Direct HTTPS
artifact locations are required; automatic tunnel management is not included.
See [review evidence](docs/SIMPLE_REVIEW.md) and [running](docs/RUNNING.md).

The sections below are historical checkpoints; their old backup/import/self
integration status does not describe the current simple installation path.

## Removal of private CA and client certificates

Implemented from current main (PR #12 merged), independently of open PR #11.
Removed client CA/certificate/key configuration from API clients, release and OCI
fetching, the CLI and the host API. Owner services now use protected local Unix
sockets and Linux OS peer identity; callers verify the Owner UID before sending.
Host APIs bind loopback only for direct/tunneled connections and retain the
helper's signed request/operation authorization. Public coordinator HTTPS,
Web/session/CSRF, Bearer tokens and release/operation signatures remain.

This changes Owner SDK/configuration compatibility. The seven application SDK
pins/artifacts are not repinned here; current older artifacts need coordinated
integration. The existing backup/recovery protocol and the initial-install/update
connection are separate work. There is no automatic Updater bootstrap or tunnel
manager; [transport](docs/TRANSPORT.md) documents actual installation steps/limits.

Local verification: 162 tests passed; 2 PostgreSQL and 5 named-socket listener tests skipped due to environment limitations. Real socket-pair OS peer/operation/quota tests passed; GitHub CI runs the listener and PostgreSQL integrations. Ruff/format, documentation links, exported configuration schemas and both Updater/Core wheel/sdist builds passed. Built Core/Updater artifacts include the new local transport and no Owner client-PKI code. The first CI pass exposed omitted required null fields in initial Owner inspection; its serialization and a regression test are corrected. Loopback CLI calls preserve the configured public Host through `--public-origin`. [PR #13](https://github.com/flamoris-jp/flamoris-updater/pull/13) tracks exact-head CI. No real-host change, release publication or merge.

## Removal of unmanaged-deployment import

Implemented on a dedicated branch from current main, separately from PR #11.
Removed the `flamoris-updater-entry` command/module/bundle launcher, registration
MCP/Web/CLI tools, the `enroll` plan action and authority role, transition evidence
and the legacy-state inspection helpers used only by that command. Normal
managed updates, installation contracts, application-owned schema migration and
recovery remain. API/schema compatibility is intentionally changed: old import
plans and evidence are not executable or automatically converted.

Local verification: 146 tests passed, 2 PostgreSQL integration tests skipped
(the existing dedicated CI job runs those integrations). Ruff/format, JavaScript
syntax, documentation links and exported schema checks passed. Updater and Core
wheel/sdist builds passed; the Updater artifacts contain five console commands
and no entry module, and the exported MCP catalog contains twelve tools.

The dedicated removal [PR #12](https://github.com/flamoris-jp/flamoris-updater/pull/12)
tracks CI at its exact head. No merge, release publication, real-host change,
deletion of live applications or live install has occurred. The new simple installation/first-setup/update flow remains separate
work; source deletion is not evidence that this flow is complete.

## Historical checkpoints

The records below describe prior source and CI work. Their import/entry rollout
instructions are superseded and must not be used as the current procedure.

## Current state

**Latest application adoption checkpoint:** independent entry-updater source and
seven application Owner integrations passed the review/fix loop and CI. See
[adoption review](docs/ADOPTION_REVIEW.md) for exact evidence. Application source
PRs were merged after explicit user approval; release publication and live adoption
are pending. The integration record below identifies all eight merged PRs.
The implementation-only sections below preserve the earlier v1 checkpoint.

**Updater-owned v1 source implementation complete; publication and live adoption pending.** The reviewed design was merged in PR #4; implementation and review corrections are tracked in PR #5. This source includes executable Core/contracts, coordinator, Native/Docker adapters, standalone migration support, protected recovery/coordinator self-update, CLI/MCP and a dedicated Updater Web UI. No Studio integration is required.

| Area | Evidence | Release/live state |
| --- | --- | --- |
| Core/schema/dependency planning | `src/flamoris_update_core`, direct/shared-resource and adversarial graph tests | Live owner/resource inventory pending |
| Exact signatures/catalog/notes | Adapter models/signing/sources/releases, replay/rotation/large-notes tests | Keys/origins/catalogs unprovisioned |
| Durable Jobs/auth/journals | Coordinator/authority/SQLite, effect crash/revocation/duplicate tests | Real filesystem/capacity certification pending |
| Native/Docker/helper/host API | Verified indexes/OCI layers, bounded commands and peer-checked socket | Real units/daemon/TLS/owner acceptance pending |
| Standalone migration runner | Actual isolated SQLite migration/crash tests | Application-specific baseline handlers remain A1 |
| Linked recovery and coordinator self-update | Snapshot/transfer/finalization/epoch/probe/self-failure regressions | Stable independent installation and live rehearsal pending |
| MCP/CLI | Actual SDK, fourteen typed tools and five entry points | Client/operator provisioning pending |
| Dedicated Updater Web | Included assets and same-coordinator session/CSRF API tests | Deployment browser/accessibility acceptance pending |
| Packaging/CI | Wheel/sdist, schema export; amd64/arm64 indexed bundles and CLI startup verification | No published release |
| Release signing pipeline | Manual isolated Environment workflow produces a reviewable signed candidate | Not run; no production tag/key/Environment/publication |

## Verification

Final automated suite: **102 tests** (strict parsing/planning, real isolated migration transactions, crash/replay, authorization, Web/MCP, artifacts and protected recovery). Lint/format, package build, exported schemas, local documentation links and Native bundle staging/CLI startup are checked. GitHub CI verifies both architectures; the final PR records its exact commit and check conclusions.

[Implementation review](docs/IMPLEMENTATION_REVIEW.md) records two review/fix rounds, corrected counterexamples and test limits. Earlier [draft review](docs/REVIEW_DRAFT_1.md) and [design loop](docs/REVIEW_LOOP_2026-10-08.md) remain historical documentation evidence. They preceded the later implementation authorization.

## Entry policy and remaining adoption

AI-side baseline v0.1 → managed v1.0; GPU Node Manager v1.1 → managed v1.2; Updater begins at v1.0. These targets do not certify actual deployed versions. Release and config/database/data schema versions are independent.

A1 application-specific transitions/maintenance owners, A2 release-owner trust/publication and D1 private inventory/profile provisioning/real rollout remain separate. Root helper/executor and recovery-controller self replacement require bootstrap maintenance; only the coordinator has the protected automated self route. No real host, application data, other repository, production keys or published release was changed by this implementation task.

Read [running](docs/RUNNING.md), [roadmap](docs/ROADMAP.md), [adoption](docs/ADOPTION.md) and [acceptance](docs/ACCEPTANCE.md) before deployment. Source/CI completion is not live acceptance.

## Application adoption work — 2026-10-08

The subsequent user request authorizes implementation/review of seven application
repositories and an independent entry updater. Read [application entry](docs/APPLICATION_ENTRY.md).
Source now includes an MCP-independent SDK distribution, durable application
admission, separate mTLS Owner endpoint, bounded tree snapshots/isolated copies,
PostgreSQL dump/isolated restore and a standalone plan/apply/status CLI. The seven
application-specific owner hooks remain in their owning repositories.

Local checkpoint: 122 tests passed; 2 real PostgreSQL integration tests skipped
because this work environment cannot run the required non-root PostgreSQL/user
namespace setup. Those tests have a dedicated real isolated-restore CI job.
This is an implementation checkpoint, not completed review/CI or restore evidence.
Read-only live observations were used during adoption research; no live changes
were made. Signed releases, private trust/profile provisioning, enrollment and
host rollout remain unperformed. Adoption PRs and final review/CI are pending.


### Adoption review checkpoint

Updater PR #6 tracks the standalone application-entry implementation. CI run
37764725423 at fadd7358e630af6cb932904e62fe50e3cae9f45a passed the real PostgreSQL 14
isolated restore, ordinary verification/SDK build, and amd64/arm64 bundles.
The restore comparison correction scopes source and cloned role memberships
identically and canonicalizes timestamp/interval/float serialization.

Further local review corrected protected environment/configuration checks between
entry effects, application Job configuration binding, snapshot directory/metadata
durability, and Docker activation attestation of mounts/ports/security/limits.
Local suite: **132 passed, 2 real PostgreSQL tests skipped**; those skipped tests
are exercised by CI. These corrections require final CI at their own revision.
Seven application owner/retained-state tests are added in their owning repos;
matched SDK/dependency pins and application CI are being prepared.
No publication, trust provisioning, live writes or enrollment has occurred.


### Historical source handoff and dependency-access blocker

SDK revision d9f010a92ff6e8a1e7a3b7fad8817850bdfb72cd passed final Updater
CI run 37765729268 (verify, real isolated restore, amd64 and arm64 bundles).
All seven applications passed their local complete Python suites and built
wheels from sdists; declared Owner entrypoints/modules are packaged.
Adoption PRs: Agent #45, Studio #69, Intelligence #14, Generation MCP #74,
Controller #9, Hub #41 and GPU Node Manager #13.

Their CI attempts fail at SDK dependency retrieval: Updater is private and
anonymous archive downloads return 404. Studio web CI succeeded independently.
No repository visibility or credential setting was changed. Final application
CI/review remains blocked pending authenticated dependency access or an explicit
publication decision. Read [adoption review](docs/ADOPTION_REVIEW.md) for exact
counts, runs, corrected findings and source/operational limits. All PRs remain
draft; releases, profiles/trust, enrollment and live rollout are unperformed.

### Public SDK and final source review

The operator made Updater public, resolving the SDK archive 404. All seven
application CI runs now succeed, including Agent/Studio disposable PostgreSQL,
installed package checks and actual application containers. Agent container CI
exposed duplicate cryptography wheels; the source-only Intelligence wheel build
now uses --no-deps and the final image runs pip check. Corrected Agent revision
d7b7b26318c246c7a202f966438775d63fe6410c passed both jobs in run 37768251469.
The SDK source pin remains d9f010a92ff6e8a1e7a3b7fad8817850bdfb72cd.

Source review/fix and automated integration verification are complete. Eight PRs
are prepared for human review. GPU's agreed entry remains 1.2.0; the six AI-side
applications target 1.0.0. Private profiles, retained unsupported-resource
handling, signing/trust, release publication, enrollment and real-host rollout
remain operational work. The entry CLI accepts already current schemas; unknown
outcomes retain claims and require reconciliation instead of replay or automatic
data rollback. No live writes, enrollment or application merges occurred.

### Main integration after explicit merge authorization

All eight PRs were merged by squash after successful CI at their reviewed heads
and an explicit user instruction on 2026-10-08. Earlier review-ready checkpoints
above are historical. Their fixed SDK/library source revisions remain unchanged
and readable after merge; no branch cleanup, new release tag or live change was
performed.

| Repository | Merged PR | Main integration commit | Successful reviewed-head CI |
| --- | --- | --- | --- |
| flamoris-updater | [#6](https://github.com/flamoris-jp/flamoris-updater/pull/6) | `5af6d6acee827817515b16a13384f6a3d433d672` | 37769070260 |
| flamoris-generation-controller | [#9](https://github.com/flamoris-jp/flamoris-generation-controller/pull/9) | `5ab80f60d1de6fcf53ffedc0c0dec1cd8cd3da60` | 37769076548 |
| flamoris-intelligence-mcp | [#14](https://github.com/flamoris-jp/flamoris-intelligence-mcp/pull/14) | `d6d23e028e88ead8efb6b8349f2819d612619d0c` | 37769104360 |
| flamoris-ai-agent | [#45](https://github.com/flamoris-jp/flamoris-ai-agent/pull/45) | `e6988272c79ba8454f7bf4761dad209577cd3ac4` | 37769085303 |
| flamoris-generation-mcp | [#74](https://github.com/flamoris-jp/flamoris-generation-mcp/pull/74) | `484029e52a21895b9f33a3c69053b5109dfd9c7d` | 37769091122 |
| flamoris-studio | [#69](https://github.com/flamoris-jp/flamoris-studio/pull/69) | `5729cc927d5c4311c4b9a45c5aa450cc80c4eb0f` | 37769318514 |
| flamoris-mcp-hub | [#41](https://github.com/flamoris-jp/flamoris-mcp-hub/pull/41) | `43c604cd14e129a09ee4e63fd04433c92867753e` | 37769324654 |
| flamoris-gpu-node-manager | [#13](https://github.com/flamoris-jp/flamoris-gpu-node-manager/pull/13) | `b6871b67ef9086dabc624da4c08632c49200bb72` | 37769331234 |

Before real-host entry, prepare signed immutable candidates, protected deployment
profiles and trust, independent Owners/helper/entry CLI and verified backup/restore.
Stop legacy services and all external writers under the approved maintenance
procedure, run the reviewed source/plan/apply transition, validate the entry
versions, then enroll their verified transition evidence in the ordinary Updater
coordinator. The six AI-side packages enter at 1.0.0 and GPU Node Manager at 1.2.0.
Controller travels inside its one hosting Generation artifact. This merge does
not assert current live versions/schemas or authorize a real-host change.

### Pre-deployment retained-resource correction

The first private inventory review found normal setgid shared directories and
application-owned retained trees that the merged entry contract did not yet
represent. Source work now accepts setgid on directories only and preserves it
through snapshot/restore verification; setuid, sticky directories, setgid files,
links, hardlinks and special files remain refused. Controller and Studio updates
expand their explicit Owner resource sets for provider inputs/definitions/recipes/
state and thumbnails respectively. Linux verification at this checkpoint is
**137 passed, 2 skipped** for Updater, including Ruff, format and documentation
link checks. Matched dependency pins, PR review and CI at the new revisions are
pending. No service, production data, trust, release, enrollment or host
configuration was changed by this checkpoint.

### Pre-deployment Docker restart correction

The live binding review found that replacement containers would otherwise lose
their approved restart policy. Docker bindings now require an explicit
`always` or `unless-stopped` policy; activation applies it
and post-start attestation rejects drift. Linux verification is **140 passed, 2
skipped**, with Ruff, format and documentation-link checks successful. PR review
and CI at the new revision remain pending. No live service or host was changed.
