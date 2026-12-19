# OAuth verification submission text (draft, owed to the owner) — WC-009

Nothing here has been submitted. The owner submits it in Google Cloud Console.

## App description
A personal Apple Watch app that shows and edits its owner's own Google Calendar. It is not sold, listed in any store or offered to anyone else.

## Scope justification
- Scope: Google Calendar read and write for events (the exact scope string comes from the app repo; confirm it there before submitting).
- Why: the Watch shows the owner's events and lets the owner create and edit them. Nothing else is read.

## Data handling
- Events are cached on the Watch. The sign-in token is kept in the Watch's Keychain.
- No data goes to any server other than Google's. Nothing is shared, sold or used for advertising.
- Signing out, or removing access at myaccount.google.com/permissions, stops all access.

## Limited Use
Use of information received from Google APIs adheres to the Google API Services User Data Policy, including the Limited Use requirements.

## Links
Home page and privacy policy: the GitHub Pages URLs of index.html and privacy.html.
