// Self-contained so recovery needs no network, credentials or cached user content.
export const offlineDocument = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="theme-color" content="#1c1b19">
  <title>Offline · RateFreak</title>
  <style>
    * { box-sizing: border-box; }
    html { color-scheme: dark; background: #1c1b19; color: #f0e9dc; font-family: Arial, sans-serif; }
    body { margin: 0; min-height: 100svh; padding: max(1.5rem, env(safe-area-inset-top)) max(1.5rem, env(safe-area-inset-right)) max(1.5rem, env(safe-area-inset-bottom)) max(1.5rem, env(safe-area-inset-left)); display: flex; flex-direction: column; }
    header, main { width: min(100%, 42rem); margin-inline: auto; }
    header { padding-block: 1rem 1.5rem; border-bottom: 1px solid #48443e; font-size: 1.375rem; font-weight: 700; letter-spacing: -0.04em; }
    header span { color: #91b9ee; }
    main { padding-block: clamp(3rem, 12vh, 8rem); }
    h1 { margin: 0 0 1.5rem; font: 500 clamp(2.75rem, 9vw, 4.5rem)/1.1 Georgia, serif; letter-spacing: -0.03em; overflow-wrap: anywhere; }
    p { max-width: 38rem; margin-block: 0 1rem; color: #bdb4a7; font-size: 1rem; line-height: 1.7; }
    a { display: inline-flex; align-items: center; justify-content: center; min-height: 3rem; margin-top: 1rem; padding: .75rem 1.25rem; border-radius: .25rem; background: #91b9ee; color: #14263f; font-weight: 600; text-decoration: none; }
    a:hover { background: #accbf5; }
    a:focus-visible { outline: 2px solid #91b9ee; outline-offset: 5px; }
    ::selection { background: #91b9ee; color: #14263f; }
  </style>
</head>
<body>
  <header>RateFreak<span>.</span></header>
  <main>
    <h1>You’re offline.</h1>
    <p>RateFreak couldn’t connect. Check your connection, then try this page again.</p>
    <p>Your library and account need a connection. If a save was interrupted, check it after reconnecting before trying again.</p>
    <a href="">Try this page again</a>
  </main>
</body>
</html>`;
