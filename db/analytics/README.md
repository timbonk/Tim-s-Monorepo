# Analytics PostgreSQL Database

Database migrations for the analytics PostgreSQL database using [dbmate](https://github.com/amacneil/dbmate).

This database is the source of truth for conversation analytics with CDC to ClickHouse for real-time analytics.

## Architecture

This database is **separate** from the Django `giga_support` database:

| Environment | Django DB | Analytics DB |
|-------------|-----------|------------------|
| Local | `giga_support` on localhost | `analytics` on localhost |
| Dev/Prod | Separate PostgreSQL | PlanetScale (with CDC to ClickHouse) |

## Prerequisites

Install dbmate: https://github.com/amacneil/dbmate#installation
```bash
# macOS
brew install dbmate
```

## Local Setup

```bash
cd db/analytics

# Create database and run migrations (uses localhost defaults)
make setup

# Or step by step:
make create   # Creates 'analytics' database
make up       # Applies migrations
```

Default local connection: `postgres://postgres:postgres@localhost:5432/analytics`

## Commands

```bash
make create    # Create the database
make up        # Apply pending migrations
make down      # Rollback last migration
make status    # Show migration status
make new name=add_indexes  # Create new migration
make schema    # Dump schema to schema.sql
make setup     # Create DB + run migrations (local quickstart)
```

## CI/CD Usage

For non-local environments, provide `DATABASE_URL`:

```bash
# GitHub Actions / deployment scripts
DATABASE_URL="postgres://user:pass@host:5432/analytics" make up
```

## Schema Overview

Initial migration creates 6 tables (no indexes for fast bulk COPY):

| Table | Relationship | Description |
|-------|--------------|-------------|
| `conversations` | - | Core conversation data |
| `analyses` | 1:1 | AI-generated analysis |
| `messages` | 1:N | Individual messages |
| `custom_fields` | 1:N (EAV) | Conversation-level custom fields |
| `message_custom_fields` | 1:N (EAV) | Message-level custom fields |
| `code_executions` | 1:N | Tool execution logs |

## Future Migrations

After bulk data import:
1. `add_indexes.sql` - Performance indexes
2. `add_updated_at_trigger.sql` - Auto timestamp updates
3. `enable_rls.sql` - Row-Level Security
