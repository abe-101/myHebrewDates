# Translations

The site is in English. To add Hebrew, you add one file: `locale/he/LC_MESSAGES/django.po`. In this guide, "the
translation file" means that file.

Do not change other files. If an English text is wrong or is not marked for translation, open an issue.

## How the translation file goes live

- The build on the server compiles the translation file into a `.mo` file. Do not commit `.mo` files.
- While the translation file does not exist, the site shows no Hebrew and no language switcher.
- When the translation file exists, the language switcher shows on all pages of the portal. The portal is the calendar
  pages, the account pages and the profile page.
- A text without a Hebrew translation shows in English. Thus, commit the translation file only when the pages read
  well in Hebrew.

## Before you start

1. Do the first-time setup in `AGENTS.md`. Postgres and Redis must be running.
2. Install GNU gettext. The commands below use its `msgfmt` program.
   - Fedora: `sudo dnf install gettext`
   - Debian or Ubuntu: `sudo apt install gettext`
3. Run all commands in this guide from the root folder of the project.
4. Make a user, so that you can sign in to the portal. This command also marks the email address as verified, so the
   site does not send an email:

   ```bash
   uv run python manage.py shell -c "
   from allauth.account.models import EmailAddress
   from django.contrib.auth import get_user_model
   user = get_user_model().objects.create_superuser('translator', 'translator@example.com', 'translate-me-123')
   EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
   "
   ```

   The username is `translator` and the password is `translate-me-123`. Use them only on your computer.

5. Start the site with `uv run python manage.py runserver`. Sign in, make a calendar, and add some dates. Then you
   can see all pages of the portal.

## Translate

1. Collect the texts into the translation file:

   ```bash
   uv run python manage.py makemessages -l he --ignore=.venv --ignore=staticfiles --add-location file --no-obsolete
   ```

   Run this command again each time the English text changes. The command keeps your translations. If an English
   text changes, the command can mark the entry `#, fuzzy`. The site does not use a fuzzy entry. Correct each fuzzy
   entry, then remove its `fuzzy` flag. Do not remove the flag from the first entry (the header), if it has one.

   Entries from `my_hebrew_dates/users/admin.py` are for the admin pages. You do not have to translate them.

2. In the translation file, write the Hebrew text in each `msgstr`. Obey these rules:
   - Keep each placeholder, such as `%(name)s`, exactly as it is. You can move a placeholder to a different position
     in the sentence.
   - Do not use the ASCII quote `"` in a translation. For Hebrew acronyms, such as דו״ח, use the gershayim `״`. The
     site puts many texts inside HTML attributes, where `"` breaks the page. A test fails if a translation has `"`.
   - Keep tags such as `<bdi>` where the English text has them. Do not add other tags.
   - An entry with `msgctxt "date format"` is a Django date format, such as `l, j בF Y`. The letters are codes for
     parts of the date. Look up the codes under the `date` filter in the Django documentation.
   - An entry with `msgctxt "Hebrew month"` must be the Hebrew month name exactly as the site shows it, such as
     `אדר א׳`. Use the geresh `׳`, not an apostrophe. If your translation is the same as the Hebrew name that the site
     shows, the site shows the month one time. If not, the site shows two names, such as `Nissan (ניסן)`.
   - An entry with `msgid_plural` has a number in it. Hebrew uses three forms. Write all three, and add `msgstr[2]`
     if it is not there:
     - `msgstr[0]` for 1.
     - `msgstr[1]` for 2.
     - `msgstr[2]` for all other numbers.

     If a form is missing, `compilemessages` shows no error, and the site shows that form in English.
   - Read the `#:` line above an entry. It names the file that uses the text. A file in `templates/hebcal` is a
     calendar page.

3. Compile the translation file and start the site:

   ```bash
   uv run python manage.py compilemessages --ignore=.venv
   uv run python manage.py runserver
   ```

   If `compilemessages` shows an error, correct the entry that the error names. A missing placeholder causes an
   error.

4. Open the site and sign in. Select עברית in the language switcher in the navigation bar. Read each page of the
   portal.

5. Commit only the translation file. Then open a pull request.

## Find text that is not marked for translation

This check fills a copy of the translation file with the English text between `⟦` and `⟧`. On the site, a text
without these brackets is not marked for translation.

1. Make the copy:

   ```bash
   cp locale/he/LC_MESSAGES/django.po django.po.bak
   msgen django.po.bak | msgfilter --keep-header -o locale/he/LC_MESSAGES/django.po sed -e 's/^/⟦/' -e 's/$/⟧/'
   ```

2. Compile it and look at the site, as in steps 3 and 4 of "Translate". A text with a number of 3 or more, such as
   "4 dates", shows without brackets. This is correct, because the copy has only two of the three Hebrew forms.

3. Put your real translation file back, and compile it again:

   ```bash
   mv django.po.bak locale/he/LC_MESSAGES/django.po
   uv run python manage.py compilemessages --ignore=.venv
   ```

## Text that stays in English

- The pages outside the portal: the home page, the guides, the about page and the Hebrew date converter. These pages
  show in English, also when a visitor selects Hebrew. They show no language switcher.
- The `.ics` calendar feed. Cloudflare keeps one copy of the feed for each URL, so the feed must be the same for all
  subscribers. For more information, see `docs/feed-caching.md`.
- Hebrew dates, such as `כ״ג אייר`. They are already in Hebrew. The site makes each event ID from the event details,
  which include the Hebrew date. A change to the date text changes the ID.
- Some labels that come from libraries without Hebrew. Examples are the `Close` label of some dialogs and the
  `Events` label in the calendar preview. Screen readers read these labels. The labels do not show on the page.

## Text that is already in Hebrew

Django and django-allauth supply Hebrew for these texts. You do not translate them:

- The login, sign-up, password and email pages.
- The error messages on forms.
