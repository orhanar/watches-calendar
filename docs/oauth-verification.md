# OAuth verification submission text (draft, owed to the owner) — WC-009

Nothing here has been submitted. The owner submits it in Google Cloud Console.

## App description
A personal Apple Watch app that shows and edits its owner's own Google Calendar. It is not sold, listed in any store or offered to anyone else.

## Scope justification
Read from the app (orhanar/Watches, GoogleCalendarWatch/GoogleCalendarCore/Sources/GoogleCalendarCore/GoogleAuth.swift `defaultScopes` and AccountTimeZone.swift, 2026-12-19). Three scopes, no others:
- `https://www.googleapis.com/auth/calendar.events` (sensitive): the Watch shows the owner's events and lets the owner create, edit and delete them.
- `https://www.googleapis.com/auth/calendar.calendarlist.readonly`: lists the owner's calendars so the owner can choose which to show.
- `https://www.googleapis.com/auth/calendar.settings.readonly`: reads the account's time zone so event times are shown in it.

Resolved 2026-12-19: privacy.html names all three scopes in plain words (events read and write; calendar list read only; calendar settings, time zone, read only). test/pages.test.js "WC-009" fails if the page list and the scopes above differ.

## Data handling
- Events are cached on the Watch. The sign-in token is kept in the Watch's Keychain.
- No data goes to any server other than Google's. Nothing is shared, sold or used for advertising.
- Signing out, or removing access at myaccount.google.com/permissions, stops all access.

## Limited Use
Use of information received from Google APIs adheres to the Google API Services User Data Policy, including the Limited Use requirements.

## Links
Home page and privacy policy: the GitHub Pages URLs of index.html and privacy.html.

## Before publishing (walk check, owed to the owner)
- [ ] Confirm the Google consent screen shows the user support email. privacy.html says "The support address is on the Google sign-in screen of the app", which is true only if it does. If the owner wants a different contact, that is the owner's decision.
