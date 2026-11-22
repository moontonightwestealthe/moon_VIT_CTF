# Sunset: solution (do not include in the upload)

1. Download the image: `curl -s -o sunset.png http://HOST:PORT/sunset.png`.
2. The `tEXt` metadata (`exiftool sunset.png`) is a decoy: "Nothing to see here."
3. Look past the image data. `strings sunset.png | tail -2` (or a hex editor after `IEND`) shows
   a trailing line `note=Q1lTe...`.
4. Base64-decode the value:

   ```
   strings sunset.png | grep '^note=' | cut -d= -f2- | base64 -d
   ```

   Without `strings` (for example in Git Bash), `grep -a '^note=' sunset.png` finds the same line.
5. That prints your personal flag, `VIT{...}`. Each participant's flag is different, so submit
   the one from your own instance.
