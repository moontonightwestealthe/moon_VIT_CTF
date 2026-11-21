# CyberArena — redesign, Docker uploads, and bug triage

Work through this file top to bottom. Tick each `- [ ]` box as you finish it. Do not skip the
"Verify" step of a task. If a step is ambiguous, choose the option that changes the least
backend behaviour, then record the choice under **Decisions log** at the end of this file.

---

## 0. Ground rules (read first)

- **Read [AGENT.md](AGENT.md) before you start.** It maps every UI element to its file and symbol.
  Update it at the end (task G1).
- **Branch:** work on a new branch `redesign-and-triage`. Never commit to `main`. Commit after
  each numbered task, with a message like `A3: Release solve lock after each submission`.
- **Do not change** `utils/flag_hmac.py`. Live dynamic flags depend on its exact output.
- **Do not rename** Flask endpoints, URL paths, form field `name`s, or JSON keys. The React app,
  admin JavaScript, and tests depend on them. You may add new ones.
- **Never touch** `.env`. Never print secrets. Never run anything against the live MariaDB
  except the read-only `SELECT` in B0.
- **Test commands** (Windows PowerShell, repo root):
  ```powershell
  .\.venv\Scripts\python.exe -m unittest discover -v      # backend, must stay green
  npm --prefix frontend run lint
  npm --prefix frontend run build                          # must succeed
  .\.venv\Scripts\python.exe scripts/preview_ui.py --arena # disposable preview (SQLite + fake Redis)
  .\.venv\Scripts\python.exe tests/browser_arena.py        # Edge smoke test, run with preview up
  ```
  The baseline is **33 passing tests**. Some existing assertions check the old terminal CSS, for
  example `tests/test_ui.py:30` checks `design.css`. When the redesign deliberately breaks one,
  update the assertion to the new behaviour in the same commit. Never delete a test to make it
  pass.
- **Every bug fix needs a regression test** in `tests/test_triage.py` (create it in A0). Use the
  `seed()` fixture from `tests/ui_fixture.py`. `UIFlows.login()` and `UIFlows.token()` in
  `tests/test_ui.py` show how to sign in and fetch a CSRF token.

---

## Phase A — Critical and scoring bugs (do these first; small diffs)

These are confirmed by reading the code. Fix them before the redesign so that later diffs stay
reviewable.

- [x] **A0. Create `tests/test_triage.py`.** Copy the `setUp`, `token`, and `login` helpers from
  `tests/test_ui.py`. Add one test per fix below.

- [x] **A1. CRITICAL: database backups can be downloaded without signing in.**
  - Cause: `app.py` → `serve_file` (`/files/<path>`) has no `@login_required`. It serves anything
    under `UPLOAD_FOLDER`. Backups are written to `UPLOAD_FOLDER/backups/`
    (`routes/admin.py` lines ~1621, 1675, 1854, 1999, 2028; `services/backup_scheduler.py:119`).
    nginx also exposes the whole folder (`conf/nginx/http.conf:63`, `location /files/ { alias /var/uploads/; }`).
    The file names are timestamps, so they are easy to guess. Result: anyone can run
    `GET /files/backups/backup_YYYYMMDD_HHMMSS.sql.gz` and get the full DB dump.
  - Fix:
    1. Add `BACKUP_FOLDER` to `config.py`. The default is a `backups` directory **next to**
       `UPLOAD_FOLDER`, not inside it. In Docker, use `/var/backups/cyberarena`, and add a volume
       for it in `docker-compose.yml`. Add a helper `backup_dir()` and replace every
       `Path(current_app.config.get('UPLOAD_FOLDER', ...)) / 'backups'` with it.
       On startup, move any existing `UPLOAD_FOLDER/backups/*` files to the new folder (one-time, idempotent).
    2. `serve_file`: require login. Serve a file only if a `ChallengeFile` row matches it, **and**
       the user is an admin or the challenge is enabled and `is_unlocked_for_user`. Otherwise return 404.
    3. Delete the `location /files/` alias block from both nginx confs so Flask enforces access.
  - Test: anonymous `GET /files/backups/<name>` returns 404 or a redirect. Anonymous access to a
    challenge file redirects to login. A player can download a file of an unlocked challenge.

- [ ] **A2. HIGH: CSRF is not enforced on admin actions.** `CSRFProtection.csrf_protect()` is only
  applied to `toggle_admin` and `toggle_active` in `routes/admin.py`. It is missing from about 40
  POST, PUT, and DELETE admin routes: create, edit, and delete challenge, adjust points, settings,
  backups and restore, docker settings, delete containers, branching, and so on. It is also missing
  from `routes/hints.py` (`admin_create_hint`, `admin_manage_hint`) and
  `routes/notifications.py` (`delete_notification`).
  The browser side already sends tokens: `static/js/app.js` adds `csrf_token` to every POST form,
  and `fetchWithCSRF` sets the `X-CSRF-Token` header.
  - Fix: add an `@admin_bp.before_request` hook. It validates the token for any method other than
    GET, HEAD, or OPTIONS, using `CSRFProtection.validate_csrf_token`. On failure it returns 403
    JSON or calls `abort(403)`. Add the decorator to the three hint and notification routes.
  - Then grep `templates/admin/*.html` for `fetch(` calls that do not use `fetchWithCSRF`, and for
    `<form method="post">` built in JavaScript. Fix any you find.
  - Test: an admin POST to `/admin/challenges/1/toggle-enabled` without a token returns 403, and
    with a token returns 200. Also run every admin page in `tests/browser_arena.py`.

- [ ] **A3. HIGH: correct dynamic Docker flags are rejected after 24 h or a Redis restart.**
  - Cause: `models/challenge.py:131-162` only checks the HMAC flag if the Redis key
    `dynamic_flag_mapping:{id}:user_{uid}` exists. That key has a TTL of 86400 s
    (`services/container_manager.py:640`). It also calls `verify_hmac_flag(...)` with the default
    prefix `CYS`, while `_generate_dynamic_flag` derives the prefix from `challenge.flag`
    (`container_manager.py:627-633`). So when the challenge flag is `flag{...}`, the HMAC check
    always fails and only the cached plain-text comparison works.
  - Fix: move the prefix logic into a function `dynamic_flag_prefix(challenge)` in
    `services/container_manager.py`, and use it in both places. In `check_flag`, for
    `docker_enabled` challenges, always compute
    `generate_hmac_flag(self.id, None, user_id, dynamic_flag_prefix(self))` and compare it with
    `hmac.compare_digest`, case-insensitively if `flag_case_sensitive` is False. Do not depend on
    Redis. Keep the cached comparison only as a fallback for legacy values.
  - Test: start no container, delete the Redis key, and submit the HMAC flag for user 2. It must be
    accepted. A flag generated for user 1 must be rejected for user 2.

- [ ] **A4. HIGH: the static "flag" field of a per-participant Docker challenge is also a valid answer.**
  `create_challenge` always creates a "Primary Flag" `ChallengeFlag` from the form's `flag`
  field. `check_flag` tests those rows first. So for a dynamic Docker challenge, any placeholder
  the admin typed, such as `flag{test}`, solves it for everyone.
  - Fix (no schema change): in the create and edit challenge forms, add a "Flag type" radio for
    Docker challenges with the options **Per-participant (injected as `$FLAG`)** and **Static**.
    For per-participant, the server ignores the typed flag. It stores
    `flag = f"{prefix}{{{secrets.token_hex(24)}}}"` (the same approach as
    `scripts/import_roman_challenge.py`), where `prefix` comes from an optional "Flag prefix" field
    (default `CYS`). It does not create additional static flags. When editing, preselect
    per-participant if the challenge is Docker-enabled and has no non-primary flags. Show the
    prefix, not the secret.
  - Test: create a per-participant Docker challenge via POST with `flag=flag{test}`. Submitting
    `flag{test}` must be rejected.

