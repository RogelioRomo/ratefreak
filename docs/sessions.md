# Login sessions

The login form offers **Keep me signed in**, unchecked by default. It applies to
email/password and Google/GitHub sign-in, including provider onboarding started
from that form.

When selected, the application issues a persistent, HttpOnly authentication
cookie with a 30-day ticket lifetime. The cookie survives browser restarts and
renews with authenticated activity. Thirty days without renewal requires a new
login. Clearing cookies or using a private browser session can end access sooner.

When unchecked, login uses a browser-session cookie and the existing 12-hour
renewable ticket lifetime. Closing the browser may clear this cookie.

Signing out continues to revoke all sessions for the account. Password recovery
and account security changes retain their existing session revocation behavior.
The setting does not lengthen short-lived provider challenge or recovery tickets.
Existing cookies keep their current lifetime; sign in again with the option
selected to obtain a persistent cookie.
