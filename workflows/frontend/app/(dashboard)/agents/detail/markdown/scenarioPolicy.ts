export const SCENARIO_POLICY = {
  name: 'examples',
  subheader: 'Outline specific scenarios for the agent to follow',
  content: `
This document outlines how to handle frequent customer scenarios.

## Account Access Issues
- **Password reset**: Guide customer through the self-service reset process
- **Account lockout**: Verify identity using approved questions:
  1. Last four digits of registered phone
  2. Date of birth
  3. Recent transaction (if applicable)

## Product Information Requests
> Always check the latest product catalog before providing specific details.

## Complaint Handling
* Listen actively and **acknowledge** the customer's frustration
* Avoid defensive language or making excuses
* Offer *specific solutions* rather than generic responses

## Technical Troubleshooting
Step 1: Identify the specific error message
Step 2: Ask about recent changes to their system
Step 3: Guide through basic troubleshooting steps
Step 4: Escalate to technical support if unresolved

`,
};
