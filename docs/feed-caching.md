# Calendar feed caching

This page gives the key facts about how Cloudflare caches the `.ics` subscription feed, and why. Some of these facts
are not in the code. They are in the Cloudflare dashboard, or they came from tests with real requests. Read this
page before you change how Django serves the feed or how Cloudflare caches it.

## The setup

```
calendar app ──▶ Cloudflare edge (cache) ──▶ Django feed view (no cache)
```

- Cloudflare is the only cache. It keeps each feed URL for the time that the view's `Cache-Control` header gives.
- Django does not cache the feed. A request that passes Cloudflare always receives current data.
- The feed URL contains the calendar's `uuid`. The `uuid` is the only secret. Anyone with the URL can read the feed.

## The rule that keeps the cache correct

Cloudflare uses the full URL, with its query string, as the cache key. Thus the feed body must depend on the URL
only. It must not depend on the User-Agent, cookies, or any other header. If it does, the first app that fetches a URL
decides the body that all apps receive until the cached copy expires. A contract test checks this rule.

## The Cloudflare rules

The cache rule **calendar mhd** (Caching → Cache Rules) controls the feed cache:

- It applies to `.ics` and `.ical` URLs.
- It takes the edge lifetime from our `Cache-Control` header, and it does not cache a response without that header.
- It does not cache requests that come from our own calendar pages or from mergecal.org, based on the Referer. Thus a
  user who opens the feed from our site sees their change immediately.

Calendar apps fetch the feed from their own servers and do not send that Referer. Thus subscribers receive the cached
copy, except through CalFerry.

The cache rule **CalFerry bypass** makes every CalFerry request skip the cache:

- Its expression is `(http.user_agent contains "CalFerry/")`, and its cache eligibility is **Bypass cache**.
- It must come after **calendar mhd**. When two cache rules disagree, Cloudflare uses the last one that matches.
- CalFerry sends `CalFerry/1.0 (+https://calferry.com)`. If CalFerry changes that name, change this rule too.

## When a subscriber sees a change

A subscriber sees a change after two delays:

1. The Cloudflare copy expires. CalFerry skips this delay.
2. The subscriber's app fetches the feed again.

The app controls the second delay. Google Calendar uses its own schedule and ignores the refresh interval in the feed.
Nothing on our side makes Google show a change immediately.

CalFerry skips the second delay too. When a user saves or deletes a date, or changes the calendar's settings, the view
sends the `.ics` URL to CalFerry (`hebcal/calferry.py`), which then fetches the feed. The ping goes out after the commit,
because an earlier fetch would still read the old data. Changes from the admin or the CSV import send no ping, and a
failed ping is not retried. CalFerry's own check every 15 minutes finds those changes.

## Decisions and their reasons

- **The same feed for every app.** The feed once used a different time zone for Google, based on the User-Agent.
  That broke the rule above. Every event is all-day with a date only, so the time zone never moved an event.
- **English for every request.** The view builds the feed with the default language active and sends that language
  in `Content-Language`. Without this, a browser or app that asks for Hebrew would decide the body and headers that all
  subscribers receive.
- **No Django cache.** A Django cache kept an old copy for an hour, and nothing could delete it after a change. That
  copy also stopped the Referer exception from working.
- **An ETag on every feed.** The body changes only when the calendar's data changes, so the view sends an `ETag` and
  answers a matching `If-None-Match` with `304 Not Modified`. Cloudflare and calendar apps that revalidate then skip
  the download. Keep the body free of anything that changes on each request, such as the current time in `DTSTAMP`.
  The view sends no `Last-Modified` header: a deleted date changes the body but would not move that date.
- **A notice in place of a 404 for a deleted calendar.** Calendar apps do not tell the subscriber about a 404. Thus a
  feed URL with a valid `uuid` and no calendar returns one all-day event that says the calendar was deleted. The event
  uses today's date in UTC, so the body changes once a day and is the same for every app.
- **CalFerry always gets current data.** CalFerry is our own paid product, and it checks each feed every 15 minutes. A
  cached copy could hide a change from it for an hour more. A bypass still follows the rule above, because the body
  stays the same for every app. Only the age of the copy changes.
- **No purge after a change, for now.** Cloudflare can purge every feed URL for one calendar with one API call. With
  purges, a much longer edge lifetime is possible. We did not add purges, because the load is low and we want no
  Cloudflare API integration.

## How to check the cache from outside

A fetch puts that exact URL into the Cloudflare cache. Add a temporary query parameter, so that your check does not
replace the copy that real subscribers receive:

```bash
U="https://myhebrewdates.com/calendars/<uuid>.ics?t=check$RANDOM"
curl -sI "$U" | grep -i cf-cache-status   # MISS
curl -sI "$U" | grep -i cf-cache-status   # HIT
curl -sI -e "https://myhebrewdates.com/calendars/<uuid>/" "$U" | grep -i cf-cache-status   # DYNAMIC
curl -sI -A "CalFerry/1.0 (+https://calferry.com)" "$U" | grep -i cf-cache-status   # DYNAMIC
```
