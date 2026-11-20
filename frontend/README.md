# CyberArena React frontend

Vite builds the participant application. Flask serves the production bundle through `routes/arena.py` and provides the same-origin HTTP APIs and Socket.IO connection.

```sh
npm ci
npm run build
```

The build writes `dist/`. For Vite development, run `npm run dev` with a local Flask backend on port 5000. Vite's base path is `/arena-assets/`. Use the Flask-served bundle for manual Google sign-in so the browser starts and finishes the flow on the same origin.

Frontend API calls use the Flask session and the CSRF token from `GET /api/session`. The local browser preview in `scripts/preview_ui.py --arena` uses disposable fixture accounts.
