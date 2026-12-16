# Physical iPhone browser and PWA check

The owner confirmed that the local HTTPS app works on the iPhone and separately
confirmed the installed PWA looks good. These are **passed owner-observed smoke
checks**, not a completed detailed mobile matrix. No screenshot or device/OS
version was retained.

The tested origin was `https://192.168.0.101:3000`, using the existing phone CA,
local development API and Next development server. The API was rebuilt with the
Google v3 parser correction and the qualified cached .NET/Node runtimes were
selected by the private phone launcher. The app remains running for further
owner testing. No homelab or public release was changed.

Android, explicit edge-case checks (keyboard/forms, back gestures, safe areas,
connection interruptions and updates with unsaved work), phone-origin OAuth and
final packaged-image device acceptance remain unverified. The broader Google/
GitHub linking and repeat sign-ins were previously checked at the localhost
fixture origin, not on the iPhone origin.

[Observation record](evidence.json).
