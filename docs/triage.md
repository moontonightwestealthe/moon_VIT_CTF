# Bug triage (Phase F)

Run on 2026-11-22 against branch `redesign-and-triage`. 90 checks: 57 passed, 29 failed and were fixed (each with a regression test), 4 need a manual browser check.

Every fix has a test in `tests/test_triage_t1.py` … `tests/test_triage_t5.py`. The full suite passes. F3 (server error sweep): no tracebacks in the app container log after the fixes.

Also fixed outside the checklist: Socket.IO now uses the gevent-websocket worker (`gunicorn.conf.py`), so live updates use websockets instead of falling back to polling.

## Auth, session and security

| Area | Check | Result | Severity | Note |
| --- | --- | --- | --- | --- |
| Auth & session | Sign-in preserves a local `next` and rejects external destinations | pass | - | Flask tests cover the original query string and the redirects after the mocked Google sign-in. |
| Auth & session | Deactivated users lose access on the next request | pass | - | An admin deactivates the player while the player's session is active. The player's next protected request returns 401. |
| Auth & session | Logout clears the session and Back protects signed-in data | fail→fixed | medium | Authenticated reads send `Cache-Control: no-store` (`app.py:103`). Jinja and React hide pages when the browser caches them for history navigation and reload on restore (`static/js/app.js:33`, `frontend/src/context/AuthContext.jsx:24`). Flask covers logout, cache headers, and denied re-requests. Browser Back still needs manual verification. |
| Auth & session | Every `/admin/*` route denies players | pass | - | The test walks the registered admin routes, including JSON APIs, with a valid player CSRF token. |
| Auth & session | `/api/session` exposes only the signed-in identity | pass | - | Independent player, admin, and anonymous clients request session data with another user's ID in the query. |
| Security spot checks | Every POST, PUT, and DELETE route rejects missing CSRF | pass | - | One parametrised Flask test walks `app.url_map` for both player and admin sessions without sending a token. |
| Security spot checks | Challenge descriptions and notification bodies render as text | manual | - | Flask tests confirm Jinja escaping and the JSON payloads. Source inspection confirms React text interpolation and legacy notification `textContent`. Live rendering still needs manual verification. |
| Security spot checks | Decide whether `/scoreboard/api/stats` requires sign-in | fail→fixed | low | Require sign-in (`routes/scoreboard.py:88`). The scoreboard already requires sign-in, and the API exposes extra counts including registered accounts, submissions, and challenge categories. |
| Security spot checks | HTML and SVG challenge files download as attachments | pass | - | Flask tests check `Content-Disposition`, the MIME type, and `nosniff` for both roles. |

## Flag submission and scoring

| Area | Check | Result | Severity | Note |
| --- | --- | --- | --- | --- |
| Flag submission | Correct, incorrect, trimmed, case-insensitive, regex, and multiple flags | pass | - | Player and admin flag tests cover all cases. |
| Flag submission | Attempt cap and remaining count | pass | - | Two failed attempts exhaust the cap and block a subsequent correct flag. |
| Flag submission | Rate limit message | pass | - | The eleventh attempt returns 429 with the rate limit message. |
| Flag submission | Five concurrent submissions | pass | - | Five Flask clients in parallel exercise the fakeredis lock and produce one solve. |
| Flag submission | First branch unlock, exploration without points, and repeated exploration | fail→fixed | high | A second submit on a solved branching challenge now returns 400 and leaves exploration to its own route (`routes/challenges.py:346`). |
| Flag submission | First solve when another flag already unlocked the target | fail→fixed | critical | The solve and points are saved with the original unlock intact (`routes/challenges.py:476`). |
| Scoring | Static, logarithmic, and parabolic points after one, two, and many solves | pass | - | Catalog and standings agree at each count, including the minimum. |
| Scoring | First-blood bonus for static and dynamic challenges | pass | - | One bonus per challenge, retained after dynamic decay. |
| Scoring | Hint costs and positive and negative adjustments | pass | - | Profile, activity, and standings reflect the deductions and adjustments. |
| Scoring | Score parity in profile, header pill, standings, admin Users, and admin activity | pass | - | Flask verifies both APIs and the rendered HTML, including the fallback header pill. React rendering is manual. |
| Scoring | Delete a challenge with solves and paid hints, then refresh standings | fail→fixed | critical | Deletion clears hint unlocks so their costs disappear from the recalculated scores (`routes/admin.py:820`). |
| Scoring | Earlier last solve breaks a tie | fail→fixed | critical | Ranking uses the last challenge solve even after score adjustments (`services/scoring.py:128`). |

## Visibility, hints, scoreboard and notifications