- [ ] **A5. MEDIUM: one wrong answer blocks the next submission for 10 seconds.**
  `routes/challenges.py:342-347` sets `solve_lock:{cid}:{uid}` with `nx=True, ex=10` and never
  deletes it. The existing test deletes it by hand (`tests/test_ui.py:69`). Fix: wrap everything
  after acquiring the lock in `try: ... finally: cache_service.redis_client.delete(solve_lock_key)`.
  Remove the manual delete from `test_ui.py`. Test: two wrong submissions in a row both return
  "Incorrect flag" (400), not 429.

- [ ] **A6. MEDIUM: the points shown on a challenge differ from the points awarded.**
  `Challenge.get_current_points` (`models/challenge.py:61-99`) has its own copy of the decay maths,
  without the "decay starts after the first solve" shift in
  `ScoringService.calculate_dynamic_points` (`services/scoring.py:398-402`). After one solve, the
  card shows a lower value than the scoreboard gives. Fix: make `get_current_points` return
  `ScoringService.calculate_dynamic_points(self)` (import inside the method to avoid a circular
  import). Test: for a dynamic challenge with 1 solve, the catalog `points` equal `initial_points`
  and equal the solver's scoreboard score.

- [ ] **A7. MEDIUM: the decay-function setting falls back to the wrong default.**
  `Settings.get('decay_function', 'string')` passes `'string'` as the **default**, not the type
  (`services/scoring.py:413,460`; `models/challenge.py:79`). As a result, `DECAY_FUNCTION` in
  config is never used. Fix: change these calls to `Settings.get('decay_function')`.

- [x] **A8. MEDIUM: container CPU and memory limits are configured but never applied.**
  `DockerSettings.max_cpu_percent` and `max_memory_mb` exist, but `containers.run(...)` in
  `services/container_manager.py` (~line 265) passes neither. Fix: add
  `mem_limit=f"{settings.max_memory_mb}m"`, `nano_cpus=int(settings.max_cpu_percent / 100 * 1e9)`,
  and `pids_limit=256`. Read lines 130-225 of that file and confirm that
  `max_containers_per_user` and `max_concurrent_containers` are actually checked. If either is
  not, fix it and add a test with a mocked docker client.

- [ ] **A9. LOW: small correctness fixes.** Add one test each where practical.
  - `routes/challenges.py:575`: the ACT-unlock message has no leading space (`'...solved!ACT II has...'`).
  - `explore_flag` (`routes/challenges.py:636`) does not check `challenge.is_enabled` for non-admins.
  - `adjust_user_points` (`routes/admin.py:770`) throws away `reason` and keeps no audit trail.
    Call `log_audit_event(user_id=current_user.id, action='ADJUST_POINTS', details={...})`.
    Also reject non-integer `points` with a 400 instead of a 500.
  - `routes/admin.py:928` (`settings` POST) flashes "Settings updated" but does nothing. Remove
    the POST method, and remove any form that targets it.
  - `update_event_config` (`routes/admin.py:965-972`) cannot clear the description, because empty
    values are ignored. Allow an empty description. Keep the name required.
  - `ctf_control` `set_times`: reject an end time that is not after the start time.
  - Backup names (`delete_backup`, `download_backup`, `upload_backup`, `restore_backup`) are only
    checked with `startswith('backup_')`, which allows path traversal (`backup_/../../x`).
    Validate with `re.fullmatch(r'backup_[A-Za-z0-9_-]+', name)`, and pass upload file names
    through `secure_filename`.
  - The logo upload (`update_event_config`) accepts any extension and serves it from the site
    origin. Whitelist `.png .jpg .jpeg .webp .gif` and reject anything else.
  - `int(...)` on blank or non-numeric form values in `create_challenge` and `edit_challenge`
    (points, decay, attempts, hint cost and order) causes a 500. Add a helper
    `_form_int(name, default, min_value=0)` that flashes an error and re-renders the form.

- [ ] **A10. Admins do not participate (user decision).** Admins can open, test, and preview
  everything, but they never score and never appear in standings.
  - `ScoringService.get_scoreboard` (`services/scoring.py:484`): exclude admins. `is_admin` is a
    Python property (`google_sub` and (`admin_granted` or email in `GOOGLE_ADMIN_EMAILS`)), so
    filter it in Python after the query, or build the SQL condition from
    `User.admin_granted` plus `User.email.in_(current_app.config['GOOGLE_ADMIN_EMAILS'])`.
    Ranks are computed after the exclusion, so participants are numbered 1..N with no gaps.
  - `submit_flag` (`routes/challenges.py`): for admins, check the flag and return
    `{success: true/false, message: 'Correct flag (admin test, not scored)', test: true}`.
    Do **not** create a `Submission` or a `Solve`, do not touch first blood, do not auto-stop the
    container, and do not emit scoreboard events. `explore_flag` behaves the same way: it validates
    but creates no `ChallengeUnlock`.
  - `unlock_hint`: admins already see hint content, so return 400 "Admins see all hints" instead
    of creating a `HintUnlock`.
  - `adjust_user_points`: refuse to adjust admin accounts (400).
  - Admin-only first blood: `existing_solve` in `submit_flag` must ignore admin rows, in case old
    admin solves exist. Add a one-off cleanup in `scripts/individual_schema.py`, or a documented
    admin action. Never delete rows automatically: list existing admin `Solve`/`HintUnlock` rows in
    the Decisions log and ask the user.
  - Frozen snapshot: `set_frozen` uses `get_scoreboard`, so it inherits the exclusion. Old
    snapshots may contain admins, so filter by current admin status when serving.
  - UI: admins get no points pill, no "Your progress" card, and no "Your standing" banner. The
    challenge page labels the flag card "Test a flag (not scored)".
  - Tests: an admin's correct flag creates no Solve; the admin is absent from `/scoreboard/api/view`;
    a player's first solve is first blood even when an admin "solved" it first.

---

## Phase B — New participant UI (React, `frontend/`)

### Design spec (transcribed from the attached "CyberArena Redesign.pdf")

> The mockups are in `docs/design/CyberArena Redesign.pdf` (4 pages: Challenges, Challenge
> detail, Leaderboard, Admin › Users). Look at it with the Read tool when building those pages.
> This spec is the written version; where they disagree, the PDF wins on visuals.

**Look:** a light, calm, "university portal" style. Navy header, very light blue-grey page
background, white cards with 1px borders, rounded corners (cards 12px, buttons and inputs 8px,
chips full-pill), no glow, scanlines, glitch effects, or terminal styling.

**Tokens.** Put them in `frontend/src/styles/tokens.css` and copy them verbatim into
`static/css/cyberarena.css` for the admin pages (Phase D):

