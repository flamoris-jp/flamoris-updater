# Managed Web, MCP and command API

Bootstrap mode exposes twenty-eight typed tools through credential-free `/mcp` (Streamable HTTP) and `/api/v1/tools/{name}`. With `--base-path /updater`, these endpoints become `/updater/mcp` and
`/updater/api/v1/tools/{name}`. Preserve the configured public path at the proxy;
Host/Origin remain the pure public origin. Web/CLI/MCP call the same facade and root manager. CLI convenience commands construct the same requests; no caller-selected shell, execution source or server destination is accepted. Opaque installation-support bytes may be staged through the bounded transfer tools below.

| Tool | Arguments/purpose |
| --- | --- |
| `updater_transfers_list` | Optional `cursor`, `limit`; fixed staging root, limits, reserved usage and paged transfer receipts |
| `updater_transfer_begin` | Canonical UUID `transfer_id`, `application_id`, `file_name`, `size_bytes`, `sha256`; immutable reservation |
| `updater_transfer_write` | `transfer_id`, `offset`, `data_base64`, `chunk_sha256`; next chunk, at most 128 KiB decoded |
| `updater_transfer_finish` | `transfer_id`; verify full length/digest and seal, without installation/execution |
| `updater_transfer_get` | `transfer_id`; durable transfer phase and received/pending chunk state |
| `updater_transfer_read` | `transfer_id`, optional `offset`, `length`; verified bytes and per-chunk/whole-file digests |
| `updater_transfer_release` | `transfer_id`, original `sha256`; release only the staged copy, retaining its ID binding |
| `updater_catalogs_list` | Registered catalog URLs, apps, last checked time and bounded error code |
| `updater_catalog_add` | `url`; register one repository catalog |
| `updater_catalog_remove` | `url`; remove source, retaining installations |
| `updater_managed_log_get` | `application_id`, `job_id`, optional `after`/`limit`; bounded structured effect timeline |
| `updater_managed_layout_get` | `application_id`, optional `job_id`; recorded current/candidate/previous deployment layout |
| `updater_apps_list` | Optional `refresh` and `discover`; available releases/settings, per-app installation/current/previous and source-check status. `refresh:true, discover:true` discovers recorded origins before checking; default calls use saved snapshots. |
| `updater_install` | `application_id`, `release`, `request_key`, optional settings; durable install Job |
| `updater_update` | Same identity/key, no changed settings; explicitly compatible update Job |
| `updater_outputs_configure` | `application_id`, `request_key`, `directories.yue2`; existing media directory or empty to disable; [configuration Job](OUTPUT_DIRECTORIES.md) |
| `updater_files_configure` | Generation MCP 2.7.0+. Replace one scoped Files connection or disconnect with null. Use the private operator form for the write-only service token. See [Files connection](OUTPUT_DIRECTORIES.md#files-connection). |
| `updater_lora_configure` | Generation only. Replace one signed client and its bounded training and model mounts or disconnect with null. See [LoRA configuration](OUTPUT_DIRECTORIES.md). |
| `updater_install_start` | `application_id`; start staged app for its own setup |
| `updater_install_complete` | `application_id`; verify initial app health/runtime and complete record |
| `updater_previous_delete` | `application_id`; delete retained previous executables without changing config/data |
| `updater_update_recovery_check` | `application_id`, `job_id`; read-only proof of pre-cutover Docker failure and healthy retained runtime |
| `updater_update_recovery_close` | Same IDs plus `verification_digest`; recheck and atomically close as `failed_safe`, retaining original failure and artifacts |
| `updater_managed_job_get` | `job_id`; durable progress/result/retained candidate/blocker |
| `updater_managed_history` | Optional `application_id` or `unassigned`, `created_from` inclusive / `created_to` exclusive (Unix seconds), `after_sequence`, `cursor`, `limit` 1–100 (default 100); newest-first page, `next_cursor`, and `active_self_update` |
| `updater_history_begin` | Per-view `after_sequence` insertion-order boundary, server time and recorded application IDs |
| `updater_self_status` | Current/previous Updater, bootstrap support and available self releases |
| `updater_self_update` | `release`, `request_key`; independently supervised Web/manager update |

No login, Bearer token, setup code or integration key is used. Web/CLI/MCP operate through the same local service. The endpoint's configured Host and any supplied Origin are checked; local helper OS-peer checks and strict tool schemas remain. Account/key/grant endpoints have been removed. See [transport](TRANSPORT.md).

Install Jobs end at `awaiting_setup`; after app setup/start, verify to become `succeeded`. Updates progress through recorded download/stage/stop/switch/health/runtime checks. Lost or partial effects become `recovery_required` and are never blindly replayed or followed by old-version cleanup. Reusing a request key returns the same Job; changed arguments conflict. Job results never contain settings/password values.

Internal Core/Owner signed-plan integration models remain separate from the normal endpoint. The MCP catalog advertises only managed tools; callers cannot submit old grants/plans or arbitrary shell commands.

The seven [installation-support transfer tools](FILE_TRANSFERS.md) use one fixed
root under the manager's private state. Uploaded files remain inert; this does
not expose installed application/configuration files or add a shell. Endpoint
reachability also grants access to these staged copies; IDs are not credentials.


Creation-period filters use UTC Unix seconds; the Web form labels the browser's local
timezone and converts it explicitly. `after_sequence` is the server's current record
insertion watermark, not a timestamp. Progress writes preserve rowids; no Job
deletion or journal-format migration is added. Cursors contain `created_at`,
`job_id` and an insertion `ceiling`; passing the returned cursor with unchanged
filters avoids duplicates/skips when equally timed new Jobs arrive. Search uses
SQLite filtering and local query indexes rather than fetching all records.
