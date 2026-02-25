# CLAUDE.md

## Project Tooling

- **Package Manager**: Use `yarn`, not `npm`
- **Test Runner**: Use `vitest` (run with `npx vitest run`), not `npm test`

## TypeScript Guidelines

### Type Safety Rules

**🚨 CRITICAL: ABSOLUTELY NO TYPE CASTS WITHOUT EXPRESS PERMISSION 🚨**

**YOU ARE STRICTLY FORBIDDEN from using any of the following without explicit user approval:**

- `(foo as any).bar()` - ANY casts are BANNED
- `foo as SomeType` - Type assertions are BANNED
- `// @ts-ignore` - Suppressing errors is BANNED
- `(obj as any)` - Converting to any is BANNED
- Any form of `as` casting that bypasses type checking

**If you encounter a TypeScript error, you MUST:**

1. Fix the underlying type mismatch properly
2. Install correct type definitions if missing
3. Create proper interfaces or union types
4. **ASK THE USER FOR EXPLICIT PERMISSION** before using any type assertions

**❌ ABSOLUTELY FORBIDDEN - THESE WILL BE REJECTED:**

```typescript
// ❌ BANNED - Never write these
(res as any).clearCookie(cookie);
(req as any).raw.get(name);
req as CustomRequest;
response as Express.Response;
// @ts-ignore
someFunction();
```

**✅ CORRECT APPROACHES:**

```typescript
// ✅ GOOD - Proper interface extension
interface CustomResponse extends Response {
  clearCookie(name: string): void;
}

// ✅ GOOD - Union types
function handleRequest(req: ExpressRequest | GraphQLRequest): void {
  // Handle both types properly
}

// ✅ GOOD - Install correct types
npm install @types/some-package

// ✅ GOOD - Ask user for permission first
// "I need to cast X to Y because of Z. Is this acceptable?"
```

**ZERO TOLERANCE POLICY: Type casts without permission will be immediately rejected. When in doubt, ask the user first.**

### Type-Only Imports

**Always use `import type` for type-only imports.** This project uses `verbatimModuleSyntax` in tsconfig, which requires explicit type-only imports.

```typescript
// ✅ GOOD - Type-only import
import type { UserIface, ConfigIface } from './types.js';

// ✅ GOOD - Mixed import (values and types)
import { someFunction } from './utils.js';
import type { SomeTypeIface } from './utils.js';

// ✅ GOOD - Re-exporting types
export type { UserIface, ConfigIface } from './types.js';

// ❌ BAD - Regular import for types
import { UserIface, ConfigIface } from './types.js';

// ❌ BAD - Regular re-export for types
export { UserIface, ConfigIface } from './types.js';
```

### TODO Management

**Always leave specific TODOs when skipping functionality or simplifying implementations.**

TODOs must include:

- What was skipped/simplified
- Why it was skipped
- What needs to be done to complete it

**Always add TODOs for mock implementations to make them easy to find with grep.**

```typescript
// ✅ GOOD - Specific TODO with context
// TODO: Add cookie clearing for invalid auth tokens - need to figure out how to access Express response in graphql-http context function

// ✅ GOOD - TODO for mock implementation
// TODO: Replace mock settings data with actual database query to user_settings table

// ❌ BAD - Vague TODO
// TODO: Fix auth

// ❌ BAD - Mock implementation without TODO
return {
  theme: 'LIGHT',
  notifications: true,
};
```

### Database Rules

**Always use RETURNING \* for single table operations: When inserting, updating, or deleting from a single table, always return the full row with RETURNING \*.**

Single-column optimizations like `RETURNING id` are not worth the complexity and limit flexibility.

```sql
-- ✅ GOOD - Return full row for single table operations
INSERT INTO kyc.applications (...) VALUES (...) RETURNING *;
UPDATE auth.customers SET name = $1 WHERE id = $2 RETURNING *;
DELETE FROM temp_records WHERE id = $1 RETURNING *;

-- ❌ BAD - Micro-optimizations that limit flexibility
INSERT INTO kyc.applications (...) VALUES (...) RETURNING id;
UPDATE auth.customers SET name = $1 WHERE id = $2 RETURNING id, name;
```

**No CHECK Constraints for Enums: Do not use CHECK constraints to enforce enum values in database schema.**

Enum validation should be enforced at the application level, not the database level. This allows for easier enum changes without requiring database migrations.

```sql
-- ❌ BAD - No CHECK constraints for enums
status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'submitted', 'approved'))

-- ✅ GOOD - Just the column without enum validation
status TEXT NOT NULL DEFAULT 'draft'
```

### Primary DB (Django) Table Naming

The Primary database is a Django database. Django generates table names as `{app_label}_{modelnamelowercase}` (e.g., app `credentials` + model `TeamSecret` → table `credentials_teamsecret`).

DAL types in `src/dal/psql/Primary/` are organized by Django app label — one file per app (e.g., `Credentials.ts`). The barrel file `Primary/index.ts` re-exports each app as a namespace.

Access pattern: `dalPsql.Primary.Credentials.TeamSecretIface`, `dalPsql.Primary.Credentials.SecretStatus`.

