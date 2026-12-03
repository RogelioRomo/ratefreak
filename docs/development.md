# Local development

For prerequisites, dependency restore and contribution checks, start with
[Contributing](../CONTRIBUTING.md). These steps run the API and web app from source.
For a deployed installation, use the [self-hosting guide](self-hosting.md).

## Database and API

From the repository root, copy `.env.example` to `.env` and replace
`POSTGRES_PASSWORD` with a long random local password. Keep `.env` untracked.

```bash
cp .env.example .env
# Edit .env before starting PostgreSQL.
docker compose --env-file .env -f deploy/compose.yaml up -d --wait
```

The development database defaults to `localhost:55432`. Configure the API with
the same database, password and port. The API does not load `.env` automatically.

```bash
dotnet user-secrets set 'ConnectionStrings:Default' 'Host=localhost;Port=55432;Database=ratefreak;Username=ratefreak;Password=YOUR_LOCAL_PASSWORD' --project src/RateFreak.Api
export ASPNETCORE_ENVIRONMENT=Development
dotnet ef database update --project src/RateFreak.Infrastructure --startup-project src/RateFreak.Api
```

Migrations are explicit; API startup never applies them automatically. Use a
private development database you can safely change. Changing `.env` does not
rotate credentials in an already initialized database.

## First-run administrator setup

For a fresh database, generate a private setup secret with `openssl rand -hex 32`
and store it in API user secrets:

```bash
dotnet user-secrets set 'Installation:SetupSecret' 'YOUR_64_HEX_SECRET' --project src/RateFreak.Api
```

Keep the secret out of source control, browser configuration and logs. Existing
initialized databases do not repeat setup.

## Start the app

```bash
dotnet run --project src/RateFreak.Api --launch-profile http
```

The API listens at `http://localhost:5080`; `/health/ready` checks database and
migration readiness, and `/swagger` is available in Development. Follow the
[web accounts setup](../web/README.md#local-accounts-setup) for the matching
server-only proxy secrets and origins, then start the frontend in another terminal:

```bash
pnpm --dir web dev
```

Open `http://localhost:3000`. On a fresh database, `/setup` creates the initial
administrator using the setup secret. Save the recovery code, then log in.
Subsequent registrations create ordinary users. See
[the setup decision](adr/0015-installation-setup.md) for recovery and lifecycle details.

To stop the development database while preserving its volume:

```bash
docker compose --env-file .env -f deploy/compose.yaml down
```
