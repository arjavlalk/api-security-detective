# API Security Detective (ASD)

API Security Detective is a production-minded, open-source API security analysis platform for importing OpenAPI 3.x specifications, inspecting endpoint and schema security, performing controlled authorization testing against explicitly authorized environments, and generating actionable JSON and HTML reports.

- **Live Dashboard**: https://api-security-detective.vercel.app

## Dashboard

![API Security Overview](docs/assets/overview.png)

![Security Findings](docs/assets/findings.png)

## Features

- **OpenAPI 3.x Ingestion**: Safe JSON/YAML parsing with byte-size (`5 MiB`), nesting-depth (`64`), `$ref` recursion (`16`), and external-reference SSRF protections.
- **Deterministic Static Rules (`ASD001`–`ASD006`, `ASD010`)**:
  - `ASD001`: Missing documented authentication / undefined security schemes
  - `ASD002`: Sensitive data in schemas and URL parameters
  - `ASD003`: Excessive data exposure indicators
  - `ASD004`: Unrestricted CORS indicators
  - `ASD005`: Missing rate-limit documentation
  - `ASD006`: Potentially dangerous HTTP methods (`TRACE`, unauthenticated mutating methods)
  - `ASD010`: Missing input validation constraints
- **Controlled Authorization Testing (`ASD007`–`ASD009`)**:
  - Identity matrix (`anonymous`, `standard_user`, `secondary_user`, `admin`)
  - Read-only by default, explicit host/path allowlists, DNS-rebinding & private/metadata IP blocking, redirect validation, and secret redaction
- **Two Interfaces, One Engine**:
  - Installable Python CLI (`asd`) for local & CI/CD analysis without a web account
  - FastAPI backend + Next.js dashboard with Google Sign-In, tenant isolation, and report export

## Installation

```bash
uv sync --all-packages --group dev
```

## CLI Usage & Verified Output

```bash
asd endpoints examples/vulnerable-api.yaml
```

```text
Vulnerable Sample API (0.1.0) - 4 endpoint(s)
POST    /auth/login [loginUser] (no-auth)
GET     /users/search [searchUsers] (no-auth)
TRACE   /debug [traceDebug] (no-auth)
DELETE  /orders/{id} [deleteOrder] (no-auth)
```

```bash
asd analyze examples/vulnerable-api.yaml -o assessment.json
asd findings assessment.json
asd report assessment.json --format html -o report.html
```

```text
Analyzed 4 endpoint(s), found 15 issue(s).
[ASD001] HIGH (high conf, detected) POST /auth/login - Missing documented authentication
[ASD006] HIGH (high conf, detected) TRACE /debug - Potentially dangerous HTTP method (TRACE)
[ASD002] HIGH (medium conf, needs_verification) POST /auth/login - Sensitive data in response schema
[ASD004] HIGH (high conf, needs_verification) POST /auth/login - Unrestricted CORS indicators
...
```

## Python Library Usage

```python
from asd.engine import SecurityAnalyzer

analyzer = SecurityAnalyzer()
result = analyzer.analyze_spec("examples/vulnerable-api.yaml")
```

## Limitations

- Static OpenAPI analysis inspects documented specifications only and cannot observe undocumented gateway/WAF controls; such findings are marked `needs_verification`.
- `ASD007`–`ASD009` require controlled live testing against an explicitly authorized environment and are never claimed as confirmed from static specs alone.

## Roadmap

- `v0.1.0`: Core engine, static rules, CLI, FastAPI + PostgreSQL/Alembic + RQ worker, Next.js dashboard, controlled authorization testing.
- `v0.2.0`: GraphQL & gRPC ingestion, SARIF export, Playwright E2E suite in CI.

## Contributing & License

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Licensed under the [MIT License](LICENSE).
