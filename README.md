# RateFreak

A self-hosted home for your movies, TV shows, music, games and books.
Track your library, rate and review favorites, create collections and follow
other people on your instance.

## Install and run

You need a **Linux amd64** host, Docker Engine with the Compose plugin,
Python 3, and a domain pointing to the host with ports **80 and 443** reachable.
Internet access is required to download the runtime images; no registry login
is needed. For local HTTPS testing, see the [self-hosting guide](docs/self-hosting.md#install).

1. From the [latest release](https://github.com/RogelioRomo/ratefreak/releases/latest),
   download `ratefreak-0.1.3-linux-amd64-online.tar.gz` and `SHA256SUMS`
   into an empty directory.
2. Verify and extract the installer:

   ```bash
   sha256sum --check --ignore-missing SHA256SUMS
   tar -xzf ratefreak-0.1.3-linux-amd64-online.tar.gz
   cd ratefreak-0.1.3-linux-amd64-online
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
