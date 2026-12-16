# Google v3 user-info correction — 2026-12-15

Live Google sign-in exposed a source-level protocol mismatch. The installed
Google handler uses `https://www.googleapis.com/oauth2/v3/userinfo`, but the
custom profile reader consumed v2 `id` and `verified_email` fields. Google v3
supplies `sub` and `email_verified`. The previous synthetic provider returned
v2 fields and therefore missed this mismatch.

The mock now supplies v3 fields. Before the production change, the existing
onboarding/repeat-login test failed for Google (expected callback redirect,
actual HTTP 400), while GitHub passed. The two-field parser correction then
passed **100 focused recovery/session/OAuth integration tests**, with zero
failures or skips. A new negative case rejects string-valued email verification.
[Evidence](evidence.json) binds the source and red/green console summaries.
Checks used the previously documented isolated PostgreSQL test harness and
cached toolchain; the full project/release matrix was not repeated.

The disposable live fixture received only the rebuilt API DLL as a read-only
overlay; frozen candidate images and published releases are unchanged. Its
synthetic database and key ring are preserved. Live sign-in must be started
fresh to verify the complete provider flow; successful real consent/token
exchange is not established by these synthetic regression results.

References: [Microsoft's endpoint](https://source.dot.net/Microsoft.AspNetCore.Authentication.Google/GoogleDefaults.cs.html)
and [Google's field reference](https://developers.google.com/identity/openid-connect/reference).
