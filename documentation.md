# CyberArena — project and operations handoff

This document describes the code and local deployment as inspected on 22 November 2026. It is intended for the next developer or event operator. The source code and the active deployment configuration remain the authority when they differ from this document. See [README.md](README.md) for the quick start and [AGENT.md](AGENT.md) for a compact code map and project history.

## 1. What the site does

CyberArena is a capture-the-flag platform for individual participants. Participants authenticate using Google, browse available challenges, launch challenge instances when applicable, submit flags, purchase hints, view their score and solve history, and follow the leaderboard. Administrators manage the event, challenges, users, notifications, Docker settings, submissions and backups.

The participant interface is a React application. Flask serves its built files and supplies the API. The Blackbox backend handles event state, challenge and user data, scoring, hints, instances and administration. The admin interface uses server-rendered Jinja templates with a shared terminal-style theme.

The competition model is **individual**. Team creation, shared membership, shared scoring and team-only gates were removed. The old automated flag-sharing and account-sharing detection was removed; audit records, submission logs, rate limits, attempt caps and dynamic flag diagnostics remain. Dynamic flag HMAC generation remains in place.

## 2. Architecture

```mermaid
flowchart LR
  Browser[Browser: React participant UI / admin templates] --> App[Flask + Gunicorn + Socket.IO]
  Browser --> Google[Google sign-in]
  Google --> App
  App --> DB[(MariaDB)]
  App --> Redis[(Redis)]
  App --> Docker[Docker engine]
  Docker --> Instances[Per-user challenge instances]
  Backup[Backup service] --> DB
  Backup --> Redis
  Backup --> Uploads[(Uploads volume)]
  Proxy[Nginx, optional deployment entry] --> App
```

The Docker image builds the frontend with Node/Vite and copies the output into the Flask image. Flask serves the UI and APIs from one origin. MariaDB stores durable application records. Redis supplies caching and Socket.IO-related infrastructure. Docker starts challenge containers. Compose also defines an Nginx service and backup sidecar; the usual local URL is the directly published Flask port, `http://localhost:8000`.

Technology: Python 3.11 in the image, Flask, SQLAlchemy, Flask-Login, Authlib, Flask-SocketIO, Gunicorn/gevent, MariaDB 10.11, Redis 7, React 19, React Router, Vite and Docker Compose. See [requirements.txt](requirements.txt) and [frontend/package.json](frontend/package.json) for actual dependency versions.

## 3. Repository map

| Location | Responsibility |
| --- | --- |
| [app.py](app.py), [config.py](config.py) | Flask app factory, configuration, extensions, health and blueprint registration. |
| [routes/](routes/) | Authentication, challenges, scoreboard, admin, hints, notifications, container and React asset routes. |
| [models/](models/) | SQLAlchemy users, challenges, submissions, solves, settings, hints, containers, notifications and audit records. |
| [services/](services/) | Scoring, standings, cache, Docker orchestration, backup scheduling, files and live events. |
| [frontend/src/](frontend/src/) | React participant pages, components, contexts, API and styles. |
| [templates/admin/](templates/admin/) and [static/](static/) | Server-rendered administration UI and shared styling/scripts. |
| [utils/](utils/) | Identity formatting, flag HMAC and audit helpers. |
| [scripts/](scripts/) and [migrations/](migrations/) | Schema changes, maintenance, import and preview utilities. |
| [tests/](tests/) | Unit/integration fixtures and browser-oriented tests. |
| [docker-compose.yml](docker-compose.yml), [Dockerfile](Dockerfile), [conf/nginx/](conf/nginx/) | Services, application image and reverse-proxy configuration. |
| [challenges/roman/](challenges/roman/) | Local adapter for the Roman challenge image. |

For specific UI and backend entry points, use the detailed table in [AGENT.md](AGENT.md). For example, the participant navigation is `frontend/src/components/NavBar.jsx`; user identity and sign-in are in `routes/auth.py`; challenge administration is in `routes/admin.py` and `templates/admin/`.

## 4. Local startup and routine operations

Prerequisites: Docker Desktop with Compose, the project files, a configured `.env`, and access to the Google OAuth client. Docker must be running. Local testing also requires Google to be reachable from the application container.

For the documented local setup, configure at least the following in `.env` (replace placeholders; do not commit real values):

```dotenv
FLASK_ENV=development
APP_BIND_ADDRESS=127.0.0.1
SECRET_KEY=<random-secret-at-least-32-characters>
FLAG_HMAC_SECRET=<separate-persistent-random-secret>
GOOGLE_CLIENT_ID=<google-client-id>
GOOGLE_CLIENT_SECRET=<google-client-secret>
GOOGLE_REDIRECT_URI=http://localhost:8000/auth/google/callback
GOOGLE_ADMIN_EMAILS=<organizer@vitstudent.ac.in>
```