| Token | Value | Use |
|---|---|---|
| `--ca-navy` | `#123a6f` | header background, "Your standing" banner, headings text |
| `--ca-navy-ink` | `#0f2747` | H1/H2 text |
| `--ca-bg` | `#f1f4f9` | page background |
| `--ca-surface` | `#ffffff` | cards |
| `--ca-surface-muted` | `#f6f8fc` | inner wells, table header, dashed placeholder card |
| `--ca-border` | `#d9e1ec` | card and input borders |
| `--ca-text` | `#1c2b40` | body text |
| `--ca-muted` | `#5a6b82` | secondary text |
| `--ca-primary` | `#1d5fb8` | primary buttons, active pill, links, progress fill, card top accent |
| `--ca-primary-soft` | `#e8f0fb` | own-row highlight, "You" chip |
| `--ca-amber` | `#f5a623` | points pill, "Submit flag" button, rank #1 badge |
| `--ca-amber-soft` | `#fff4dc` | guide CTA, "Stuck?" card, points chip |
| `--ca-amber-ink` | `#6b4a06` | text on amber-soft |
| `--ca-success` | `#1f8a4c` / soft `#e3f4ea` | EASY chip, Active status, solved |
| `--ca-warning` | `#b26a00` / soft `#fff1d6` | MEDIUM chip |
| `--ca-danger` | `#c0352b` / soft `#fde8e6` | HARD chip, "Unclaimed — be the first", ban button |
| `--ca-info` | `#0f6b8a` / soft `#e0f3fa` | category chip |
| radius | 12px cards, 8px controls | |
| shadow | none or `0 1px 2px rgb(16 39 71 / 6%)` | |

**Type:** headings in **Space Grotesk** (600/700), body in **Inter** (400/500/600), code, flags,
and connection strings in **JetBrains Mono**. Load all three from Google Fonts with one `<link>`
(the CSP already allows `fonts.googleapis.com` and `fonts.gstatic.com`). Use `font-display: swap`.
Sizes: H1 36px on the challenges hero, 32px on other pages; card title 18px; body 15px; small 13px.

**Icons:** add `lucide-react` (pin an exact version). Use shield-check for the logo, bell, chevron-down, search,
star, monitor, user, clock, arrow-right, play, refresh-cw, download, eye, pencil, shield, ban,
lock (Crypto), globe (Web), terminal (Pwn), search (Forensics), cpu (Reverse), puzzle (Misc),
book-open (guide CTA).

**Header (all signed-in pages, participant and admin):** full-width navy bar, 64px tall, content
max-width 1120px and centred.
- Left: a shield-check icon in amber, then the wordmark "Cyber" in white and "Arena" in amber,
  then nav links "Challenges", "Leaderboard", "Guide", and "Admin" (admins only). Links are
  white/80%. The active link has a translucent white pill background.
- Right: a bell icon button (outlined square, 36px) with a red unread-count dot. It opens the
  notifications popover. Next to it, an amber pill "**N pts**" (hidden on admin pages). Then a user
  button (outlined) with a round blue avatar showing initials, the username, and a chevron. Its
  dropdown has Profile and Sign out.
- Below 768px, nav links collapse into a menu button. There must be no horizontal scroll at 360px width.

**Page 1 — Challenges (`/challenges/`)**
- Hero row with two columns:
  - Left: an eyebrow in small caps, blue (`FALL SEMESTER 2026–27`; see B2), then H1
    "Welcome back, {FirstName}", then a paragraph: "Pick a challenge, work through it at your own
    pace, and submit the flag when you find it. New to CTFs? The guide walks you through your first
    solve." Then an amber-soft button with a book icon, "Read the beginner's guide" → `/guide`.
  - Right: the **Your progress** card, white with a 3px primary top border. It shows
    "Your progress" on the left and "{pct}% complete" (muted) on the right, then a progress bar,
    then three stats: **0**/1 "Solved", **0**/50 "Points", **#1** "Rank".
- Filter bar card: a search input with an icon ("Search challenges"); category segmented buttons
  with counts ("All 1", "Crypto 1"), where the active one is filled primary; an "Unsolved only"
  checkbox; and an Act select, only when the act system is on.
- Challenges grouped by act. Group header: "Act I" (H2) on the left; "1 challenge · 50 pts
  available" (muted) on the right. Use a 2-column grid of cards (1 column under 768px).
- **Challenge card:** a category chip (info-soft with icon) on the top left, and a difficulty chip
  (EASY, MEDIUM, or HARD) on the top right. Then the title (18px bold) and the description (2-line
  clamp, muted). Then a meta row: ☆ **50** pts · 🖥 Live instance (only when `docker_enabled`;
  otherwise "Files" if it has files) · 👤 N solves. Then a divider. Footer: a status dot and text on
  the left. The states are "Not started" (grey), "Instance running" (green), "Solved" (green
  check), and "Locked" (grey lock, with the missing prerequisites in a tooltip). On the right, a
  primary button "Open challenge →".
- After the last card, a dashed-border placeholder card: clock icon, "More challenges on the way",
  "New challenges show up here as soon as they're published. You'll get a notification too."
- Empty, loading, and event-status states (not started with start time, paused, ended) appear as a
  neutral banner card in place of the grid.

