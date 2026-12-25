# Analysis Methodology

API Security Detective separates **severity** (impact if exploited) from **confidence** (certainty of the static or live signal) and tracks explicit lifecycle states:

- `detected`: Deterministic rule condition observed in specification.
- `needs_verification`: Indicator observed statically or via denial response; requires human or authorized live verification.
- `confirmed`: Observed directly via controlled authorization testing (`ASD007`–`ASD009`).
- `false_positive`: Dismissed after review.
- `inconclusive`: Network/HTTP outcome could not confirm or deny enforcement.
