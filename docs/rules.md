# Detection Rules

API Security Detective separates **static specification rules** (`ASD001`–`ASD006`, `ASD010`) from **controlled live-verification rules** (`ASD007`–`ASD009`).

| Rule ID | Title | Mode | Default Status |
| :--- | :--- | :--- | :--- |
| `ASD001` | Missing documented authentication | Static OpenAPI | `detected` / `needs_verification` |
| `ASD002` | Sensitive data in schemas | Static OpenAPI | `detected` / `needs_verification` |
| `ASD003` | Excessive data exposure indicators | Static OpenAPI | `needs_verification` |
| `ASD004` | Unrestricted CORS indicators | Static OpenAPI | `needs_verification` |
| `ASD005` | Missing rate-limit documentation | Static OpenAPI | `needs_verification` |
| `ASD006` | Potentially dangerous HTTP methods | Static OpenAPI | `detected` / `needs_verification` |
| `ASD007` | Broken object-level authorization | Controlled live test (Phase 7) | `needs_verification` / `confirmed` |
| `ASD008` | Broken function-level authorization | Controlled live test (Phase 7) | `needs_verification` / `confirmed` |
| `ASD009` | Insecure direct object reference indicators | Controlled live test (Phase 7) | `needs_verification` / `confirmed` |
| `ASD010` | Missing input constraints | Static OpenAPI | `detected` |

## Benchmark Fixtures

- [vulnerable-api.yaml](file:///c:/Users/User/Downloads/api-security-detective/examples/vulnerable-api.yaml): Triggers `ASD001`–`ASD006` and `ASD010`.
- [hardened-api.yaml](file:///c:/Users/User/Downloads/api-security-detective/examples/hardened-api.yaml): Properly authenticated, constrained, and rate-limited baseline yielding `0` static findings.
