# Postcard: solution (do not include in the upload)

1. The page shows a base64 string (it ends in `=`). Decode it:

   ```
   curl -s http://HOST:PORT/postcard.txt | base64 -d
   ```
2. The result looks like `JZF{...}`. "Julius" and "a short walk" point to a Caesar cipher.
   `J` → `C` is a shift of 7, so shift every letter back by 7 (digits and braces are unchanged):

   ```
   curl -s http://HOST:PORT/postcard.txt | base64 -d | tr 'H-ZA-Gh-za-g' 'A-Za-z'
   ```
3. That prints your personal flag, `CYS{...}`. Each participant's flag is different, so submit
   the one from your own instance.
