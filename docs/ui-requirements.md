# Local UI verification

Install `requirements-dev.txt` and build the React app with `npm --prefix frontend ci` and `npm --prefix frontend run build`.

Run the browser fixture on loopback:

```powershell
.\.venv\Scripts\python.exe scripts/preview_ui.py --arena
```

The fixture uses SQLite and fake Redis with disposable data. It exposes `/_preview/as/preview-player` and `/_preview/as/preview-admin` only in this preview process. Use a separate browser context for each role. Restart the preview to reset it.

With Microsoft Edge installed, run the participant and admin browser smoke tests:

```powershell
.\.venv\Scripts\python.exe tests/browser_arena.py
```

Run the Flask route, access control, scoring, and query-count tests with `python -m unittest discover -v`. The Google callback tests mock Google's verified claims. Complete a browser login with a real VIT Workspace account to validate a configured deployment.

For the retained server-rendered fallbacks, start `scripts/preview_ui.py` without `--arena`, then run `tests/browser_ui.py` followed by `tests/browser_competition.py`.
