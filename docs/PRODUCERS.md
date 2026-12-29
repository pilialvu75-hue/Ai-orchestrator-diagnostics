# Shared diagnostics producers

`Ai-orchestrator-diagnostics` is the shared, public diagnostics sink for AI Orchestrator producers. Diagnostic payloads are stored in GitHub Release bodies and Release assets; the repository tree contains only contracts and documentation.

## Compatibility rule

The app producer keeps the same legacy release/asset namespace across Android, Windows, macOS and Linux. Android remains the compatibility baseline for the wire format:

- producer: `app`
- release tag: `diagnostics-v1-<installation-id>`
- release name: `Diagnostica <device-name>`
- archive assets: `diag-<sha256>.txt` and `diag-crash-<sha256>.txt`
- convenience asset: `latest.txt`
- maximum archive chunk: 1 MiB
- retention budget: 20 MiB per installation/release, with crash priority

Do not rename or migrate these assets globally. Existing releases are historical evidence.

## New producer namespaces

Library and Researcher MUST use their own releases and assets. They MUST NOT write to an app installation release.

| Producer | Release tag | Archive assets | Latest asset |
| --- | --- | --- | --- |
| app | `diagnostics-v1-<installation-id>` | legacy `diag-*.txt`, `diag-crash-*.txt` | `latest.txt` |
| library | `diagnostics-library-v1-<instance-id>` | `library-diag-<sha256>.jsonl` | `library-latest.jsonl` |
| researcher | `diagnostics-researcher-v1-<instance-id>` | `researcher-diag-<sha256>.jsonl` | `researcher-latest.jsonl` |

`instance-id` MUST be stable for the producer installation/service instance and MUST NOT contain credentials or personal data.

## Event contract

New producers emit UTF-8 JSON Lines. Each line MUST validate against `schemas/diagnostic-event-v2.schema.json` and contain:

- `schema`: fixed value `ai-orchestrator.diagnostics.event.v2`
- `producer`: `library` or `researcher`
- `producer_version`: immutable application version or commit SHA
- `platform`: execution platform such as `github-actions`, `linux`, `windows`, `android`
- `instance`: stable producer instance identifier
- `session` or `run`: correlation identifier for the current execution
- `timestamp`: ISO-8601/RFC3339 timestamp with `Z` or an explicit UTC offset
- `event`: stable machine-readable event name
- `severity`: `debug`, `info`, `warning`, `error`, or `critical`
- optional `correlation_id` and `fields` containing filtered technical metadata only

Raw conversations, prompts, source payloads, API tokens, authorization headers, secrets, passwords, private keys, cookies and unrestricted filesystem paths MUST NOT be published.

## Publishing algorithm

Each producer owns only its namespace.

1. Filter/redact before persistence.
2. Serialize deterministically and compute SHA-256 over the exact archive bytes.
3. Resolve or create only the producer release tag for the current instance.
4. List all release assets with pagination (`per_page=100&page=N`).
5. Treat an existing archive with the expected name, size and uploaded state as an idempotent success.
6. Upload a missing archive, then update only that producer's latest convenience asset.
7. Update the release body with a bounded, deduplicated readable summary.
8. Acknowledge/delete the local queue item only after all required remote writes succeed.
9. Retry failures with bounded exponential backoff.
10. Rotate only assets matching the current producer's own prefix and only inside its own release. Never perform repository-wide cleanup.

For the app, keep the existing 1 MiB/archive and 20 MiB/installation limits. Library and Researcher should default to the same limits unless their implementation documents a stricter producer-specific budget.

### App cross-platform triage fields

The legacy app payload stays line-oriented, but desktop app builds may emit privacy-safe closed events including:

- `DIAGNOSTICS_SESSION`: platform and transport readiness only;
- `LOCAL_RUNTIME_ERROR`: closed runtime failure classification such as `unsendable_isolate_object`, `process_start_failed`, or `io_error`, with a bounded object class;
- `WINDOWS_NATIVE_TRACE`: filtered native Windows startup/crash summary with stage, fatal/clean-shutdown status, exception code and module basenames.

These events MUST NOT carry prompt text, conversation text, arbitrary exception messages, full filesystem paths, raw stack addresses, credentials or authorization material.

## GitHub endpoints

For repository `pilialvu75-hue/Ai-orchestrator-diagnostics`:

- list releases: `GET /repos/pilialvu75-hue/Ai-orchestrator-diagnostics/releases?per_page=100&page=<n>`
- release by tag: `GET /repos/pilialvu75-hue/Ai-orchestrator-diagnostics/releases/tags/<tag>`
- create release: `POST /repos/pilialvu75-hue/Ai-orchestrator-diagnostics/releases`
- list release assets: `GET /repos/pilialvu75-hue/Ai-orchestrator-diagnostics/releases/<release-id>/assets?per_page=100&page=<n>`
- upload asset: `POST https://uploads.github.com/repos/pilialvu75-hue/Ai-orchestrator-diagnostics/releases/<release-id>/assets?name=<asset-name>`
- delete an owned asset: `DELETE /repos/pilialvu75-hue/Ai-orchestrator-diagnostics/releases/assets/<asset-id>`
- update release summary: `PATCH /repos/pilialvu75-hue/Ai-orchestrator-diagnostics/releases/<release-id>`

