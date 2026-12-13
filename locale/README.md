# Translations

The site is in English. Hebrew is set up so a translator only has to add one file:
`locale/he/LC_MESSAGES/django.po`. The build turns it into the `.mo` file the site reads, so `.mo` files are never
committed. Until that file exists, the site offers no Hebrew at all. Once it is compiled, Hebrew and the language
switcher appear on every page that is translated, so commit the file when the pages read well in Hebrew.

You need GNU gettext (`msgfmt`). On Fedora: `sudo dnf install gettext`. On Debian or Ubuntu: `sudo apt install gettext`.

## Translate

1. Collect the strings into `django.po`. Run this again whenever the English text changes; your translations are kept.

   ```bash
   uv run python manage.py makemessages -l he --ignore=.venv --ignore=staticfiles --add-location file --no-obsolete
   ```

2. Fill in each `msgstr` in `locale/he/LC_MESSAGES/django.po`.
   - Keep every placeholder, such as `%(name)s`, exactly as written. Move it wherever Hebrew needs it.
   - An entry with `msgctxt "date format"` is a Django date format, such as `l, j בF Y`. See the `date` filter in the
     Django docs.
   - An entry with `msgctxt "Hebrew month"` must be exactly the Hebrew month as the site shows it, such as `אדר א׳`
     (with `׳`, not an apostrophe). Then the month shows once instead of twice.
   - Read the `#.` comments above an entry. They explain where the text appears.

3. Compile and look at the result:

   ```bash
   uv run python manage.py compilemessages --ignore=.venv
   uv run python manage.py runserver
   ```

   Then switch the language to עברית with the switcher in the navbar.

4. Commit only `django.po`.

## Find text that is not marked for translation

Fill a throwaway copy with bracketed English, compile it and look at the site. Any text without `⟦ ⟧` is not marked:

```bash
cd locale/he/LC_MESSAGES
cp django.po django.po.bak
msgen django.po.bak | msgfilter -o django.po sed -e 's/^/⟦/' -e 's/$/⟧/'
```

Put your real file back with `mv django.po.bak django.po` when you are done.

## What stays in English

- The `.ics` calendar feed. Cloudflare caches it by URL alone, so it must be the same for every subscriber. See
  `docs/feed-caching.md`.
- Hebrew dates such as `כ״ג אייר`. They are already Hebrew, and they are part of each event's ID.
- The `Close` button labels in pop-up messages and dialogs. They come from libraries that have no Hebrew.

Login, signup, password and email pages, and form errors, come from Django and django-allauth, which already include
Hebrew.
