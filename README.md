# CyberArena

CyberArena is an individual capture-the-flag competition platform. The participant interface is the CyberArena React application. Blackbox supplies the Flask backend, admin console, MariaDB data model, Redis cache, Socket.IO events, and Docker challenge orchestration.

See [AGENT.md](AGENT.md) for the implementation map, test coverage, and handoff status.

## Run locally with Docker Desktop

1. Copy `.env.example` to `.env` if the local deployment has not created one. Use a random `SECRET_KEY` of at least 32 characters and a persistent random `FLAG_HMAC_SECRET`. Preserve the HMAC secret on an existing deployment.
2. For this local Docker profile, set `FLASK_ENV=development`, `APP_BIND_ADDRESS=127.0.0.1`, and `GOOGLE_REDIRECT_URI=http://localhost:8000/auth/google/callback`.
3. Start the application, database, and cache:

   ```sh
   docker compose up -d --build blackbox
   docker compose ps
   ```

4. Open [CyberArena](http://localhost:8000). Verify the app, database, and Redis via [health](http://localhost:8000/health). The web image builds the React bundle and serves it through Flask on the same origin as the API.

### Google sign-in and administrators

1. Create or select a Google Cloud project. In **Google Auth Platform → Branding**, configure the app name and support email. Under **Audience**, choose Internal for a project in the VIT Workspace organization or External for a project outside it. [Google consent setup](https://developers.google.com/workspace/guides/configure-oauth-consent)
2. In **Clients**, create an OAuth client of type **Web application**. Add your exact `GOOGLE_REDIRECT_URI` to **Authorized redirect URIs**. For the local profile, use `http://localhost:8000/auth/google/callback` and open the site using `localhost`. [Google web server OAuth guide](https://developers.google.com/identity/protocols/oauth2/web-server#createcred)
3. Copy the credentials to your local `.env` as `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`. Set `GOOGLE_ADMIN_EMAILS` to a comma-separated list of actual `@vitstudent.ac.in` addresses.
4. Reload the app configuration with `docker compose up -d --force-recreate blackbox`. An allowlisted organizer can sign in and open `/admin/`. Signed-in organizers can grant or revoke the admin role of other linked accounts from **Users**.

The app requires a verified `@vitstudent.ac.in` email and a matching Google Workspace hosted-domain claim. It links returning accounts by Google subject. The web app requests only the OpenID, email, and profile scopes.

For a hosted deployment, set the callback to the exact public HTTPS URL and use `FLASK_ENV=production` behind an HTTPS reverse proxy. Configure the application bind and trusted proxy counts for the deployment.

### Upgrade an existing database

Back up the database before upgrading. The Docker entrypoint runs `scripts/ensure_docker_schema.py`, which creates missing tables and calls the individual/OAuth schema migration. That migration adds the unique Google subject column, drops password hashes and the retired flag-abuse table, and rebuilds any legacy frozen scoreboard as an individual snapshot.

A matching verified Workspace email can link an existing participant row once. Solves, submissions, and hint purchases follow their recorded user ID. Historical records with only shared ownership have no individual recipient. Start new instances for participants with containers launched before the individual cutover.

### Docker challenges

- In **Admin → Docker Config**, configure the engine, allowed image names, resource limits, instance lifetimes, and port range. For a locally mounted Docker socket, `DOCKER_GID` must match the socket's group.
- Build or load your challenge images into the configured Docker engine. Then use **Admin → Challenges** to select the image, challenge port, connection string, and optional path for the generated flag.
- The orchestrator starts and stops each instance and publishes the assigned host port. **Docker Status** shows instances. **Dynamic Flags** displays and verifies container flags. Keep `FLAG_HMAC_SECRET` fixed across restarts.
- Use **Backups** for manual backups and restore, and **Settings → System Settings** for the scheduled backup interval.

### Import Roman Challenge

The Roman archive puzzle comes from `backend/roman-challenge.tar` in the CyberArena source repository. The local image adapter preserves the puzzle and reads the individual flag that Blackbox supplies to each instance.

```sh
docker load -i /path/to/roman-challenge.tar
docker build -t ctf-cyberarena-roman:local challenges/roman
docker compose exec -T blackbox python scripts/import_roman_challenge.py
```

The importer registers a visible 50-point Crypto challenge and adds its image to the allowlist if needed. Repeating the import keeps the existing challenge and its scores. Compose uses `APP_BIND_ADDRESS` for challenge ports by default. Set `CHALLENGE_BIND_ADDRESS` to override it.

## Development and verification

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm --prefix frontend ci
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m unittest discover -v
```

See [UI verification](docs/ui-requirements.md) for the disposable browser preview.
