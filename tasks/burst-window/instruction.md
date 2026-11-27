An API gateway writes access logs, and we need to find which clients burst the hardest. Write `/app/burst.py`.

Usage:

    python /app/burst.py ACCESS_LOG [--window SECONDS]

Each log line has five space-separated fields:

    <timestamp> <client_id> <method> <path> <status>

- `timestamp` is ISO-8601 with whole seconds and an offset, either `Z` or `+HH:MM` / `-HH:MM` (for example `2026-03-08T01:59:30-08:00`).
- Lines may be in any order, and the same client can log from servers in different time zones.
- Lines that do not have exactly five fields, or whose timestamp or status cannot be parsed, are skipped. Print `skipped N` to stderr, where N is the number of skipped lines (print it even when N is 0).
- Requests with status `429` were already rejected by the limiter and must not be counted. Every other status counts.
- Duplicate lines are separate requests and each one counts.

For every client, find the largest number of counted requests that fall inside any window `[t, t + SECONDS)` (start included, end excluded; `SECONDS` defaults to `60`). Also report `window_start`: the earliest instant `t` at which that maximum is reached, where `t` is the time of one of the client's counted requests, written in UTC as `YYYY-MM-DDTHH:MM:SSZ`.

Print CSV to stdout with the header `client,max_requests,window_start`, one row per client that has at least one counted request, sorted by `max_requests` descending, then `client` ascending. Exit with status 0.
