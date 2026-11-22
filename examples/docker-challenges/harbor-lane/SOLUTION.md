# Harbor Lane: solution (do not include in the upload)

All people, handles and sites are fictional and served by the challenge container.

1. `/team` says portal usernames are lower-case first names, so the head baker is `mira`, and
   that she posts on Crumbs as `@mira_bakes`.
2. Open her Crumbs profile: `/crumbs` → search `mira_bakes` (or go to `/crumbs/@mira_bakes`).
3. A post reads "Five years ago today I brought home my very first pet. Happy gotcha day,
   Biscuit!".
4. The staff portal's security question is "what was the name of your first pet?":

   ```
   curl -s "http://HOST:PORT/portal?user=mira&answer=biscuit"
   ```
5. The page prints your personal flag, `VIT{...}`. Each participant's flag is different, so submit
   the one from your own instance.
