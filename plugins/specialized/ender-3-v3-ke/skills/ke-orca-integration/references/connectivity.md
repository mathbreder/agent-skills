# Read-only connectivity checks

Identify the actual configured host, scheme, port, reverse proxy, firmware and slicer build from user-provided configuration or authorized local inspection. Never scan unrelated hosts or expose ports publicly. Frontend availability is not API availability. For a confirmed Moonraker endpoint, authorized GET /server/info and GET /printer/info are read-only discovery requests; inspect JSON response and reported Klippy state, not just HTTP 200. The latter is a Klippy-proxied endpoint and may be unavailable while disconnected. Do not assume a stock KE exposes Moonraker. No upload, POST, motion, heating or print requests. Use a short timeout, do not retry indefinitely, validate TLS certificates for HTTPS, and never downgrade TLS or bypass authentication. Use existing authorized credential handling, redact headers/tokens and avoid secrets in URLs or logs.

| Observation | Interpretation / next check |
|---|---|
| DNS failure, timeout | Verify address, local network and routing; no proof of firmware defect. |
| Connection refused | Verify configured port and service status; do not start services automatically. |
| TLS failure | Verify certificate and hostname; no insecure bypass. |
| 401/403 | Authentication/authorization issue; do not request secrets in chat. |
| 404 or HTML instead of JSON | Wrong endpoint, frontend or unsupported API; inspect configuration. |
| 5xx or disconnected Klippy | Service/backend issue; inspect authorized read-only status. |
| Valid JSON | Connectivity evidence only; upload and print capability remain unverified. |

Pinned inspected sources: [Moonraker server GET registration](https://github.com/Arksine/moonraker/blob/73e8d797660c157ba5740820bef4238c5537e731/moonraker/server.py#L119-L122), [Klippy proxy registration](https://github.com/Arksine/moonraker/blob/73e8d797660c157ba5740820bef4238c5537e731/moonraker/components/klippy_connection.py#L385-L400), [Klipper info endpoint](https://github.com/Klipper3d/klipper/blob/9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247/klippy/webhooks.py#L321), [Moonraker authorization](https://github.com/Arksine/moonraker/blob/73e8d797660c157ba5740820bef4238c5537e731/moonraker/components/authorization.py#L782-L893), [Helper Script frontend ports and vendor UI warning](https://github.com/Guilouz/Creality-Helper-Script-Wiki/blob/5313e1a2d3c29a82d463d367b97c8fd4a009c602/docs/configurations/access-to-web-interface.md#L13-L41). These establish upstream/maintainer behavior, not the installed KE fork. HTTP error classifications are diagnostic heuristics. F005 fixed-version claims remain pending until exact release evidence and reproduction are available.