| Area | Check | Result | Severity | Note |
| --- | --- | --- | --- | --- |
| Challenges & visibility | Hidden, disabled, prerequisite-locked and flag-locked challenges stay out of the player catalog, detail, hints, files and container APIs | fail→fixed | critical | Unpublished challenges now use the same visibility rule on direct routes (`models/challenge.py:168`). Container status and the running-instance list enforce challenge access (`routes/container.py:136`, `routes/container.py:168`). |
| Challenges & visibility | ACT toggle controls grouping and gating, and solving an ACT unlock challenge reveals the next ACT | fail→fixed | critical | Direct endpoints now enforce ACT access (`models/challenge.py:168)). React uses the catalog toggle to choose groups (`frontend/src/pages/Challenges.jsx:94`). Tested the catalog transition and Flask-rendered grouping. React rendering remains manual. |
| Challenges & visibility | Upcoming, paused and ended events show the player status banner, refuse submit, hints and container start, and allow admin preview | fail→fixed | critical | Legacy challenge detail now returns players to the event status page (`routes/challenges.py:129`). React lets admins see their returned catalog during inactive events (`frontend/src/pages/Challenges.jsx:72`). Tested the status banners through Flask. React rendering remains manual. |
| Hints | Enforce the prerequisite and refuse a duplicate unlock | pass | - | Verified the prerequisite, duplicate refusal and single points charge through the player routes. |
| Hints | Unlock a free hint and withhold content from player JSON until unlock | pass | - | Checked both hint lists, the zero-point unlock and admin preview without a purchase. |
| Scoreboard | Toggle visibility, emit live and refresh React without a reload | manual | - | Flask tests verified both visibility states, the admin bypass and the exact socket emits. React refresh without reload remains manual. |
| Scoreboard | Keep the player snapshot while admins see live standings, then restore live scores on unfreeze | pass | - | Froze through the admin form, submitted a player solve and checked snapshot, live score and socket room. |
| Scoreboard | Show nearby ranks beyond the top 100 | pass | - | The participant at rank 106 receives nearby rows 104–106. |
| Scoreboard | Exclude admins and keep admin flag checks out of solves | pass | - | Admin flag test produced no solve or socket emit. Both roles saw participant-only standings. |
| Notifications | Deliver and delete live, count unread, mark read and toggle sound | fail→fixed | high | Deleting a read announcement clears its read records on model-created databases (`routes/notifications.py:76`). Verified unread state per account and mocked delivery and deletion emits with both sound settings. Browser updates and audible playback remain manual. |

## Containers

| Area | Check | Result | Severity | Note |
| --- | --- | --- | --- | --- |
| Containers | Start and stop | pass | - | Player and admin each manage their own instance. |
| Containers | Restart and revert cooldown message | fail→fixed | high | The replacement keeps the revert timestamp, and a second quick restart is refused before Docker removal. `services/container_manager.py:234`, `services/container_manager.py:500` |
| Containers | Expiry auto-cleanup | pass | - | The reconciliation worker removes the expired container and releases its slot. |
| Containers | Auto-stop on player solve | pass | - | A solve stops the player's instance even during the revert cooldown. |
| Containers | Auto-stop disabled on player solve | fail→fixed | medium | The solve route respects the Docker setting. `routes/challenges.py:423` |
| Containers | Admin flag test | pass | - | An admin test leaves the container running and creates no solve. |
| Containers | Per-user limit | pass | - | A second challenge is refused while the player's slot is occupied. |
| Containers | Global limit | pass | - | A player instance counts toward capacity for an admin start. |
| Containers | Port range exhaustion message | fail→fixed | medium | Start reports exhausted ports and selects from all free ports. `services/container_manager.py:210`, `services/container_manager.py:664` |
| Containers | Reconciliation after an external kill | pass | - | Exited and missing Docker containers are marked stopped. |
| Containers | Bind address and connection host | pass | - | Docker uses `CHALLENGE_BIND_ADDRESS` for publication. Connection info uses the request host for local Docker and the configured host for remote Docker. |
| Containers | Dynamic flag in `FLAG` | pass | - | The environment value is accepted by the submit route without a flag file. |
| Containers | Dynamic flag at `docker_flag_path` | pass | - | The archive sent to Docker contains the accepted flag at the configured path. |

## Admin functions

| Area | Check | Result | Severity | Note |
| --- | --- | --- | --- | --- |
| Challenges | Create | fail→fixed | medium | Refresh platform stats after creation. `routes/admin.py:327` |
| Challenges | Edit | fail→fixed | medium | Refresh platform stats and standings after edits. `routes/admin.py:753` |
| Challenges | Delete | fail→fixed | medium | Refresh platform stats alongside standings. `routes/admin.py:889` |
| Attachments | Upload file | pass | - | File row and bytes persisted and were downloadable by the player. |
| Attachments | Delete file | fail→fixed | medium | Remove the stored URL alongside the file and its row. `routes/admin.py:916` |
| Attachments | Upload image | pass | - | Image row and bytes persisted and were downloadable by the player. |
| Attachments | Delete image | fail→fixed | medium | Remove the stored image URL alongside the file and its row. `routes/admin.py:916` |
| Flags | Add additional flag | pass | - | Flag persisted through the challenge edit form. |
| Flags | Delete additional flag | fail→fixed | high | Detach historical solves before dropping the flag and preserve their points. `routes/admin.py:958` |
| Hints | Add | pass | - | Content, cost, and order persisted. |
| Hints | Edit | pass | - | Updated content and cost persisted. |
| Hints | Reorder | pass | - | Both positions persisted. |
| Hints | Delete | fail→fixed | critical | Refresh standings and user scores when deletion removes paid unlocks. `routes/admin.py:1526` |
| Branching | Add prerequisite | fail→fixed | medium | Refresh platform stats after the target becomes hidden. `routes/admin.py:1729` |
| Branching | Delete prerequisite | pass | - | Prerequisite disappeared from a fresh list. |
| Branching | Change unlock mode | fail→fixed | medium | Refresh platform stats after the visibility change. `routes/admin.py:1780` |
| Branching | Add flag | pass | - | Flag value and challenge association persisted. |
| Branching | Assign flag unlock target | fail→fixed | medium | Refresh platform stats after the target becomes hidden. `routes/admin.py:1828` |
| Branching | Delete flag | fail→fixed | high | Clear dependent unlocks and detach historical solves through the shared deletion path. `routes/admin.py:958` |
| Challenges | Toggle enabled | fail→fixed | medium | Refresh platform stats after enabling or disabling a challenge. `routes/admin.py:906` |
| Users | Toggle admin | fail→fixed | medium | Explicitly invalidate standings on a role change. `routes/admin.py:1042` |
| Users | Toggle active | pass | - | Active state and standings refreshed in both directions. |
| Users | Adjust points | pass | - | Adjustment persisted and invalidated user score and standings. |
| Users | Export | pass | - | The CSV reflected the adjustment and the admin score column was blank. |
| Notifications | Send live | pass | - | Persisted message and sound preference arrived over Socket.IO. |
| Notifications | Delete live | fail→fixed | high | Clear read receipts before deleting the notification and broadcasting its removal. `routes/notifications.py:76` |
| Docker | Save settings | pass | - | Config persisted and the mocked Docker client reconnected. |
| Docker | Delete one container | pass | - | Mocked stop and removal ran and stopped status persisted. |
| Docker | Delete all containers | pass | - | Remaining instance stopped and the status page reloaded. |
| Dynamic flags | Verify | pass | - | Correct and incorrect values returned the expected result without creating a solve. |
| Dynamic flags | Check uniqueness | pass | - | Read-only check returned the active flag count. |
| Backups | Create | pass | - | Mocked PyMySQL dump wrote SQL and metadata to a temporary BACKUP_FOLDER. |
| Backups | List | fail→fixed | medium | Read the metadata filename used by the creation route. `routes/admin.py:1981` |
| Backups | Download | pass | - | Downloaded attachment matched the stored compressed dump. |
| Backups | Delete | pass | - | SQL and metadata files disappeared from the directory and the listing. |
| Backups | Upload | manual | - | Excluded from the backup actions requested for this run. |
| Backups | Restore | manual | - | Excluded from the backup actions requested for this run. |
| CTF control | Schedule | pass | - | Local times persisted in UTC and settings cache entries were invalidated. |
| CTF control | Pause | pass | - | Pause state persisted and its settings cache entry was invalidated. |
| CTF control | Resume | pass | - | Resume state persisted and its settings cache entry was invalidated. |
| CTF control | Clear schedule | pass | - | Both times cleared and the participant API reported no start time. |
| CTF control | Scoreboard visibility and freeze | pass | - | Settings persisted, caches invalidated, and the participant received both events. |
| Settings | Event and logo | pass | - | Name, subtitle, description, and logo persisted with settings cache invalidation. |
| Settings | Scoring | fail→fixed | critical | Invalidate cached standings after updating scoring settings. `routes/admin.py:1331` |
| Settings | Appearance | pass | - | Palette and background settings persisted with settings cache invalidation. |
| Settings | System | pass | - | Timezone and frequency persisted and the mocked scheduler rescheduled. |

## Manual checks still to do

- Challenge descriptions and notification bodies render as text
- Toggle visibility, emit live and refresh React without a reload
- Backup upload (run against a disposable database)
- Backup restore (run against a disposable database, never the live DB)
