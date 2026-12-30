# RateFreak

A self-hosted home for your movies, TV shows, music, games and books.
Track your library, rate and review favorites, create collections and follow
other people on your instance.

![RateFreak home page](https://res.cloudinary.com/dkktgzgff/image/upload/v1796693446/home_page_logged_out_okmpev.png)

## Install with an AI assistant

Copy this prompt into an assistant that can read web pages. An assistant with
terminal access to your server can run the commands; otherwise, it can guide you.

```text
Help me install RateFreak on my own server using its official self-hosted release.

Read these documents before suggesting or running commands:
- https://github.com/RogelioRomo/ratefreak/blob/main/README.md
- https://github.com/RogelioRomo/ratefreak/blob/main/docs/self-hosting.md
- https://github.com/RogelioRomo/ratefreak/releases/latest
Read the selected release's notes and follow linked configuration instructions
when relevant. If you cannot access these pages, ask me for their contents;
do not guess commands or configuration.

1. Check my host OS/architecture, Docker Engine and Compose plugin, Python 3,
   available disk space, domain/DNS, and HTTPS setup. Ask only for missing facts,
   including whether I already have a reverse proxy or RateFreak installation.
   The documented release target is Linux amd64. Explain unsupported setups
   before making changes. If an instance exists, follow the documented upgrade
   procedure with backups and preserved configuration instead of a fresh install.
2. Select the latest stable official release and use its exact version throughout.
   Download its online installer and matching SHA256SUMS from the same release.
   Verify the installer checksum before extraction, then run verify-online using
   the extracted release tooling. Stop on verification failures.
3. Follow the documented operator commands from the extracted installer. Keep a
   private instance directory outside it. For a fresh install, use my actual HTTPS
   origin and run init, pull-release, prepare, migrate and start in that order.
   Use the release's five digest-pinned images; do not invent a Compose stack,
   use floating image tags, or substitute the development/source-build workflow.
4. Preserve existing services, volumes, data and secrets. Explain any disruptive
   host/proxy changes before applying them. Keep credentials and recovery codes
   out of chat and logs; tell me how to read and enter them privately.
5. For a fresh install, guide me through /setup and the guide's "After setup"
   checklist, including saving my recovery code and disabling the setup secret.
   Leave optional providers and Google/GitHub sign-in at their defaults unless
   I request them; preserve existing settings during upgrades.
6. Verify HTTPS and service health, then have me confirm login and a basic
   library/rating flow. Report what actually passed, anything I must verify
   manually, the installed version, instance location, and backup/upgrade steps.
   Do not claim success for checks you have not performed.
```

## Install and run

You need a **Linux amd64** host, Docker Engine with the Compose plugin,
Python 3, and a domain pointing to the host with ports **80 and 443** reachable.
Internet access is required to download the runtime images; no registry login
is needed. For local HTTPS testing, see the [self-hosting guide](docs/self-hosting.md#install).

1. From the [latest release](https://github.com/RogelioRomo/ratefreak/releases/latest),
   download `ratefreak-0.1.7-linux-amd64-online.tar.gz` and `SHA256SUMS`
   into an empty directory.
2. Verify and extract the installer:

   ```bash
   sha256sum --check --ignore-missing SHA256SUMS
   tar -xzf ratefreak-0.1.7-linux-amd64-online.tar.gz
   cd ratefreak-0.1.7-linux-amd64-online
   python3 deploy/release/bundle.py verify-online .
   ```

3. Replace the example hostname below with your own, then initialize and start:

   ```bash
   export RATEFREAK_INSTANCE="$HOME/.local/share/ratefreak"
   python3 deploy/self-host/ratefreak.py --instance-dir "$RATEFREAK_INSTANCE" init --origin https://ratings.example.com
   python3 deploy/self-host/ratefreak.py --instance-dir "$RATEFREAK_INSTANCE" pull-release --bundle "$PWD"
   python3 deploy/self-host/ratefreak.py --instance-dir "$RATEFREAK_INSTANCE" prepare
   python3 deploy/self-host/ratefreak.py --instance-dir "$RATEFREAK_INSTANCE" migrate
   python3 deploy/self-host/ratefreak.py --instance-dir "$RATEFREAK_INSTANCE" start
   ```

4. Open your site at `/setup`. Read `$RATEFREAK_INSTANCE/secrets/setup`
   privately on the host and use it to create the first administrator.
   Save your recovery code, then follow the short
   [after setup checklist](docs/self-hosting.md#after-setup).

The installer is about **3.8 MB**; the five runtime images need additional
bandwidth and disk space. Metadata providers and Google/GitHub sign-in are
optional and default off. Local accounts and custom catalog entries work
without provider credentials.

For configuration, provider setup, backups and manual upgrades, use the
**[self-hosting guide](docs/self-hosting.md)**. Keep the instance directory and
its secrets outside the installer and back them up as described in the guide.

## Project links

- [Documentation](docs/README.md) · [Current status](docs/STATUS.md)
- [Development and contributing](CONTRIBUTING.md)
- [Report a bug](https://github.com/RogelioRomo/ratefreak/issues) · [Report a vulnerability privately](SECURITY.md)

Built with .NET, Next.js and PostgreSQL. Licensed under the [MIT License](LICENSE).
Third-party dependencies, metadata and artwork retain their own licenses and terms;
matching dependency sources and notices are included with the release assets.

Discogs is available as a separate, optional album provider for personal use;
MusicBrainz remains available for albums and songs. See the
[Discogs setup and API obligations](docs/discogs-provider.md) before enabling it.