**Page 2 — Challenge detail (`/challenges/:id`)**
- Breadcrumb: "Challenges / Act I / Roman Challenge", where the first item is a link.
- Two columns, about 2/3 and 1/3 (stacking under 960px).
- Left:
  1. **Header card:** chips for category, difficulty, and "50 pts" (amber-soft); H1 title; the
     description (preserve line breaks); the author if set; images; and a list of downloadable
     files (name, size, download icon).
  2. **Challenge instance** card (only for `docker_enabled`): title, subtitle "Start your own copy
     of the challenge. It's private to you.", and a status pill on the right (Stopped grey,
     Starting amber, Running green, Error red). Inside a muted well:
     - When stopped: mono text "Connection details appear once the instance is running", and a
       primary button "▶ Start instance".
     - When running: the connection string in mono (a link if it is http(s)), a copy button, an
       "Expires in mm:ss" countdown, and outline buttons "Restart" and "Stop".
     - Show errors inline in danger text.
  3. **Submit your flag** card: label "Flag"; a mono input with placeholder `flag{...}` (use the
     challenge's prefix if known); an amber "Submit flag" button; and the helper text "Flags are
     case-sensitive. Wrong answers don't cost points." Show "not case-sensitive" when
     `flag_case_sensitive` is false, and add "· N attempts left" when `max_attempts` > 0. The result
     appears inline as a green or red banner. When solved, replace the card with a green "Solved"
     card (points earned, first-blood badge), plus an "Explore another path" form if `has_branching`.
  4. **Unlocked paths** card and **Solvers** list, when present.
- Right:
  1. **At a glance** card (3px primary top border): Points, Solves, and First blood. First blood
     shows the first solver's name, or "Unclaimed — be the first" in danger red.
  2. **Hints** card: each hint is a bordered row with "Hint N" and "Costs X pts". It has an outline
     "Unlock" button that asks for confirmation ("Unlock Hint N for X points?") before spending.
     Unlocked hints show their content. Locked-by-prerequisite hints show the reason and a disabled
     button. Note: the mockup shows the literal placeholder "[HINT COST]". Use the real `hint.cost`.
  3. **Stuck?** card (amber-soft): "The guide walks through how challenges work and how to
     approach your first solve." with a link "Open the guide" → `/guide`.

**Page 3 — Leaderboard (`/scoreboard/`)**
- H1 "Leaderboard", with the subtitle "See how you compare with everyone taking part." On the right:
  a labelled select "Show" (Top 100 / Near my rank) and an outline "↻ Refresh" button.
- **Your standing** banner (navy, white text): an amber square with "#1", "Your standing" (small),
  then the display name (bold). On the right, stats for Score, Solves, and First bloods.
- **Individual standings** card: the title, and "Updated 5:51:09 pm" on the right. Table columns:
  Rank, Participant, Score, Solves, First bloods (numbers right-aligned).
  - Rank badges: 1 is amber, 2 silver (`#c9d3df`), 3 bronze (`#e3b58a`), and others plain text.
  - Participant: an initials avatar, the display name, a "You" chip for the current user, and a
    muted second line "username · REGNO".
  - The current user's row has a primary-soft background.
  - Footer, when every score is 0: "Everyone starts at zero", "Solve a challenge to climb the
    board.", and a link "Browse challenges".
- Hidden, frozen, and not-started states appear as banners above the table, using the existing
  messages from `Leaderboard.jsx`.

**Page 4 — Admin › Users** (spec for the admin shell, used in Phase D)
- The same header as participants, with "Admin" active and no points pill.
- A left sidebar card (240px) with the eyebrow "ADMIN CONSOLE" in blue small caps. Group labels in
  small muted text, and items in this order:
  - Dashboard
  - **Content:** Challenges, Challenge configs, Dynamic flags, Hint logs, Submissions
  - **People:** Users, Notifications
  - **Infrastructure:** Docker config, Docker status, Backups
  - **Event:** CTF control, Settings

  The active item is a filled primary pill with white text. Below 992px, the sidebar becomes a
  horizontal scrolling tab strip.
- Page header: H1 "Users" and the muted subtitle "1 registered participant". On the right, an
  outline button "⤓ Export CSV".
- A card with a toolbar: a search input ("Search by name, username or reg. no.") and a "Status"
  select (All, Active, Disabled, Admins). Then a table with these columns:
  - User: avatar, name, "username · REGNO"
  - Email
  - Score (right-aligned)
  - Role: an amber "Admin" chip or a grey "Participant" chip
  - Status: a green dot "Active" or a red dot "Disabled"
  - Actions: square icon buttons for 👁 view activity, ✎ adjust points, 🛡 toggle admin, and
    ⊘ toggle active (red)

### Tasks

- [ ] **B0. Find the name format.** Run this read-only query and look at a few `full_name` values:
  `docker compose exec -T db mariadb -u"$DB_USER" -p"$DB_PASSWORD" "$DB_NAME" -e "SELECT username, full_name FROM users LIMIT 5"`.
  Read the variable names from `docker-compose.yml`. Do not print the password. The mockup shows
  name "Anirudh Reddy B" and reg. no. "24BYB1004", which suggests Google gives names like
  `ANIRUDH REDDY B 24BYB1004`. Write down the real format in the Decisions log.

- [ ] **B1. Backend helpers for the new UI.** Make additive changes only.
  - New `utils/identity.py`: `split_vit_name(full_name, username) -> (display_name, reg_no)`.
    Extract `\b\d{2}[A-Z]{3}\d{4}\b` (case-insensitive) as `reg_no`, and title-case the rest. Fall
    back to `username` when the name is empty. Add unit tests for "ANIRUDH REDDY B 24BYB1004",
    "Jane Doe", None, and "".
  - `/api/session` → `user`: add `display_name`, `first_name`, `reg_no`, `initials`.
  - `ScoringService.get_scoreboard` rows: add `display_name`, `reg_no`. Keep `name` and
    `affiliation` for compatibility.
  - `/scoreboard/api/view`: add `me` (the current user's full row from the uncut `rows`; null for
    admins, see A10).
  - `/api/profile` (`ScoringService.get_user_progress`): add `rank` (from `standings_for`; null
    when hidden, not started, or the user is an admin), `total_points_available`, and
    `first_bloods` count.
  - `/challenges/<id>/api`: add `first_blood` (`{name}` of the earliest `is_first_blood` solve, or
    null), `flag_case_sensitive`, `flag_prefix` (text before `{` in the flag, **never** the flag
    itself), `has_files`. Also add `has_files` to catalog items.
  - Run the full test suite.

- [ ] **B2. Event subtitle setting.** Add the setting `event_subtitle` (string, may be empty). Give
  it an input in Admin › Settings › Event, save it in `update_event_config`, and expose it as
  `session.event.subtitle`. The Challenges hero eyebrow shows it in uppercase, and is hidden when
  empty.

- [ ] **B3. Design system in React.**
  - Add `frontend/src/styles/tokens.css` (the table above), `frontend/src/styles/base.css` (reset,
    body, typography, focus ring `2px solid var(--ca-primary)` offset 2px, `.sr-only`), and
    `frontend/src/styles/components.css`.
  - Add components in `frontend/src/components/ui/`: `Button` (variants primary, amber,
    amber-soft, outline, ghost, danger-outline, icon; sizes sm and md), `Card` (optional `accent`
    top border), `Chip` (tones info, success, warning, danger, amber, neutral, primary), `StatusDot`,
    `Avatar` (initials), `ProgressBar`, `Banner` (tones), `Select`, `SearchInput`, `EmptyState`,
    `Breadcrumbs`, `ConfirmDialog` (a native `<dialog>`).
  - Map categories to icons in `frontend/src/lib/categories.js`.
  - Delete `TerminalPanel.jsx`, `GlitchLogo.jsx`, `Ticker.jsx`, and `components/theme.css` once
    nothing imports them.
  - Theme palettes: the old `site_theme` values (default, graphite, forest, copper, paper) were
    terminal palettes. Keep the setting, but map each value to a different `--ca-primary` only:
    default `#1d5fb8`, graphite `#3b4a5e`, forest `#2f7a4f`, copper `#a5592a`, paper `#1d5fb8`.
    Keep honouring `custom_background_css` by injecting it as today.

- [ ] **B3b. Dark mode (user decision: required).** The mockups are light. Dark mode uses the same
  layout and components with a second set of token values. Components must use tokens only, with
  no hard-coded colours (grep for `#` in `.jsx` and `.css` files outside `tokens.css` when done).
  - **Mechanism:** `<html data-mode="light|dark">`. Do not reuse `data-theme`, which already holds
    the event palette. The preference is `system` (default), `light`, or `dark`, stored in
    `localStorage['ca-mode']`. Wrap every read and write in try/catch, and fall back to `system`.
    `system` follows `prefers-color-scheme` and updates live via `matchMedia(...).addEventListener('change', ...)`.
  - **No flash:** a tiny inline script in `frontend/index.html` `<head>` (and in `templates/base.html`
    for admin, D1) sets `data-mode` before first paint. Also set `color-scheme: light|dark` on `:root`.
  - **Toggle:** in the user menu (B4), a 3-option segmented control "System / Light / Dark" with
    sun, moon, and monitor icons. Put it on the Login and Landing pages too, as a small icon button
    in the corner.
  - **Dark tokens**, under `:root[data-mode="dark"]` in `tokens.css`:

    | Token | Dark value |
    |---|---|
    | `--ca-navy` (header, standing banner) | `#0a1830` |
    | `--ca-navy-ink` (H1/H2) | `#eef3fa` |
    | `--ca-bg` | `#0c1422` |
    | `--ca-surface` | `#131e30` |
    | `--ca-surface-muted` | `#19263b` |
    | `--ca-border` | `#2a3a52` |
    | `--ca-text` | `#e3e9f2` |
    | `--ca-muted` | `#9aabc2` |
    | `--ca-primary` (button fills, active pill) | `#2f6fcf` |
    | `--ca-link` (links, focus ring) | `#7fb2f5` |
    | `--ca-primary-soft` | `#1a3152` |
    | `--ca-amber` / soft / ink | `#f5b041` / `#3a2d12` / `#f7d58c` |
    | `--ca-success` / soft | `#4cc38a` / `#12301f` |
    | `--ca-warning` / soft | `#f0b44c` / `#33270f` |
    | `--ca-danger` / soft | `#f07a70` / `#3a1a18` |
    | `--ca-info` / soft | `#5cc6e6` / `#0f2c38` |

    Add `--ca-link` to the light set as well (`#1d5fb8`), and `--ca-on-primary: #fff` to both.
    Use `--ca-link` for text links and `--ca-primary` for filled backgrounds.
  - Event palettes (B3) set `--ca-primary` in both modes. In dark mode, derive
    `--ca-link: color-mix(in srgb, var(--ca-primary) 55%, white)`.
  - In dark mode, cards use a border instead of a shadow, and rank badges 2 and 3 use
    `#8b97a8` / `#b07a4f`. The dashed placeholder card uses `--ca-border`.
  - **Verify:** check every page in both modes at 1280px and 375px. Text and controls must meet
    WCAG AA contrast: 4.5:1 for body and muted text, 3:1 for borders of inputs and buttons. White
    text on `--ca-primary` must be ≥ 4.5:1. Check with the browser devtools contrast checker, and
    adjust the token, not the component, if one fails. Record the adjustments in the Decisions log.

- [ ] **B4. Header.** Rewrite `frontend/src/components/NavBar.jsx` and
  `frontend/src/components/Notifications.jsx` to match the spec. The popover is anchored under the
  bell, closes on outside click or Esc, lists notifications with a "Mark read" text button, and
  plays a sound as today. The user menu holds Profile and Sign out. Show the header on every route
  except `/` and `/login`.

- [ ] **B5. Challenges page.** Rewrite `frontend/src/pages/Challenges.jsx` to the spec.
  - Keep all current behaviour: search, category, act, unsolved-only, event-status messages, and
    stopping instances (move "Stop all instances" into a small text button under the grid, shown
    only when instances are running).
  - Grouping: group by `challenge.act || 'Challenges'`, and display "ACT I" as "Act I".
  - Keep the `ProgressContext` API unchanged, and add `rank` from B1.

- [ ] **B6. Challenge detail page.** Rewrite `frontend/src/pages/ChallengeDetail.jsx` and
  `frontend/src/components/FlagSubmit.jsx` to the spec.
  - Keep every API call and the explore-branch flow.
  - Add the expiry countdown with `setInterval` every 1 s, cleared on unmount.
  - Add a copy-to-clipboard button.
  - The hint unlock confirmation uses `ConfirmDialog`.
  - Put the instance-card state machine in a small hook, `useInstanceState(id)`.

- [ ] **B7. Leaderboard page.** Rewrite `frontend/src/pages/Leaderboard.jsx` to the spec, using
  `me` from B1 for the banner. Keep live refresh on the Socket.IO events
  (`scoreboard_update`, `scoreboard_freeze`, `scoreboard_visibility`, `connect`) and the 30 s poll.

- [ ] **B8. Profile, Login, Landing, and 404.** None are in the mockup, so restyle them with the
  same components.
  - Profile: a header card with avatar, name, reg. no., and email; a stat row; and a solve history table.
  - Login: a centred card with the logo, "Sign in to CyberArena", the VIT domain note, flash
    messages, and a primary "Continue with Google" button.
  - Landing: navy hero with the wordmark, the event description, primary "Enter the arena", and a
    secondary "Read the guide".
  - 404: an `EmptyState`.

- [ ] **B9. Verify Phase B.**
  - `npm --prefix frontend run lint` and `npm --prefix frontend run build` pass.
  - Run the preview (`--arena`), then go through every page as `preview-player` and `preview-admin`
    at 1280px and 375px widths. Check no horizontal scroll, keyboard focus visible on every control,
    and contrast of muted text ≥ 4.5:1.
  - Update `tests/browser_arena.py` selectors that targeted old text such as "SUBMIT FLAG" or
    "[ ENTER THE ARENA ]", and run it.

---

## Phase C — Guide page (React)

- [ ] **C1. Move the guide into React.** It is currently the Jinja page `templates/about.html`
  served at `/about`, which uses Bootstrap accordions and the old look.
  - Add a React route `/guide` → `frontend/src/pages/Guide.jsx`.
  - Flask: add `@app.get('/guide')` returning `arena_page() or render_template('about.html', ...)`,
    and make `/about` redirect (301) to `/guide`, keeping `#anchors`. The guide must work **signed
    out** too, because the landing page links to it. Do not wrap it in `ProtectedRoute`, and show
    the header only when signed in.
  - Update links in NavBar, Landing, Challenges hero, the "Stuck?" card, and admin base.
- [ ] **C2. Guide layout.**
  - Same container width as the other pages.
  - Left column: a sticky table of contents with section links (scroll-spy highlighting is
    optional).
  - Right column: the sections as cards, each with a numbered badge (01–05) and an H2:
    1. The challenge format
    2. How to play (a 3-step checklist with numbered circles)
    3. Scores & standings (explain static vs dynamic points, first-blood bonus, hint costs; read the
       actual `first_blood_bonus` from a new `session.event.first_blood_bonus` field)
    4. Rules of engagement
    5. Need a hand?
  - Add a new section **"Your first solve"** between 2 and 3: a worked walkthrough using a Docker
    challenge (open challenge → Start instance → open the connection → find the flag → paste →
    submit → see points). Use mock screenshots made from the real UI components, not images.
  - End with an amber-soft CTA card: "Open challenges" (signed in) or "Sign in to compete".
  - Keep all existing copy from `templates/about.html`. Show the act-system sentence only when the
    act system is enabled (from the catalog `act_system` flag or a new `session.event.act_system`).
- [ ] **C3. Verify.** Visit `/guide` signed out and signed in, and check that `/about#rules`
  redirects and scrolls to Rules. Update `tests/test_ui.py` public paths (`/about` now returns 301).

---

## Phase D — Admin console redesign (Jinja + Bootstrap, restyled)

> **Style source (supersedes colours, fonts, radii and the header described below):**
> `docs/design/style-guide.md` (revision 2). That means three colours (white, navy `#123A73`,
> slate), Times New Roman throughout, square corners, no shadows, and no emoji (including the
> ✗/⚠️ characters in `backups.html` and `dynamic_flags.html`). Copy the token values from
> `frontend/src/styles/tokens.css` once the R1 restyle is merged. Use
> `static/images/brand/wordmark-*.png` in the header and `static/images/brand/favicon.svg`.

**Approach (decided):** keep the admin pages server-rendered. Keep the routes and inline
JavaScript. Keep Bootstrap's JS (modals, collapse, dropdowns) and grid, but replace the
terminal look entirely.
- New stylesheet `static/css/cyberarena.css`: the same tokens as B3, plus Bootstrap 5 variable
  overrides (`--bs-body-bg`, `--bs-body-color`, `--bs-primary`, `--bs-border-color`,
  `--bs-border-radius`, `--bs-font-sans-serif`, …), and component classes that mirror the React
  ones: `.ca-card`, `.ca-card--accent`, `.ca-chip--{tone}`, `.ca-btn--{variant}`, `.ca-table`,
  `.ca-toolbar`, `.ca-page-header`, `.ca-stat`, `.ca-empty`, `.ca-status-dot`, `.ca-avatar`.
- Remove `static/css/design.css`, `static/css/arena-console.css`, `static/css/style.css`, and
  `static/js/theme.js` from `base.html`. Delete them when nothing references them, and update tests.
  Admin pages follow the same light/dark mode as the participant site (B3b): same
  `localStorage['ca-mode']` key, same toggle in the user menu, and `data-bs-theme` set to match
  `data-mode` so Bootstrap modals and dropdowns switch too. `cyberarena.css` contains both token
  sets. Drop the solid-black admin background (this supersedes request 7 in AGENT.md; note that in
  the Decisions log).

**Rules for every template rewrite:** before editing a template, list every `id=`, `name=`,
`data-*` attribute, and `url_for(...)` it uses, and every JS function it defines. After the
rewrite, the same IDs, names, and endpoints must exist. Then click through every button on that
page in the preview. Change markup and classes only; do not change the route handlers in this
phase (except for the new endpoints listed).

- [ ] **D1. Shell.**
  - Rewrite `templates/base.html`. Its header must be visually identical to the React header (B4).
    Use server data for the username, initials, and admin flag. The bell uses
    `static/js/notifications.js`, restyled. Keep the flash messages, but restyle them as `Banner`s
    at the top of the content area.
  - Rewrite `templates/admin/_sidebar.html` with the grouped navigation from the Page 4 spec. Add
    **Submissions** (`admin.submissions`), which currently is not in the sidebar.
  - Add a block `admin_page_header(title, subtitle, actions)` as a Jinja macro in
    `templates/admin/_macros.html`, plus macros for `stat`, `chip`, `status_dot`, `avatar`, and
    `empty_state`.
  - Every admin template uses the layout: sidebar, then the page header macro, then cards.
- [ ] **D2. Dashboard** (`templates/admin/dashboard.html`, `admin.dashboard`).
  - Stat tiles: Participants, Challenges (visible/total), Submissions, Solves, Running instances,
    and Event status (chip + start/end time). Add the missing counts in the route.
  - A "Recent solves" table (user with avatar, challenge, points, first-blood chip, relative time).
  - A "Quick actions" card: New challenge, Upload Docker challenge (Phase E), Send notification,
    Pause/Resume event.
- [ ] **D3. Challenges list** (`templates/admin/challenges.html`).
  - Page header with an actions split-button: "New challenge" (manual) and "Upload Docker
    challenge" (E3).
  - Toolbar: search, category filter, and sort (keep the `?sort=&order=` params).
  - Table columns: name (with "Docker" and "Hidden" chips), category chip, act, points (current/initial),
    solves, enabled toggle (keep `toggle-enabled`), and actions (edit, delete with confirm dialog).
- [ ] **D4. Create and edit challenge** (`create_challenge.html` 568 lines, `edit_challenge.html`
  880 lines).
  - Rebuild both as one sectioned form layout in a shared include,
    `templates/admin/_challenge_form.html`. Branch on `challenge` presence for edit-only parts.
  - Sections as cards: **Basics** (name, category with a datalist of existing categories,
    difficulty, author, act/unlocks-act if the act system is on, description with a live preview),
    **Scoring** (static/dynamic toggle; initial, minimum, decay; a live "points after N solves"
    preview computed in JS with the same formula as `ScoringService`), **Flags** (A4 flag type,
    primary flag, case sensitivity, regex, additional flags repeater), **Hints** (repeater with
    cost, order, requires), **Files & images** (dropzone plus the existing list with delete),
    **Docker** (enable toggle, image select from `admin.list_docker_images` plus a manual field,
    connection template with a `{host}`/`{port}` hint, flag path, "Test start" button optional),
    **Visibility** (visible, max attempts).
  - Add a sticky footer bar with "Cancel" and "Save challenge".
  - Fix while there: `create_challenge` ignores `docker_image_manual` and `docker_flag_path`, which
    only edit handles. Handle both in create.
- [ ] **D5. Challenge configs** (`branching.html`, 655 lines). Restyle it into three cards:
  "Unlock modes" (table of challenges with a select per row), "Prerequisites" (an add form and a
  list), and "Flag-based unlocks" (flags table with an "unlocks →" select). Keep all the existing
  fetch calls. Add a simple read-only dependency list ("A → B") from `/admin/branching/connections`.
- [ ] **D6. Dynamic flags** (`dynamic_flags.html`): restyle it. The verify form is a card with a
  user select, challenge select, and flag input, and shows the result as a Banner. The table lists
  Docker challenges with their prefix and running instances. After A3, update the wording to "flags
  are derived from FLAG_HMAC_SECRET".
- [ ] **D7. Hint logs** (`hint_logs.html`): a toolbar (search user/challenge, date range) and a
  table (time, user with avatar, challenge, hint #, cost). Keep `/admin/hint-logs/api`.
- [ ] **D8. Submissions** (`submissions.html`): a toolbar (user, challenge, correct/incorrect
  filter) and a table with a correct/incorrect chip. Keep "Export CSV" (`admin.export_submissions`).
- [ ] **D9. Users** (`users.html`, `user_activity.html`), exactly to the Page 4 spec.
  - Search and status filter run client-side over the rendered rows. Use `data-search` on each row,
    containing name, username, reg no, and email.
  - New route `GET /admin/users/export` → CSV (id, username, display name, reg no, email, score,
    solves, role, status, created_at, last_login). Quote fields and neutralise leading `= + - @`
    to prevent CSV injection.
  - The "adjust points" pencil opens a modal (delta and reason, posting the existing JSON).
  - User activity page: a header card (avatar, name, reg no, email, role/status chips), stat
    tiles, a paginated solves table, a hints table, and recent submissions.
- [ ] **D10. Notifications** (`notifications.html`): a two-column layout. The left card is
  "Compose" (title, body, play sound toggle, Send). The right card is "Sent" (list with time,
  sender, read count if cheap, and a delete button calling `/api/notifications/<id>/delete` with CSRF).
- [ ] **D11. Docker config** (`docker_settings.html`): sectioned cards. **Engine** covers hostname,
  TLS, and certificates (textareas collapsed by default). **Allowed images** is a textarea with one
  per line, plus the list of local images with an "allow" button. **Limits** covers per-user,
  global, CPU %, memory MB, and port range. **Lifetimes & cleanup** covers lifetime, revert
  cooldown, and the cleanup toggles. Show a connection-status chip at the top (reuse
  `_ensure_docker_client`).
- [ ] **D12. Docker status** (`docker_status.html`): stat tiles (running, expired, error,
  ports in use / range size), and an instances table (user, challenge, port, status chip, started,
  expires countdown, delete). Keep "Delete all" behind a confirm dialog.
- [ ] **D13. Backups** (`backups.html`, 397 lines): a "Create backup" card, an "Upload backup"
  card (dropzone, `.sql.gz`), and a backups table (name, created, size, auto/manual chip, download,
  restore (typed-confirmation dialog: type the backup name), delete). Show the schedule from
  Settings › System, read-only, with a link.
- [ ] **D14. CTF control** (`ctf_control.html`):
  - A large status card (status chip, plus a countdown to start or end), with the Pause/Resume
    primary action.
  - A "Schedule" card (start and end `datetime-local` inputs in the platform timezone, a timezone
    label, Save and Clear schedule).
  - A "Scoreboard" card that moves the visibility and freeze toggles here from Settings. Keep
    posting to `update_event_config`, or add a small dedicated endpoint, but keep the socket emits.
- [ ] **D15. Settings** (`settings.html`): tabs or cards for:
  - **Event:** name, subtitle (B2), description, logo upload with preview.
  - **Scoring:** first-blood bonus, decay function, with an explanation.
  - **Appearance:** palette radio (B3 mapping, showing swatches), custom background CSS behind an
    "Advanced" disclosure.
  - **System:** timezone, backup frequency.
  - **About:** Flask version, app version.

  Remove the fake POST (A9).
- [ ] **D16. Error pages.** Restyle `templates/errors/404.html` and `500.html` with `.ca-empty`.
  Leave the legacy participant Jinja templates (`challenges.html`, `challenge_detail.html`,
  `scoreboard.html`, `index.html`, `login.html`, `profile.html`, `countdown.html`,
  `ctf_status.html`) working but unstyled beyond inheriting the new `base.html`. They are only
  fallbacks when the React build is missing. Do not redesign them.
- [ ] **D17. Verify Phase D.**
  - Every admin page loads (extend `test_admin_pages` with `admin.submissions`,
    `admin.ctf_control`, `admin.docker_settings`, `/admin/users/export`, and `/admin/users/1/activity`).
  - Every form and button works in the preview.
  - At 375px width, there is no horizontal page scroll (tables may scroll inside their card).
  - Run `tests/browser_arena.py` after updating its admin selectors.

---

## Phase E — Upload Docker files to create challenges

**Goal:** an admin can create a working Docker challenge from the browser in one flow, without a
shell. Today they must `docker build` or `docker load` on the host, add the image to the allowlist,
and then fill the challenge form (see README "Docker challenges").

**Supported inputs** (one file per upload):
1. **Build context archive**: `.zip`, `.tar`, `.tar.gz`, or `.tgz` containing a `Dockerfile` at the
   root or in exactly one top-level folder. This builds an image.
2. **Saved image**: the `.tar` output of `docker save`, detected by `manifest.json` at the archive
   root. This loads the image.
3. Optional **`challenge.yml`** in a build context, which pre-fills the form:
   ```yaml
   name: Roman Challenge
   category: Crypto
   difficulty: easy
   points: 50            # initial_points; dynamic: false unless min_points/decay given
   description: |
     Recover the original message from a Roman archive fragment.
   flag_mode: dynamic    # dynamic | static
   flag_prefix: CYS
   flag: CYS{...}        # only for static
   flag_path: /flag.txt  # optional; otherwise the app reads $FLAG
   connection: http://{host}:{port}
   hints:
     - { content: "Think about Caesar.", cost: 10 }
   ```
   Parse it with `yaml.safe_load` only. Add `PyYAML` to `requirements*.txt` if it is not already
   there, with a pinned version.

### Tasks

- [ ] **E1. Limits and storage.**
  - Add config `DOCKER_UPLOAD_MAX_MB` (default 500) and `DOCKER_UPLOAD_FOLDER` (default
    `<UPLOAD_FOLDER>/../docker_uploads`, **outside** `UPLOAD_FOLDER`).
  - Raise `MAX_CONTENT_LENGTH` only for the upload route: check the size in the route, and set the
    global value to `max(existing, DOCKER_UPLOAD_MAX_MB)`.
  - Add a `location = /admin/docker/uploads { client_max_body_size 500M; }` override in both nginx
    confs, with the proxy settings copied from the main location.
- [ ] **E2. Service `services/docker_builder.py`.**
  - `inspect_upload(path) -> dict`: detect the kind (build context or saved image), find the
    Dockerfile directory, and parse `challenge.yml`. Return `{kind, dockerfile_dir, manifest, warnings}`.
  - Safe extraction into a fresh temp dir under `DOCKER_UPLOAD_FOLDER/<job_id>/`. Reject absolute
    paths, `..` components, symlinks and hardlinks pointing outside, device files, and archives over
    10,000 entries or 2 GB uncompressed (zip-bomb guard). Write unit tests with crafted archives
    for each rejection.
  - `build_image(job_id, context_dir, tag)`: use `docker_client.api.build(path=..., tag=...,
    rm=True, forcerm=True, pull=True, decode=True)`, streaming log lines into Redis list
    `docker_job:{job_id}:log` (cap 2,000 lines) and status into `docker_job:{job_id}`
    (`queued|building|loading|done|error`, `image`, `exposed_ports`, `error`). TTL 24 h.
  - `load_image(job_id, tar_path)`: `docker_client.images.load(...)`. Record the loaded tags. If an
    image has no tag, tag it.
  - Tag scheme: `cyberarena/<slug>:<YYYYmmddHHMMSS>`, where `slug` is from the challenge name or
    the archive name (lowercase `[a-z0-9-]`).
  - After success: inspect `Config.ExposedPorts`. Error clearly if there are none ("Add an EXPOSE
    line to your Dockerfile"). Warn if there is more than one (the orchestrator uses the first, see
    `container_manager.py:256-260`). Add the image to `DockerSettings.allowed_repositories` if it is
    not allowed.
  - Run the job in a background thread with an app context
    (`threading.Thread(target=..., daemon=True)`, like the reconciliation thread in `app.py`).
    Gunicorn uses gevent, so make sure the docker SDK calls do not block other requests (test with
    two concurrent page loads during a build). Delete the temp dir when the job ends.
  - Building is allowed on the production host (user decision: uploaders are admins and are
    trusted with root-equivalent access). Building an uploaded Dockerfile runs with Docker-socket
    privileges. Keep it admin-only and behind CSRF, log it with
    `log_audit_event(action='DOCKER_IMAGE_BUILD', details={job_id, tag, filename, sha256})`, and
    state the trust model in the README.
- [ ] **E3. Routes** in `routes/admin.py` (admin and CSRF protected by A2):
  - `GET /admin/docker/uploads/new` renders the wizard.
  - `POST /admin/docker/uploads` (multipart `archive`) saves the file in streaming chunks, computes
    sha256, calls `inspect_upload`, starts the job, and returns `{job_id, kind, manifest, warnings}`.
  - `GET /admin/docker/uploads/<job_id>` returns the job status and the last N log lines (poll every 2 s).
  - `POST /admin/docker/uploads/<job_id>/challenge` takes the challenge form fields and creates the
    challenge with `docker_enabled=True` and `docker_image=<built tag>`. Reuse the creation logic
    by extracting it from `create_challenge` into a function
    `_create_challenge_from_form(form, files)`, so that both routes share it and A4 flag-mode rules
    apply. It redirects to the edit page.
- [ ] **E4. Wizard UI** `templates/admin/docker_upload.html` (Phase D styling), in three steps:
  1. **Upload:** a dropzone, accepted types, the size limit, and a short "What should the archive
     contain?" box. It explains: a Dockerfile with `EXPOSE <port>`; the app must read the flag from
     the `FLAG` environment variable or from the file at `flag_path`; and a sample `challenge.yml`
     template (with a "Download template" link served from `static/docker/challenge.yml.example`).
     Show upload progress with `XMLHttpRequest.upload.onprogress`.
  2. **Build:** a status chip and a live log console (mono, dark well, auto-scroll, "Copy log").
     On error, show the message and "Try again".
  3. **Details:** the challenge form pre-filled from `challenge.yml` and the image inspection
     (exposed port shown read-only, connection template default `http://{host}:{port}` for
     80/8080/3000/5000, or `nc {host} {port}` otherwise). Then "Create challenge" and an optional
     "Test instance" button. The test instance starts a container as the admin, shows the
     connection, verifies the `FLAG` env is set via `container.exec_run('printenv FLAG')`, and
     stops it.

  Link the wizard from the D2 quick actions, the D3 header, and the D11 Docker config page.
- [ ] **E5. Also allow replacing the image of an existing challenge.** In the edit form's Docker
  section, add "Upload new version". It runs the same job, then updates `docker_image` to the new
  tag after confirmation. Running instances keep the old image until restarted, and the UI says so.
- [ ] **E6. Example and tests.**
  - Add `challenges/examples/hello-web/` (a tiny Flask or `python -m http.server` app that prints
    `$FLAG`, with a Dockerfile with `EXPOSE 8000`, and a `challenge.yml`).
  - Unit tests: archive safety (E2), `challenge.yml` parsing (valid, invalid YAML, unknown keys
    ignored with a warning), route auth/CSRF, and job status JSON. Mock the docker client (follow
    the mocking style already in the tests; `grep -n "Mock\|patch" tests/*.py`).
  - Manual end-to-end with Docker Desktop: zip `hello-web`, upload, build, create, start the
    instance as a player in the preview, read the flag, submit it, and check that points are awarded.
    Then repeat with `docker save` of the same image as a `.tar`.
- [ ] **E7. Docs.** Rewrite README "Docker challenges" around the upload flow. Keep the manual CLI
  path as "Advanced". Document the `challenge.yml` schema and the `FLAG` contract.

---

## Phase F — Full bug triage sweep

Phase A fixed the confirmed bugs. Now sweep every feature end to end and log what you find.

- [ ] **F1. Create `docs/triage.md`** with this table, one row per check below:
  `| Area | Check | Result (pass/fail) | Severity | Fix commit / note |`
- [ ] **F2. Run each check in the preview**, as player and as admin. For each failure, add a
  regression test, fix it, and record it. Severity levels:
  - **critical:** data leak, wrong score, auth bypass
  - **high:** a feature is broken
  - **medium:** a wrong message or state
  - **low:** cosmetic

  **Auth & session**
  - Sign-in redirect keeps `?next=` (local paths only; `//evil.com` is rejected; see `_local_next`).
  - A deactivated user's existing session is rejected on the next request.
  - Logout clears the session, and Back does not show protected data.
  - A non-admin gets a redirect or 403 on every `/admin/*` URL, including JSON APIs.
  - `/api/session` never exposes another user's data.

  **Challenges & visibility**
  - Hidden, disabled, and locked (prerequisite, flag_unlock) challenges never appear in the
    catalog, detail, hints, files, or container APIs for players.
  - The act system on/off changes grouping and gating. Solving an `unlocks_act` challenge reveals
    the next act.
  - Event `not_started`, `paused`, and `ended`: the catalog is empty with the right banner;
    submit, hint, and container start are refused; admins bypass.

  **Flag submission**
  - Correct, incorrect, whitespace-padded, case-insensitive, regex, and multiple-flag cases.
  - `max_attempts` blocks after N and shows remaining attempts.
  - Rate limit (10/min) message.
  - Double-click / concurrent submit gives exactly one Solve (fire 5 parallel requests).
  - Branching: the first solve via an additional flag unlocks the target; explore with another flag
    unlocks the second path with no extra points; re-exploring the same path is refused.
    Also check `routes/challenges.py:489-499`: if the matched flag's target is already unlocked
    during a *first* solve, the code returns 400 **without recording the solve**. Decide and fix:
    the solve should still be recorded.

  **Scoring**
  - Static points, dynamic decay (log and parabolic) after 1, 2, and N solves.
  - First-blood bonus on static and dynamic challenges, counted exactly once.
  - Hint costs subtract. A manual adjustment of ±N appears in the score, the activity page, and
    the scoreboard.
  - The score is identical across `/api/profile`, the header pill, the leaderboard, admin Users,
    and admin user activity.
  - Deleting a challenge removes its solves from everyone's score, refreshes the scoreboard cache,
    and does not crash on hints with unlocks.
  - Tie-break is the earlier last solve.

  **Scoreboard**
  - Visible/hidden toggle emits live and the React page reacts without reload.
  - Freeze: players see the snapshot, admins see live; unfreeze restores.
  - Near my rank works beyond the top 100 (existing test).
  - Admin accounts never appear in standings, and admin flag tests create no solves (A10).

  **Hints**
  - A prerequisite hint is enforced. A double unlock is refused.
  - A zero-cost hint works. Content is never sent before unlock (check the JSON).

  **Containers**
  - Start, restart, stop, expiry auto-cleanup, auto-stop on solve.
  - Per-user and global limits; port range exhaustion message.
  - Revert cooldown message. **Known bug (found in A8 review):** `revert_container` sets
    `last_revert_time` on the old, now-stopped instance, and `start_container` creates a fresh
    instance without it, so the cooldown is never enforced. Carry `last_revert_time` onto the
    new instance and test two quick restarts.
  - The reconciliation loop marks containers killed outside the app as stopped.
  - The connection string uses `CHALLENGE_BIND_ADDRESS`/host correctly.
  - The dynamic flag works with `FLAG` env and with `docker_flag_path`.

  **Admin functions**
  - Every action on every admin page from Phase D:
    - create, edit, delete challenge
    - files and images upload/delete
    - flags add/delete
    - hints add, edit, delete, reorder
    - branching add/delete
    - toggle enabled
    - users admin/active/adjust/export
    - notifications send/delete (live)
    - docker settings save
    - docker status delete one/all
    - dynamic flag verify
    - backups create, download, upload, restore, delete (restore on the preview SQLite only, or
      against a disposable MariaDB container, **never the live DB**)
    - CTF control schedule/pause/resume/clear
    - all settings forms
  - Confirm each change persists after a reload and invalidates the relevant cache
    (`Settings.clear_cache`, `cache_service.invalidate_*`).

  **Notifications**
  - Live delivery, unread count, mark read, delete removes it live, sound toggle.

  **Security spot checks**
  - Every non-GET route rejects a missing CSRF token (write one parametrised test that walks
    `app.url_map` and posts without a token to every rule whose methods include POST, PUT, or
    DELETE. Expect 400, 401, 403, 404, or a redirect, never 200 or 500).
  - Challenge description and notification body render as text, not HTML (XSS) in React and Jinja.
  - `/scoreboard/api/stats` is public. Decide whether it should need login, and log the decision.
  - Uploaded challenge files with `.html` or `.svg` are served as attachments (`as_attachment=True`
    is already set; confirm the headers).

- [ ] **F3. Server error sweep.** With the preview running, tail its log and look for any traceback
  produced during F2. Each traceback is a bug: fix it and add a test.

---

## Phase G — Wrap up

- [ ] **G1. Update [AGENT.md](AGENT.md).**
  - Add requests 8 (redesign), 9 (Docker upload), and 10 (bug triage) to "User requests".
  - Replace the old theme/terminal notes in "Implementation and decisions".
  - Update every row of "Jump directly to the code" (new components, `Guide.jsx`,
    `cyberarena.css`, `_macros.html`, `docker_builder.py`, `docker_upload.html`, `identity.py`).
  - Record the verification results honestly: which tests ran, which manual checks were done, and
    what was not verified.
- [ ] **G2. Update README** (Docker upload, backups folder change, `/guide`).
- [ ] **G3. Final check.**
  - Full unit test suite, lint, build, and browser smoke tests all pass.
  - `docker compose up -d --build --wait blackbox` succeeds locally, and `/health` is healthy.
  - Spot-check `/challenges/`, `/guide`, `/scoreboard/`, and `/admin/users` on the deployed
    instance. Do not submit flags on the live event.
- [ ] **G4. Open a PR** from `redesign-and-triage` to `main`, with a summary per phase, screenshots
  of the four mockup pages next to the implementation, and the link to `docs/triage.md`.

---

## Decisions log

| Date | Task | Decision | Why |
|---|---|---|---|
| 2026-11-21 | A1 | Reuse the sidecar's named `backups` volume and give the app user ownership of its root at startup. | Preserve existing sidecar archives and let the app migrate backups into the shared volume. |
| 2026-11-21 | A10 | Admins do not participate: they are excluded from standings, and their flag submissions are validated but never scored. | User decision |
| 2026-11-21 | B3b, D | The new design ships light and dark modes, following the system setting by default with a manual toggle. | User decision |
| 2026-11-21 | Style rev. 2 | The user rejected the first visual pass as too AI-looking. New direction: three colours (white, navy, slate), Times New Roman throughout (monospace only for flags and connection strings), square corners, no shadows, no emoji, subtle motion. Amber appears only in the logo. See docs/design/style-guide.md. | User decision |
| 2026-11-21 | E2 | Building uploaded Dockerfiles is allowed on the production host. Uploaders are admins and are trusted with root-equivalent Docker access. | User decision |
| 2026-11-21 | B0 | Use the supplied VIT name examples to implement and test registration number parsing. | The live database query was skipped as requested because this worktree has no database access. |
| 2026-11-21 | D1 | The admin shell uses the shared light and dark CyberArena palette. | The revision 2 style guide supersedes the solid-black admin background in AGENT.md. |
