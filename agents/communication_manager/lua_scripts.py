"""
Lua scripts for Redis operations in chat queue processing.

These scripts ensure atomic operations for critical state transitions,
preventing race conditions in distributed queue processing.
"""

# Lua script: Atomically refresh lock TTL only if we own it
# KEYS[1] = lock key
# ARGV[1] = expected lease_token (plain string)
# ARGV[2] = TTL in seconds
# Returns: 1 if refreshed, 0 if not owner or missing
REFRESH_LOCK_SCRIPT = """
local current = redis.call('GET', KEYS[1])
if current ~= ARGV[1] then
    return 0
end
redis.call('EXPIRE', KEYS[1], ARGV[2])
return 1
"""

# Lua script: Atomically delete lock only if we own it
# KEYS[1] = lock key
# ARGV[1] = expected lease_token (plain string)
# Returns: 1 if deleted, 0 if not owner or missing
DELETE_LOCK_IF_OWNER_SCRIPT = """
local current = redis.call('GET', KEYS[1])
if current ~= ARGV[1] then
    return 0
end
redis.call('DEL', KEYS[1])
return 1
"""

# Lua script: Atomically claim session and track processing
# KEYS[1] = active_convs key (LIST)
# KEYS[2] = processing key (SET)
# Returns: session_key if found, nil if queue empty
CLAIM_AND_TRACK_SCRIPT = """
local session_key = redis.call('LPOP', KEYS[1])
if session_key then
    redis.call('SADD', KEYS[2], session_key)
    return session_key
end
return nil
"""

# Lua script: Atomically move session from processing set back to active queue
# KEYS[1] = processing key (SET)
# KEYS[2] = active_convs key (LIST)
# ARGV[1] = session_key
# Returns: 1 if requeued, 0 if session wasn't in processing set
REQUEUE_SESSION_SCRIPT = """
local removed = redis.call('SREM', KEYS[1], ARGV[1])
if removed == 1 then
    redis.call('RPUSH', KEYS[2], ARGV[1])
    return 1
end
return 0
"""

# Lua script: Atomically check idempotency and enqueue message
# KEYS[1] = enqueued_key (idempotency marker)
# KEYS[2] = job_key (message payload storage)
# KEYS[3] = queue_key (session ZSET)
# KEYS[4] = active_key (org work queue LIST)
# ARGV[1] = payload JSON string
# ARGV[2] = JOB_TTL (seconds)
# ARGV[3] = msg_id
# ARGV[4] = timestamp (score for ZSET)
# ARGV[5] = session_key
# ARGV[6] = ENQUEUED_TTL (seconds)
# Returns: 1 if enqueued, 0 if duplicate (already enqueued)
CHECK_AND_ENQUEUE_SCRIPT = """
-- Check if already enqueued
if redis.call('EXISTS', KEYS[1]) == 1 then
    return 0
end

-- Atomically enqueue message
redis.call('SET', KEYS[2], ARGV[1], 'EX', ARGV[2], 'NX')
redis.call('ZADD', KEYS[3], 'NX', ARGV[4], ARGV[3])
redis.call('RPUSH', KEYS[4], ARGV[5])
redis.call('SET', KEYS[1], '1', 'EX', ARGV[6])

return 1
"""

