# Security Model

1. **No Arbitrary Outbound Requests from Specs**: External `$ref` URLs (`http://`, `https://`, `file://`, relative paths) are rejected during parsing.
2. **Scope & SSRF Enforcement**: Controlled live testing requires explicit `authorized_hosts`, validates URLs and redirect destinations, blocks private/loopback/link-local/cloud-metadata IPs by default, and validates resolved DNS IPs against rebinding.
3. **Read-Only Default**: Mutating HTTP methods (`POST`, `PUT`, `PATCH`, `DELETE`) are skipped unless explicitly approved.
4. **Credential Protection**: Test identity headers are encrypted at rest with Fernet (`ASD_ENCRYPTION_KEY`), redacted from logs/evidence/reports, and never returned in API responses or stored in browser storage.
5. **Tenant Isolation**: Every assessment, endpoint, finding, job, and report query enforces owner or `OrganizationMember` membership.