A producer credential should be a fine-grained token scoped only to this repository with Contents read/write, stored in the producer's secure secret store. Chat connector credentials and producer credentials are separate.

## Reading and incident analysis

Do not infer service emptiness from the `main` branch. Enumerate releases and assets. Release bodies contain recent cumulative filtered events; archive assets contain the longer rotated history.

Always distinguish producer/instance, platform, build or commit, capture session/run, event timestamp and event origin. A build that recovered Android process-exit history or a previous Windows native trace is the collection context, not necessarily the build on which the historical failure occurred. Deduplicate repeated records by their original event payload and correlation identity where available.


## WEmulDroid pilot producer (Windows, managed via Android Beta Access)

- `producer: wemuldroid` validated by v2 schema; not part of the legacy `app` namespace.
- Release tag: `diagnostics-wemuldroid-v1-<installation-uuid>`.
- Append-only immutable archive assets: `wemuldroid-diag-<sha256>.jsonl`.
- Each event is an allowlisted, opt-in structured event with `instance` randomized per-installation UUID; no name, email, IP, screenshot, logcat or free-form exceptions.
- Supported event names: `APP_START`, `APP_EXIT`, `APP_ERROR`, `EMULATOR_ERROR`, `INSTALLER_ERROR`, `PERF_SAMPLE`.
- Allowed numeric metrics: `cpu_pct`, `ram_mb`, `gpu_pct`, `fps`, `startup_ms`, `duration_ms`, `io_mb`, `network_kb`, `uptime_sec`; `error_code` is closed uppercase alphanumeric/underscore/hyphen (not a free-form message).
- The first pilot instrumentation *only* supplies launcher CPU/RAM/startup/uptime and a generic UI error classification. GPU/FPS/emulator metrics are reserved fields, not yet proven to be collected.
- Client never carries a GitHub token. The Cloudflare Worker uses a server-side fine-grained token scoped to this repository and only marks an outbox item shipped after GitHub confirms archive upload (or the matching asset exists).
- **The producer-specific 20 MiB rotation code is present in WEmulDroid's pilot Worker but is NOT yet verified against live GitHub Releases.** Never rotate another producer's release. In-progress delivery is not proof of final durability.
- The Diagnostics repository is publicly readable; publishing must require explicit opt-in, and fields must be filtered on both client and server.

See [AIVEXUS Beta Access central service](https://github.com/pilialvu75-hue/Beta-access/tree/feature/wemuldroid-pilot) for the Android console and diagnostics relay, and [WEmulDroid Windows adapter](https://github.com/pilialvu75-hue/WEmulDroid/tree/feature/beta-access-pilot) for the tested application's client. Activation approvals and private admin tokens are **not** published to this repository.

## ADS Kill — local report v1 (Android/Windows)

Separate application-scoped diagnostic session; not the legacy AIO installation
namespace or Library/Researcher v2 event protocol. No network sender is part of
phase 1. The user previews and explicitly chooses the export destination in the
operating system file picker. ADS Kill does not upload the report. The chosen
document provider may itself synchronize that file.

Use `schemas/adskill-diagnostic-report-v1.schema.json`. UTF-8 JSON, one object,
1–48 events in insertion order, each with a contiguous `sequence` beginning at 1.
No activity timestamps, stable instance identifiers, device identifiers, IPs, URLs,
domains, history, page titles, chat content, filenames, code, raw exceptions,
credentials, device names, build commit suffixes or arbitrary string fields.
`session` is a fresh random v4 UUID for each explicit export preview, never a
persisted installation ID; `version` is the canonical installed app version.
Android exports only the existing safe fixed-event ring, not the visible local
diagnostics snapshot. Windows exports only process-local fixed HOSTS check
outcomes and four-domain aggregate counts; a successful DNS sample does not
prove browser or app ad blocking. No extra collection runs on export.

Possible future remote namespace: `diagnostics-adskill-v1-<platform>-<version>`
with immutable content-addressed asset `adskill-diag-<sha256>.json`. **Not wired
or authorized by this phase.** Any remote receiver must separately authenticate
ADS Kill, validate schema and contiguous sequence, enforce bounded bytes/quotas,
confirm affirmative public-disclosure consent for the exact report before
sending, and acknowledge only a verified asset digest/size/uploaded state.
Do not reuse AIO producer credentials, RV pilot tokens, WEmulDroid or Beta
Access credentials. Never write another producer's release, overwrite assets,
or infer consent to public publication from local export. No new deployment or
cost is part of this phase.