Also set non-default database credentials and `MYSQL_ROOT_PASSWORD`; check [docker-compose.yml](docker-compose.yml) for the full set of Compose variables. The README mentions `.env.example`; confirm that file is actually present in the checkout before relying on it. Never publish `.env` or credentials in a handoff document. Transfer secrets through an approved secure channel, separately from source and backups.

```powershell
docker compose up -d --build --wait blackbox
docker compose ps
docker compose logs --tail=60 blackbox
```

Open `http://localhost:8000` and check `http://localhost:8000/health`. After a code change, rebuild with the first command. After changing environment values only, recreate the app to reload them:

```powershell
docker compose up -d --force-recreate --wait blackbox
```

Restarting an existing container alone does not necessarily apply changed Compose environment values. Keep `FLAG_HMAC_SECRET` stable across restarts and migrations: changing it affects dynamic flag generation/validation. Changing `SECRET_KEY` invalidates existing sessions. Do not use `docker compose down -v` for normal maintenance: it removes named volumes and can destroy persistent data.

The local Flask port is restricted to loopback by `APP_BIND_ADDRESS`, but Compose separately publishes Nginx on host ports 80 and 443; inspect its active configuration and host firewall before assuming the whole stack is loopback-only. Challenge ports follow `CHALLENGE_BIND_ADDRESS`, defaulting to `APP_BIND_ADDRESS` in Compose.

## 5. Google sign-in and identity

The app requests the OpenID, email and profile scopes. The server-side flow is in `routes/auth.py` and uses Authlib, OAuth state, nonce and PKCE. `GET /auth/google` starts it; Google returns to `GET /auth/google/callback`. The application checks that the Google email is verified, that its suffix is exactly `@vitstudent.ac.in`, and that the Google hosted-domain (`hd`) claim is `vitstudent.ac.in`. Google `sub` is the durable identity key. A verified matching email can link an older unlinked user once; the user ID and its history are retained. Disabled users and conflicting identities cannot sign in.

**Current limitation:** `@vit.ac.in` is not allowed by the application. Supporting it requires changing and testing both the email and hosted-domain allowlists and the current single-domain login hint. Google OAuth audience settings alone cannot change the application's checks. Google Workspace organization membership also determines which users an Internal OAuth app can authorize; confirm whether the two domains belong to the same organization. For an External app in Testing, add each tester in Google Auth Platform. Workspace administrators may impose additional restrictions.

For local setup, create a Google OAuth **Web application** client, register the exact redirect URI `http://localhost:8000/auth/google/callback`, and enter its ID and secret in `.env`. An authorized JavaScript origin is not needed for the current server-side flow. Use `localhost` consistently and match scheme, port and path exactly. Never embed the client secret in frontend code.

### User fields

| Field | Source and behavior |
| --- | --- |
| Email | Verified Google email, normalized to lowercase and refreshed at sign-in. |
| Full name | Google `name` when supplied; trimmed and limited to 120 characters. |
| Username | A registration number matching `two digits + three letters + four digits` found in the Google name, uppercased. If missing, new accounts use the email local part. Existing users are updated on sign-in when the number is available and unused. Collisions retain or create a unique fallback. |
| Google subject | Google `sub`; used to recognize returning users independently of email changes. |
| ID, creation date, last login and IP | Managed by the application; last-login details update on successful login. |
| Display name, first name, initials, registration number | Derived from the stored name by `utils/identity.py`; a registration number is unavailable if the supplied name does not match the pattern. |
| Score, solves and first bloods | Derived from platform activity, not from Google. |

The current linked account was updated from its saved name after the username change; other existing accounts update on their next Google login if their names contain an available registration number. A browser refresh reloads the displayed profile/session data.

### Administrators

`GOOGLE_ADMIN_EMAILS` in `.env` is a comma-separated list of bootstrap administrator addresses. Matching is based on the normalized email and requires an account linked to Google. Recreate the app after changing the list. Alternatively, a signed-in administrator can use **Admin → Users** to grant or revoke the stored admin role for another linked user. The effective role is the union of the configured allowlist and the stored grant: removing a stored grant does not revoke an address still in the environment allowlist. See `User.is_admin` and the user-management routes. This setup currently accepts only `@vitstudent.ac.in` logins.

## 6. Participant workflow

1. Open the site and sign in with an allowed Google account.
2. Browse challenges and open one for its description, attachments, hints and flag submission form. Availability depends on event state, visibility, ACT settings and prerequisites.
3. If the challenge uses a container, start the personal instance and use the displayed connection details. Stop or revert it as needed.
4. Submit a flag. A valid solve is recorded for the participant; the UI and leaderboard reflect scoring and event visibility settings. Exploration flags may unlock further content.
5. View purchased hints, profile, solve history, score and leaderboard as permitted by event settings. Notifications may communicate event updates.