### Code Style Rules

**Interface Naming Convention: All interfaces must end with `Iface`.**

```typescript
// ✅ GOOD - Interface ends with Iface
interface UserIface {
  name: string;
  age: number;
}

interface CreateUserArgsIface {
  name: string;
  email: string;
}

interface CreateUserResponseIface {
  id: string;
  name: string;
}

// ❌ BAD - Missing Iface suffix
interface User {
  name: string;
  age: number;
}

interface CreateUserRequest {
  name: string;
  email: string;
}
```

**Namespace Import Pattern: Always import internal modules (clients, pipelines, DAL) as a namespace, not with destructured imports.**

This keeps call sites explicit about where things come from (e.g., `VaultClient.getSecret(...)` instead of a bare `getSecret(...)`) and makes it easy to distinguish between local helpers and external calls.

```typescript
// ✅ GOOD - Namespace imports for internal modules
import * as VaultClient from 'src/clients/vault/index.js';
import * as dalPsql from 'src/dal/psql';

VaultClient.getSecret('MY_SECRET');
const status: dalPsql.Kyc.ApplicationStatus = dalPsql.Kyc.ApplicationStatus.Approved;

// ❌ BAD - Destructured imports from internal modules
import { getSecret } from 'src/clients/vault/index.js';
import { ApplicationStatus } from 'src/dal/psql/Kyc';
```

**Database Table Interface Naming: Table interfaces should use simple names without schema prefixes since they're in namespaced modules.**

```typescript
// ✅ GOOD - Simple table interface names within namespaced modules
// In src/dal/psql/Kyc.ts
export interface ApplicationIface {  // For kyc.applications table
  id: string;
  customer_id: string;
  status: string;
}

export interface DocumentIface {  // For kyc.documents table
  id: string;
  application_id: string;
  document_type: string;
}

// In src/dal/psql/Auth.ts
export interface CustomerIface {  // For auth.customers table
  id: string;
  email: string;
  created_at: Date;
}

// ❌ BAD - Redundant schema prefixes in interface names
export interface ApplicationIface {  // Already in Kyc module
  id: string;
  customer_id: string;
}

export interface AuthCustomerIface {  // Already in Auth module
  id: string;
  email: string;
}
```

**Non-Table Interface Export Rules: Interfaces that don't represent database tables should either be unexported or clearly differentiated.**

```typescript
// ✅ GOOD - Non-table interfaces with clear differentiation
export interface CreateApplicationArgsIface {  // API argument interface
  customer_id: string;
  document_urls: string[];
}

export interface ApplicationSummaryIface {  // View/computed interface
  id: string;
  status: string;
  document_count: number;
}

// ✅ GOOD - Internal interfaces not exported
interface ValidationResultIface {  // Internal helper interface
  isValid: boolean;
  errors: string[];
}

// ✅ GOOD - Enums are always fine to export
export enum ApplicationStatus {
  Draft = 'draft',
  Submitted = 'submitted',
  Approved = 'approved',
}

// ❌ BAD - Non-table interface that could be confused with table
export interface ApplicationIface {  // Ambiguous - is this the table or something else?
  computed_field: string;
  helper_data: any;
}
```

**Functions with more than 3 parameters, or with optional parameters, must use an interface.**

When a function would take more than 3 positional parameters, or has any optional parameters, group them into an `Iface` instead. This improves readability at call sites, makes future additions non-breaking, and avoids ambiguity with positional optional args.

```typescript
// ✅ GOOD - Interface for many parameters
interface CreateSipCredentialArgsIface {
  credentialListSid: string;
  username: string;
  password: string;
}

export const createSipCredential = async (args: CreateSipCredentialArgsIface) => {
  // ...
};

// ✅ GOOD - Interface for optional parameters
interface FetchUserMetadataByUserIdArgsIface {
  userId: string;
  includeOrgs?: boolean;
}

export const fetchUserMetadataByUserId = async (args: FetchUserMetadataByUserIdArgsIface) => {
  // ...
};

// ❌ BAD - Too many positional parameters
export const createSipCredential = async (
  credentialListSid: string,
  username: string,
  password: string,
  accountSid?: string,
) => {
  // ...
};

// ❌ BAD - Positional optional parameter
export const fetchUserMetadataByUserId = async (
  userId: string,
  includeOrgs?: boolean,
) => {
  // ...
};
```

**Use consistent arrow function syntax for all function declarations.**

```typescript
// ✅ GOOD - Consistent arrow functions
export const createContext = async (req: Request): Promise<GraphQLContext> => {
  // ...
};

const helper = (data: string): string => {
  return data.toUpperCase();
};

// ❌ BAD - Mixed function declaration styles
export async function createContext(req: Request): Promise<GraphQLContext> {
  // ...
}

function helper(data: string): string {
  return data.toUpperCase();
}
```

**Type union order should always place the actual type before null.**

```typescript
// ✅ GOOD - Type before null
type UserId = string | null;
interface UserIface {
  name: string | null;
  age: number | null;
}

// ❌ BAD - null before type
type UserId = null | string;
interface UserIface {
  name: null | string;
  age: null | number;
}
```

