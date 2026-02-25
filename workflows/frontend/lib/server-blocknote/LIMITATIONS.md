# Server BlockNote Conversion Limitations

This document describes what is **not compatible** when converting between BlockNote and Markdown using the server schema. These limitations are intentional and tested.

## Markdown → BlockNote

When parsing markdown into BlockNote blocks:

### Silently Dropped Content

The following markdown elements are **silently removed** during parsing because our schema doesn't support them:

| Markdown             | Result           |
| -------------------- | ---------------- |
| `![alt](url)` images | Dropped entirely |
| HTML `<video>` tags  | Dropped          |
| HTML `<audio>` tags  | Dropped          |

**Note:** Plain URLs to media files (`.mp4`, `.mp3`, `.pdf`) remain as text - they're not auto-converted to media blocks, which is the desired behavior.

### Not Converted to Custom Types

The following are intentionally **NOT converted** to mentions or actions:

| Pattern                             | Reason                                    |
| ----------------------------------- | ----------------------------------------- |
| `@name` (no braces)                 | Ambiguous - could be email, social handle |
| `user@example.com`                  | Email address, not a mention              |
| `func(args)`                        | Function with arguments, not an action    |
| `func()` (no braces)                | Missing required `{...}` wrapper          |
| Code blocks containing `{@name}`    | Literal code, not a mention               |
| Inline code containing `{action()}` | Literal code, not an action               |

Only `{@name}` and `{action()}` with the brace wrapper are converted.

## BlockNote → Markdown

When converting BlockNote blocks to markdown:

### Lost Block Types

| Block Type | Result                                     |
| ---------- | ------------------------------------------ |
| `comment`  | Content preserved, becomes plain paragraph |
| `image`    | Not in schema - would error if present     |
| `video`    | Not in schema - would error if present     |
| `audio`    | Not in schema - would error if present     |
| `file`     | Not in schema - would error if present     |

### Lost Block Properties

| Property                        | Result   |
| ------------------------------- | -------- |
| `textColor` (non-default)       | Stripped |
| `backgroundColor` (non-default) | Stripped |
| `textAlignment` (non-left)      | Stripped |
| `isToggleable`                  | Stripped |

### Lost Inline Styles

| Style             | Result                    |
| ----------------- | ------------------------- |
| `underline`       | Stripped (text preserved) |
| `textColor`       | Stripped                  |
| `backgroundColor` | Stripped                  |

### Structural Changes

| Structure                   | Result                            |
| --------------------------- | --------------------------------- |
| Children of non-list blocks | Un-nested (flattened to siblings) |

Only `bulletListItem`, `numberedListItem`, and `checkListItem` can have nested children that survive round-trip.

## Validation

Use `validateForMarkdown()` **before** converting BlockNote → Markdown to catch incompatible content. The validator checks for:

- Forbidden block types (image, video, audio, file)
- Lossy block types (comment, toggleListItem)
- Lossy properties (colors, alignment, toggleable)
- Lossy inline styles (underline, colors)
- Invalid mention/action names
- Children on non-list blocks

## Custom Syntax Reference

| Type    | BlockNote                                           | Markdown   |
| ------- | --------------------------------------------------- | ---------- |
| Mention | `{ type: "mention", props: { mention: "name" } }`   | `{@name}`  |
| Action  | `{ type: "action", props: { actionName: "func" } }` | `{func()}` |

The brace wrapper is required for unambiguous parsing during round-trip conversion.
