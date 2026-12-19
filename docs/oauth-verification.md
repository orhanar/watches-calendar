# OAuth verification submission text (draft, owed to the owner) — WC-009

Nothing here has been submitted. The owner submits it in Google Cloud Console.

## App description
A personal Apple Watch app that shows and edits its owner's own Google Calendar. It is not sold, listed in any store or offered to anyone else.

## Scope justification
Read from the app (orhanar/Watches, GoogleCalendarWatch/GoogleCalendarCore/Sources/GoogleCalendarCore/GoogleAuth.swift `defaultScopes` and AccountTimeZone.swift, 2026-12-19). Three scopes, no others:
- `https://www.googleapis.com/auth/calendar.events` (sensitive): the Watch shows the owner's events and lets the owner create, edit and delete them.
- `https://www.googleapis.com/auth/calendar.calendarlist.readonly`: lists the owner's calendars so the owner can choose which to show.
- `https://www.googleapis.com/auth/calendar.settings.readonly`: reads the account's time zone so event times are shown in it.

Open point for the owner: privacy.html says the app "reads and writes calendar events". It does not yet mention the calendar list or the time zone setting. Google reviewers compare the page with the scopes, so decide whether to add one sentence (not done here; the page text is a promise row, WC-004).

## Data handling
- Events are cached on the Watch. The sign-in token is kept in the Watch's Keychain.
- No data goes to any server other than Google's. Nothing is shared, sold or used for advertising.
- Signing out, or removing access at myaccount.google.com/permissions, stops all access.

## Limited Use
Use of information received from Google APIs adheres to the Google API Services User Data Policy, including the Limited Use requirements.

## Links
Home page and privacy policy: the GitHub Pages URLs of index.html and privacy.html.
