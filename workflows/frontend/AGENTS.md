# Frontend Agent Instructions

Violations of these rules are not allowed.

## Code Quality

All code you write or modify must pass ESLint and Prettier without any warnings or errors.
Check mentally against `.eslintrc.json` before finishing — this includes: import order, unused imports, banned imports, barrel-only imports, `any` types, React scope, duplicate imports, and import boundaries.

## Banned Components

Never use the `Box` component

## Styling

- Prefer local/co-located styles in the same feature/component area.
- If using vanilla-extract, use `style()` from `@/packages/styles/style.css`.
- Import design tokens and typed token aliases from `@/packages/styles/tokens.css`.
- Apply classes via `className` when possible.
- Never use inline styles for static styling.
- Use a `style` object only for truly dynamic runtime values (e.g. values unknown at build time), and only on native or non-memo elements.

## Design Tokens in Styles

Always use token values from `tokens.*` imported from `@/packages/styles/tokens.css`. Never use raw strings or numbers for values that have a token equivalent.

- All props — including token-typed ones like `Color`, `Space`, `Radius` — must use `tokens.*` (e.g. `tokens.colors['surface/default']`, `tokens.spacing.x9`).
- For CSS properties that accept arbitrary strings (e.g. `boxShadow`, `transition`, `filter`), interpolate `tokens.*` values instead of hardcoding raw values.

```ts
// button.css.ts
import { style } from '@/packages/styles/style.css';
import { tokens } from '@/packages/styles/tokens.css';

export const root = style({
  display: 'flex',
  padding: tokens.spacing.x9,
  background: tokens.colors.base1,
  boxShadow: `0 0 0 2px ${tokens.colors.brand9}`,
});
```

## TypeScript

- Avoid `as` type assertions unless no type-safe alternative exists.
- Prefer type inference over explicit annotation when the type is obvious.

## Component and Definition Reuse

Before creating any component, utility, helper function, keyframe, or other reusable definition, search `packages/` and subfolders first.

This applies to everything — not just components:

- Sort/filter/transform functions → check `packages/utils/`
- Data utilities and formatters → check `packages/utils/`
- Keyframe animations → check `packages/styles/keyframes.css.ts`
- Style helpers → check `packages/styles/`
- Type definitions → check `packages/types/`
- Asset references → check `packages/assets/`

Rules:

- If it exists, use it. Never recreate it.
- If the needed feature is partially covered, extend the existing definition rather than creating a new one.
- **Failure condition**: if a reusable definition exists but is not used, stop and fix the usage instead of creating a new one.
- If nothing suitable exists, add the definition to the correct `packages/` subfolder — not locally in the component or page file.
- Only use `packages/tempai` as a fallback if the correct `packages/` location is unclear or the definition needs review before placement.
  - Must be minimal and replaceable by a `packages/` version later.
  - Temporary definitions exist only until reviewed and moved into `packages/`.

## File Naming

- Name component files after the component: `Button/Button.tsx`, not `Button/index.tsx`.
- Co-locate styles and stories alongside the component file:
  - Styles: `Button/Button.css.ts`
  - Stories: `Button/Button.stories.tsx`
- Use `index.ts` / `index.tsx` only as a barrel file to re-export from the folder. Never put component implementation in an index file.

## Allowed Folders

`packages/types`, `packages/assets`, `packages/utils`, `packages/ui`, `packages/tempai`,
`app/shared`, `app/entities`, `app/(dashboard)`.
Do not create new root-level folders.