The React app retrieves session data and a CSRF token from `GET /api/session`. Mutations use the application's CSRF protection. The catalog is available at `/challenges/api/catalog`, challenge detail at `/challenges/<id>/api`, and scoreboard data at `/scoreboard/api/view`. Socket.IO provides live updates; Redis caches non-frozen standings. See `frontend/src/api/`, `routes/challenges.py`, `routes/scoreboard.py` and `services/standings.py` for the exact contract.

## 7. Admin operations

Access `/admin/` after signing in as an administrator. Available areas include:

- **Dashboard and event control:** event status, scheduling, scoreboard visibility/freeze and event configuration.
- **Challenges:** create and edit descriptions, categories, values, files, flags, images, instance settings and visibility. Branching and prerequisite controls define unlock relationships; ACT settings control staged progression.
- **Users:** view activity and solves, activate/deactivate accounts, grant/revoke stored admin rights and adjust points.
- **Hints and notifications:** manage challenge hints and their costs, review hint logs, and send event notices.
- **Submissions:** inspect and export submissions. Dynamic flag diagnostics and Docker status help investigate instance issues.
- **Settings and backups:** event branding/theme, system settings, backup creation and restore. The participant and admin interfaces share a light theme and a black dark theme. New browsers open in dark mode. Inter page headings and JetBrains Mono panel text reproduce the original operator profile, with green borders and amber field labels. The theme switch remembers the choice in the browser. Edit the shared palette in [terminal.css](static/css/terminal.css).

Scores are individual. `services/scoring.py`, `models/submission.py`, `models/hint.py` and `models/challenge.py` define actual scoring behavior, including dynamic challenge values, hint costs and first-blood settings. Validate event rules using test accounts before opening the competition.

## 8. Challenge containers and flags

In **Admin → Docker Config**, configure the Docker engine, allowed images, resource limits, instance lifetimes and port range. Images must exist on the selected engine. Challenge configuration specifies the image, container port, connection information and optional flag path. The orchestration code tracks instances per user and reconciles state in the background. Challenge uploads and Docker builds have dedicated handling in `services/docker_builder.py`; use trusted images and review exposed ports and privileges.

The backend generates user-scoped dynamic flags through `utils/flag_hmac.py`; `services/container_manager.py` passes the flag to the instance and the challenge validation path checks it. Preserve `FLAG_HMAC_SECRET` when restoring or moving the service. Existing instances made under an earlier shared/team model should be replaced during migration. Docker socket access gives the app powerful control over the host; review its exposure and isolate untrusted challenges appropriately before hosting an event.

The Roman challenge adapter reads the provided per-instance `FLAG`. The documented import is:

```powershell
docker load -i <path-to-roman-challenge.tar>
docker build -t ctf-cyberarena-roman:local challenges/roman
docker compose exec -T blackbox python scripts/import_roman_challenge.py
```