**Use nullish coalescing (`??`) instead of logical OR (`||`) when dealing with null/undefined values.**

```typescript
// ✅ GOOD - Nullish coalescing for null/undefined
const value = someValue ?? 'default';
const result = data?.field ?? fallback;
const count = user.loginCount ?? 0;

// ❌ BAD - Logical OR can give unexpected results
const value = someValue || 'default'; // false, 0, '' would use default
const count = user.loginCount || 0; // 0 would become 0 anyway, but misleading
```

**Use explicit null/undefined checks instead of implicit falsy checks.**

```typescript
// ✅ GOOD - Explicit null/undefined checks
if (args.something != null) {
  // handle when something exists
}

if (customer.birthday_at == null) {
  // handle when birthday is null/undefined
}

if (applications.length === 0) {
  // handle empty array
}

// ❌ BAD - Implicit falsy checks (except for booleans)
if (!args.something) {
  // This also catches '', 0, false which may not be intended
}

if (!customer.birthday_at) {
  // Unclear if checking for null/undefined or any falsy value
}

// Exception: Boolean checks are fine
if (!isValid) {
  // This is fine for actual boolean values
}
```

**Never use empty strings or other falsy values as sentinel values.**

```typescript
// ✅ GOOD - Use null explicitly for "not set" or "not applicable"
let aggregation: string | null;

switch (timeRange) {
  case '5M':
    aggregation = null; // No aggregation needed
    break;
  case '1H':
    aggregation = 'toStartOfMinute(timestamp)';
    break;
}

if (aggregation != null) {
  // Use aggregation
}

// ❌ BAD - Using empty string as sentinel value
let aggregation: string;

switch (timeRange) {
  case '5M':
    aggregation = ''; // Using empty string to mean "no aggregation"
    break;
  case '1H':
    aggregation = 'toStartOfMinute(timestamp)';
    break;
}

if (aggregation) { // Relies on empty string being falsy
  // Use aggregation
}

// ❌ BAD - Using 0 or -1 as sentinel values when null is clearer
const NOT_FOUND = -1; // Should use null/undefined instead
```

**Use `Record<K, V>` for object types with index signatures or dictionary-like structures.**

```typescript
// ✅ GOOD - Using Record for dictionaries
type CookieDict = Record<string, string | null>;
const domainMap: Record<Environment, string> = {
  [Environment.Development]: 'dev.example.com',
  [Environment.Staging]: 'staging.example.com',
  [Environment.Production]: 'example.com',
};

// ❌ BAD - Using interface with index signature
interface CookieDict {
  [key: string]: string | null;
}

// ❌ BAD - Not specifying type for enum-keyed objects
const domainMap = {
  [Environment.Development]: 'dev.example.com',
  [Environment.Staging]: 'staging.example.com',
  [Environment.Production]: 'example.com',
};
```

**Never call `.json()` directly on fetch responses. Always parse text first, then JSON.parse separately.**

This ensures we can see and log the raw response body when JSON parsing fails, rather than getting an opaque parse error.

```typescript
// ✅ GOOD - Parse text first, then JSON.parse with error handling
const text = await response.text();
let data: SomeResponseIface;
try {
  data = JSON.parse(text) as SomeResponseIface;
} catch {
  logger.error({ responseBody: text }, 'endpoint returned invalid JSON');
  throw new Error(`Endpoint returned invalid JSON: ${text}`);
}

// ❌ BAD - .json() hides the raw response on parse failure
const data = (await response.json()) as SomeResponseIface;
```

**Use Zod to validate response shapes from external API clients that use raw `fetch`.**

When building clients that call external APIs via raw `fetch`, define Zod schemas for all response shapes and validate with `.parse()`. This catches unexpected API changes at runtime with clear error messages instead of silent data corruption.

When using an official SDK (e.g., `twilio`, `@slack/web-api`), the SDK handles response parsing and typing — Zod validation is not needed.

```typescript
// ✅ GOOD - Zod schema validates raw fetch response
import { z } from 'zod';

const UserResponseSchema = z.object({
  id: z.string(),
  email: z.string(),
  role: z.union([z.literal('admin'), z.literal('user')]),
});

const text = await response.text();
const json = parseJsonResponse(text, 'Users API');
const data = UserResponseSchema.parse(json);

// ✅ GOOD - SDK handles response parsing, no Zod needed
const trunk = await sdk.trunking.v1.trunks.create({ friendlyName: 'My Trunk' });

// ❌ BAD - Trusting external API shape with only a type assertion
const data = JSON.parse(text) as UserResponseIface;
```

**No decorative separator comments. Use plain section comments.**

```typescript
// ✅ GOOD
// Helpers

// ❌ BAD
// ── Helpers ────────────────────────────────────────
// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
```

**All files must end with a trailing newline.**

This ensures consistent file formatting and avoids issues with version control and text editors.

```typescript
// ✅ GOOD - File ends with newline
export const someFunction = () => {
  return 'hello';
};
// <- newline here

// ❌ BAD - No trailing newline
export const someFunction = () => {
  return 'hello';
}; // <- no newline here
```
