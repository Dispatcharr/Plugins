[Back to All Plugins](../../README.md)

# Dispatcharr2OTel

**Version:** `0.1.0` | **Author:** rknightion | **Last Updated:** Dec 09 2026, 18:31 UTC

Exports Dispatcharr metrics, logs and traces over OTLP/HTTP to any OpenTelemetry backend, with no extra dependencies.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/rknightion/dispatcharr2otel)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

## Downloads

### Latest Release

- **Download:** [`dispatcharr2otel-latest.zip`](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr2otel-0.1.0/dispatcharr2otel-0.1.0.zip)
- **Built:** Dec 09 2026, 18:33 UTC
- **Source Commit:** [`9959bdd5`](https://github.com/Dispatcharr/Plugins/commit/9959bdd5b30387463525b30606846e9419541abd)

**Checksums:**
```
MD5:    c7fa778753461d965cce20ef906801ea
SHA256: 419c447f00dfb661a952f46f2e2d23ff534e211b377812563b92f2644841cc1f
```

### All Versions

| Version | Download | Built | Commit | MD5 | SHA256 |
|---------|----------|-------|--------|-----|--------|
| `0.1.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr2otel-0.1.0/dispatcharr2otel-0.1.0.zip) | Dec 09 2026, 18:33 UTC | [`9959bdd5`](https://github.com/Dispatcharr/Plugins/commit/9959bdd5b30387463525b30606846e9419541abd) | c7fa778753461d965cce20ef906801ea | 419c447f00dfb661a952f46f2e2d23ff534e211b377812563b92f2644841cc1f |

---

**Source:** [Browse Plugin](https://github.com/Dispatcharr/Plugins/tree/main/plugins/dispatcharr2otel)

**Metadata:** [View full manifest](./manifest.json)

---

## Plugin README

# Dispatcharr2OTel

Sends Dispatcharr's telemetry to any OpenTelemetry backend over OTLP/HTTP (protobuf, optional gzip). It needs nothing installed beyond Dispatcharr itself.

- **Metrics:** streams, clients, channels, M3U accounts and profiles, EPG sources, plugins and the plugin's own export health. Optional Packet Slapper and Stream Usage statistics.
- **Logs:** Dispatcharr's log lines with stream URLs, credentials and tokens redacted.
- **Traces:** stream sessions from the proxy, and optionally Django requests and Celery tasks.

Set the OTLP endpoint and any auth headers in the plugin settings, then use **Test OTLP Connection**. If exports fail later, the Dispatcharr log names the cause, such as rejected credentials, rate limiting or a TLS problem.

Documentation, the full telemetry reference and an example Grafana dashboard: https://github.com/rknightion/dispatcharr2otel
