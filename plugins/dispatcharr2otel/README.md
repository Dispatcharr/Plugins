# Dispatcharr2OTel

Sends Dispatcharr's telemetry to any OpenTelemetry backend over OTLP/HTTP (protobuf, optional gzip). It needs nothing installed beyond Dispatcharr itself.

- **Metrics:** streams, clients, channels, M3U accounts and profiles, EPG sources, plugins and the plugin's own export health. Optional Packet Slapper and Stream Usage statistics.
- **Logs:** Dispatcharr's log lines with stream URLs, credentials and tokens redacted.
- **Traces:** stream sessions from the proxy, and optionally Django requests and Celery tasks.

Set the OTLP endpoint and any auth headers in the plugin settings, then use **Test OTLP Connection**. If exports fail later, the Dispatcharr log names the cause, such as rejected credentials, rate limiting or a TLS problem.

Documentation, the full telemetry reference and an example Grafana dashboard: https://github.com/rknightion/dispatcharr2otel
