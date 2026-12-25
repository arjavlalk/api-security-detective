# Changelog

## v0.1.0 (2026-12-25)

- Initial release of API Security Detective (`asd-core`, `asd-cli`, `asd-api`, `asd-worker`, `asd-web`).
- OpenAPI 3.x JSON/YAML parser with size, depth, and external `$ref` SSRF protections.
- Static rules `ASD001`–`ASD006` and `ASD010` with benchmark fixtures.
- Controlled authorization testing (`ASD007`–`ASD009`) with scope enforcement, DNS-rebinding protection, redirect validation, and secret redaction.
- FastAPI v1 API with tenant isolation, Fernet-encrypted credential storage, and Alembic migrations.
- Next.js App Router dashboard with light/dark themes.
