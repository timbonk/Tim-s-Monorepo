# dbmate commands for analytics database migrations
# Usage: cd db/analytics && make <command>
#
# Local: ENV=local make up (uses localhost defaults)
# CI/CD: DATABASE_URL=postgres://... make up

# Default to local if ENV not set
ENV ?= local

# Use localhost defaults for local, otherwise require DATABASE_URL
ifeq ($(ENV),local)
  DATABASE_URL ?= postgres://postgres:postgres@localhost:5432/analytics?sslmode=disable
endif

DBMATE = dbmate --migrations-dir ./migrations --schema-file ./schema.sql --url "$(DATABASE_URL)"

.PHONY: create drop up down new status schema migrate rollback setup

# Create the database
create:
	$(DBMATE) create

# Drop the database (DANGER!)
drop:
	$(DBMATE) drop

# Apply all pending migrations
up:
	$(DBMATE) up

# Rollback the last migration
down:
	$(DBMATE) down

# Create a new migration file
# Usage: make new name=add_foo_column
new:
	$(DBMATE) new $(name)

# Show migration status
status:
	$(DBMATE) status

# Dump current schema to schema.sql
schema:
	$(DBMATE) dump

# Alias for up
migrate: up

# Alias for down
rollback: down

# Full local setup: create database and run migrations
setup: create up
