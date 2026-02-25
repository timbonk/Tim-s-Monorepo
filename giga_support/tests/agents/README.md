Agents Service Tests – Status and Next Steps

Scope
- Service-level tests for `agents.services.AgentService` (no network / DB-only with stubs).
- Focus on deep-copy semantics, draft/live invariants, and relationship integrity.

Covered
- create_agent_from_version
  - Voice clone (happy path): copies voice_config, actions, reasoning, transfers; version increments.
  - Parity check: bulletproof equality for scalar fields, VoiceConfig, and policy content.
- copy_agent_to_draft
  - Replaces canonical draft; enforces a single draft with version 0.0; updates user_logs.
  - Parity + relationship copy (actions, transfers); guardrails for draft inputs.
- duplicate_agent
  - Same-type (VOICE): new template + v0.0 agent, parity + relationship copy.
  - Name collision: raises `ValueError`.
  - Type conversion: CHAT→VOICE (proper identity_config + default voice_id), VOICE→CHAT (chat_settings exists, no voice_config).
- make_agent_live
  - Happy path: sets live_version, updates user_logs, resets policy status to NONE, creates changelog.
  - Clears draft approvals when different agent goes live.
  - Approval validation: blocks unapproved agents, allows fully approved agents.
  - Guardrails: prevents already-live agents from being published.

Fixtures & Stubs
- Factory fixtures: `make_template`, `make_agent`, `attach_actions`, `attach_reasoning`, `link_transfer`.
- Parity helpers: `mutate_agent_for_parity`, `assert_agent_parity` (auto-detects missing copy on new fields).
- Autouse stub: patches mapping fetch to avoid internal HTTP during Agent creation.

Run Locally
- Unit tests: `ENV=local pytest -q tests/agents`
- Coverage (agents only): `ENV=local pytest -q --cov=agents --cov-report=term-missing tests/agents`
- Optional: add a `.coveragerc` to omit migrations from coverage.

Next Targets
- create_agent_from_version
  - Version collision should raise `ValueError`.
  - CHAT clone: parity for `chat_settings.realtime_variable_sync`.
  - Copy of `agent_approvals` (votes) to new version; assert equality.
- copy_agent_to_draft
  - Approvals parity (`agent_approvals`).
  - CHAT parity (chat_settings flag).
- duplicate_agent
  - Template-level parity: `description`, `boosted_words`, `recording_config`, `team_id` copied to new template.
  - CHAT→CHAT parity for `chat_settings`.
- Phase 2
  - create_new_version: commit_message persisted; publish path uses draft approvals.
  - update_agent: only canonical draft; block on `policies.system_prompt_status=PROCESSING`.

