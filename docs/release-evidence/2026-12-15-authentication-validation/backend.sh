set -eu
mkdir -p /scratch/home /scratch/tmp /scratch/repo /scratch/results
cp -a /source/. /scratch/repo/
cp -a /nuget /scratch/nuget
chmod -R u+w /scratch/nuget
cp /harness/fixture-overlay.cs /scratch/repo/tests/RateFreak.IntegrationTests/AccountDatabase.cs
/usr/lib/postgresql/17/bin/initdb -D /scratch/pgdata -U postgres --auth=trust --no-locale --encoding=UTF8 > /scratch/initdb.log
/usr/lib/postgresql/17/bin/pg_ctl -D /scratch/pgdata -l /scratch/postgres.log -o "-h 127.0.0.1 -p 55432 -k /scratch -c shared_buffers=32MB -c max_connections=40 -c max_parallel_workers=0 -c jit=off" -w start
trap '/usr/lib/postgresql/17/bin/pg_ctl -D /scratch/pgdata -m immediate stop >/dev/null 2>&1 || true' EXIT
cd /scratch/repo
dotnet restore tests/RateFreak.IntegrationTests --source /feed --ignore-failed-sources -p:NuGetAudit=false -p:RestoreDisableParallel=true --verbosity normal
dotnet test tests/RateFreak.IntegrationTests --no-restore --filter 'FullyQualifiedName~AccountRecoveryTests|FullyQualifiedName~AccountTests|FullyQualifiedName~ExternalAccountTests|FullyQualifiedName~SessionExpiryTests' --logger 'trx;LogFileName=authentication.trx' --results-directory /scratch/results -p:UseSharedCompilation=false -p:BuildInParallel=false -m:1 --verbosity minimal
python3 /harness/summarize.py
