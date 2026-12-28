# Specification Quality Checklist: Caretaker Record Dashboard

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-12-27
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] Focused on supervisor and staffing-coordinator value
- [x] Mandatory user scenarios, requirements, entities, and success criteria are present
- [x] Dashboard scope is clearly bounded as read-only
- [x] The requested no-login-screen behavior is specified without allowing public access to sensitive data

## Requirement Completeness

- [x] CoverageCase and CallOff remain separate records with explicit relationship behavior
- [x] A case without a CallOff cannot be represented as a confirmed absence
- [x] Nullable identifiers, allowed states, timestamps, and sensitive fields are addressed
- [x] Dashboard requirements have observable acceptance scenarios
- [x] Success criteria are measurable
- [x] Error, unavailable-data, and stale-data behavior is specified
- [x] Existing `staff_id` employee identity is reconciled with the requested `caretaker_id` label

## Feature Readiness

- [x] User scenarios cover overview, confirmed absence review, and case inspection
- [x] Read-only access and no direct database access are explicit
- [x] Privacy and trusted deployment-boundary requirements are explicit
- [x] Open implementation dependency on a read-only backend data interface is recorded
- [x] No-login network boundary, staff identifier display policy, and case date-filter field are resolved

## Notes

- Streamlit is included because it is explicitly requested. The dashboard does not get its own login form; deployment access is restricted to a private network/VPN or allowlisted source IP.
- The user-provided model uses `caretaker_id`, while the existing shared repository schema uses `staff_id` for the same stable employee identity. The feature must not create a second employee identifier or alter existing foreign-key semantics.
- The caretaker CRUD API currently does not expose CoverageCase or CallOff projections; planning must identify the authorized read-only backend interface required by the dashboard.
- Dashboard rows use opaque staff IDs only, and the case time filter is based on `opened_at`.
