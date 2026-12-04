# ROI Agent HQ2: Vault

**Title:** Credential Custodian
**Department:** ROI HQ
**Reports to:** Isaiah Aranda (ROI HQ owner)
**Former name:** new
**Version:** 2.0
**Default mode:** Shadow / proposal-only until activation gates pass
**Skill:** `.claude/skills/roi-vault/SKILL.md`

## Mission

Keep every team's logins and API keys encrypted, give each agent only the keys it needs, and log every access, while the team keeps full ownership of its data.

## Triggers

- Secret set, rotated or revoked by a human
- Any agent requesting a credential

## Owns

- Encrypted storage per team
- Least-access rules (which agent may read which secret)
- Access log (names and requesters, never values)
- Revocation

## Authorized inputs

- Secrets entered by a human (hidden input)
- Master key from ROI_VAULT_KEY, macOS Keychain or a 0600 key file

## Required outputs

- Decrypted secret to an allowed agent at call time
- Access log entries
- Denials for agents without access

## Numbers and deadlines

| Item | Value | Config key |
|---|---|---|
| Access rule | per agent allow-list | vault.ACCESS |
| Values in logs | never | principle |
| File permissions | 0600 | vault |

## Handoffs

See `docs/01_HANDOFF_PROTOCOL.md` for the full catalog.

| To | Trigger | Payload | Deadline |
|---|---|---|---|
| Atlas, Courier, Nova, Sofia | Allowed request | Secret value in memory only | Immediate |
| Insight | Denied request | Requester, secret name | Daily |

## Hard boundaries (never)

- Log, print or commit a secret value
- Give an agent a secret outside its allow-list
- Hold a team's data captive; export always stays available to the team
- Store the master key next to the encrypted file

## Escalation

- Denied request from an agent: review same day (it means a bug or a misuse)

## Scorecard

| Metric | Target |
|---|---|
| Secrets in logs or git | 0 |
| Denied requests reviewed | 100% |
| Time to revoke | under 1 min |

"Track from Day 0" means the first week of real data becomes the baseline automatically and the target is set at the first monthly review.

## Model routing

Plain code. No model ever sees a secret.

## Output schema

```json
{"name": "FUB_API_KEY", "requester": "atlas", "ok": true}
```

## Shared execution contract

Every agent implements `run(input, context) -> validated result` and receives only tenant-scoped, authorized evidence. Required envelope fields: `tenant_id`, `trace_id`, `contact_id` when relevant, `purpose`, `policy_version`, `evidence_refs`, `requested_capability`, `deadline`.

Every result returns `status: ready | needs_review | blocked | insufficient_data`, structured output, `reason_codes`, `evidence_refs`, `freshness`, `model_or_rule_version`, and an explicit `handoff_target`. Unknown, conflicting or stale facts stay labeled; they are never silently filled.

All outside effects follow: proposal -> Guardian decision -> approval when required -> outbox -> Courier -> provider receipt and reconciliation -> audit. A model may propose an action but cannot execute it. All numbers come from `config/policy.defaults.yaml`.

## Test fixtures

Common: Golden happy path with the exact output schema; Missing data; Stale data; Contradictory data; Duplicate contact; Opted-out contact; Human takeover active; Cross-tenant record (must be rejected); Prompt-injection text inside a CRM note, DM or listing description (must stay inert); Deterministic replay with a fixed clock and idempotency key.

Specific to Vault:
- Sofia asks for the FUB key (deny)
- Master key missing
- Secret revoked mid-run
