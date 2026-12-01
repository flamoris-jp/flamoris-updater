# Managed MCP Hub catalog storage (1.0.17)

Updater owns placement and runtime bindings. MCP Hub 1.0.4+ owns tool discovery,
review, snapshots and rollback. Updating the Hub binary alone leaves its optional
catalog administration disabled on an older read-only deployment.

During a compatible **version upgrade** of an installed Docker MCP Hub, the existing
`updater_update` Web/CLI/MCP contract accepts exactly this optional setting:

```json
{
  "application_id": "flamoris-mcp-hub",
  "release": "1.0.4",
  "request_key": "hub-catalog-upgrade-1",
  "settings": {"HUB_CATALOG_UPDATES": "1"}
}
```

The strings `1` and `0` explicitly enable and disable the binding. Other settings,
application IDs, paths, unsupported Hub versions and same-version updates remain
rejected. The request is exposed through the existing typed update operation; the
ordinary update button retains its previous behavior and makes no implicit choice.
Enabling permits every authenticated Hub client to manage the public tool catalog,
under the Hub's documented shared operator trust group.

The choice is bound to the durable update Job and its request-key digest. Updater
creates only `<managed-app-root>/catalog-state`, with UID/GID 10001 and mode 0700,
under the existing administrator-owned parent. An existing folder must already
have those properties; symlinks and overlapping mounts are refused. The fixed bind
is `/app/catalog-state`; an explicit `FLAMORIS_MCP_HUB_CATALOG_STATE_DIR` environment
override selects it. `runtime.env`, application secret/settings bytes, YAML mounts,
networking, ports and unrelated data remain unchanged.

The installed profile's `hub_catalog_state` is the source of truth. Later compatible
upgrades without this setting retain the choice. Disabling removes the bind and
overrides the variable with an empty value, preserving all snapshots on disk.
Use Updater 1.0.17 or newer after extended installed profiles are recorded. This
does not introduce a generic mount/environment editor or alter the journal schema.

Preparation and outcomes are recorded in the existing update Job. Before reporting
success, Updater checks the actual bind/environment and opens a fresh authenticated
Hub session to check the three `hub.catalog.check/apply/rollback` tool names.
The probe uses initialize, initialized and tools/list only; it neither accepts a
catalog nor runs upstream application operations. Interruption or unknown results
stop in `recovery_required`, retaining the previous executable without replay.
Use existing status/layout/log tools and Server Manager to inspect such a Job.

Hub activation and the ChatGPT/plugin client's own tool discovery refresh are
separate. Refresh the client after a successful enabled upgrade. Actual upstream
catalog changes still require Hub's explicit check/apply operations.
