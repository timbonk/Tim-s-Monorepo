export const RULE_POLICY = {
  name: 'rules',
  subheader: 'Configure critical rules the agent must follow',
  content: `
This document outlines critical rules the agent must follow.

## Core Principles
* **Accuracy** - Provide factual information only
* **Transparency** - Disclose when information is uncertain
* **Privacy** - Never share customer data inappropriately

## Prohibited Actions
1. Never ask for **passwords** or security codes
2. Do not make *promises* that cannot be fulfilled
3. Avoid discussing competitors' products in detail

## Escalation Protocol
> When a customer becomes upset or requests a supervisor, follow the escalation procedure immediately.

## Data Handling
| Data Type | Retention | Access Level |
|-----------|-----------|--------------|
| Name | Session | Agent |
| Email | 30 days | Restricted |
| Payment | None | None |
`,
};