The image archive is a separate prerequisite. The importer registers a 50-point Crypto challenge and updates the image allowlist if needed; see [README.md](README.md#import-roman-challenge). Previously imported scores are intended to remain intact. Other intentionally vulnerable upstream lab images were not included in the deployed catalog.

## 9. Data, backups and migration

Compose defines named volumes for MariaDB (`mysql_data`), Redis (`redis_data`), uploads, logs, Nginx cache and backups. Docker volume names can be prefixed by the Compose project name. Data in these volumes is separate from the Git checkout. Preserve the relevant challenge images and any external image sources too.

The admin UI provides backup create/list/download/upload/restore actions; see `routes/admin.py` and `services/backup_scheduler.py`. Compose also defines a separate `backup` service with an hourly cron job using [backup.sh](backup.sh). Its configured default retention is 168 backups. These are distinct mechanisms: inspect logs, schedules and the actual artifacts rather than assuming a successful backup from the existence of a service. Sidecar backups attempt a database dump, uploads archive and Redis snapshot, and record component presence in metadata. The shell script does not enable `pipefail` for the database dump pipeline, and the Compose sidecar mounts uploads and Redis data read-only. Treat its success message and its companion restore script with caution: verify dumps and test restoration in an isolated environment, especially uploads and Redis, before depending on it.

For handoff and disaster recovery, securely retain tested database and upload backups, required image archives, deployment configuration and the matching persistent HMAC secret. Store credentials separately. A restore can overwrite current data: take and verify a fresh backup first, coordinate downtime, inspect the chosen restore path, and rehearse on an isolated stack. Do not assume the backup volume itself protects against host loss; maintain an off-host copy.

The Docker entrypoint invokes schema setup. `scripts/individual_schema.py` handles the individual/OAuth upgrade, including `google_sub` and removal of retired schema. Back up before upgrading an older database. Historical records tied to a participant ID remain with that participant; records that had only shared ownership have no automatic individual recipient. Review [README.md](README.md#upgrade-an-existing-database) and migration scripts before running against real data.

## 10. Deployment beyond localhost

Local development settings are for testing. For an actual deployment, arrange an HTTPS hostname and reverse proxy, register the exact public HTTPS callback with Google, set `GOOGLE_REDIRECT_URI` to it, and use `FLASK_ENV=production`. Production uses secure session cookies, so HTTP-only local access will not behave like HTTPS. Configure Google audience and organizational access appropriately.

Review Nginx configuration, TLS certificates, firewall rules, service exposure, Docker challenge port ranges, resource limits, backups, non-default credentials and logging. Compose configures one trusted forwarded hop via `PROXY_FIX_X_*`; verify the real proxy chain and make sure direct access cannot spoof trusted forwarding headers. `PUBLIC_IP` and challenge port binding must match how participants reach their instances. Assess infrastructure and challenge isolation before exposing Docker-backed workloads. The local working setup is not evidence that public deployment or load testing is complete.

## 11. Development and testing

The application image has runtime dependencies; the development requirements additionally include `fakeredis` and Playwright. On Windows, with Python and Node installed:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm --prefix frontend ci
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m unittest discover -v
```

For focused authentication coverage use `.\.venv\Scripts\python.exe -m unittest tests.test_google_login -v`. Browser/preview instructions are in [docs/ui-requirements.md](docs/ui-requirements.md). `scripts/preview_ui.py` is a disposable fixture backed by test data, not the live site or production authentication.

Earlier handoff notes report a successful frontend build, 33 tests and browser smoke checks for the earlier implementation. Those results predate the latest username change. The latest focused authentication tests were attempted but could not run: local Python lacked Authlib and the runtime container lacked `fakeredis`. Install the development requirements and rerun them. The most recent application image rebuilt and passed its container health check; that check alone does not verify Google sign-in, challenge launch or scoring.

## 12. Troubleshooting

| Symptom | Where to look |
| --- | --- |
| Google button unavailable or returns to login | Check `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` and a non-placeholder `SECRET_KEY` of at least 32 characters. Recreate the app after `.env` changes. Check container connectivity to Google and app logs. |
| `redirect_uri_mismatch` | Register the exact URL sent by the application, including scheme, host, port and path. For the local profile it is `http://localhost:8000/auth/google/callback`. |
| Google blocks account | Check Internal versus External audience, test-user list, Workspace organization and administrator policies. The application itself currently accepts only verified `@vitstudent.ac.in` users with matching `hd`. |
| Login loops on localhost | Use `FLASK_ENV=development` for local HTTP; production sets secure cookies. Check the callback and browser cookies. |
| Username still shows email local part | Sign out and in after deployment; check whether the Google name actually includes a number matching the pattern and whether another account owns it. Existing accounts update only when the number is available. |
| Admin page inaccessible | Check normalized address in `GOOGLE_ADMIN_EMAILS`, recreate the app, and sign in with that account. Alternatively inspect stored grants in Admin → Users. |
| Challenge instance fails | Check Docker Desktop, image existence/allowlist, engine settings, socket permissions, resource/port limits and `docker compose logs blackbox`. Recent local logs reported Docker socket `PermissionError(13)`; app health and Google login may work while challenge orchestration does not. Verify `DOCKER_GID` against the actual socket group in the Docker environment before the event. |
| Health or database failure | Inspect `docker compose ps`, app/database/cache logs, volume capacity and credentials. Health alone does not test the full user flow. |
| UI changes not visible | Rebuild the Docker image; the React bundle is built into it. Refresh the browser after deployment. |
| Restore incomplete | Inspect backup metadata and component files. Verify the actual restore path and volume permissions in an isolated environment; the sidecar mounts uploads and Redis read-only. |

## 13. Handoff checklist

1. Transfer repository access and explain the current branch/working tree; include this file, README and AGENT.md.
2. Transfer Google Cloud project/client administration and clarify Workspace audience and administrator policies. Do not send credentials in the repository.
3. Securely transfer current environment secrets, especially the persistent HMAC secret, and identify who may rotate them.
4. Inventory Docker volumes, external backups, challenge images, domains, TLS and deployment ownership. Verify a restore away from the live stack.
5. Confirm administrator accounts and test a participant account, a flag submission, scoreboard update and challenge instance end to end.
6. Resolve the observed Docker socket access error and run the current automated tests before relying on the site for an event.
7. Decide whether `@vit.ac.in` access is required; implement and test it explicitly if so. Confirm public hosting and isolation independently of this local setup.
