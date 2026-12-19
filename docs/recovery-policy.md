# Recovery Policy — Planned

Recovery is not implemented in Phase 0/1. Future actions must be deterministic, bounded, auditable and verified against resulting data. Raw inputs remain immutable. Missing business values and ambiguous schema changes must not be auto-corrected. High-impact operations require explicit operator approval.

Each later recovery attempt should persist its rule, trigger, target batch/dataset, before/after evidence, status, timestamps, errors and approval requirement. See MASTER_REQUIREMENTS.md sections 12 and 19.
