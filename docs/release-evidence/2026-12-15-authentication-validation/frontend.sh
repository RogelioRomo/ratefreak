set -eu
mkdir -p /scratch/home /scratch/tmp /scratch/repo
cp -a /source/. /scratch/repo/
ln -s /deps /scratch/repo/web/node_modules
cd /scratch/repo/web
node scripts/build-identity.mjs
node /deps/vitest/vitest.mjs run features/auth server/api/oauth-proxy.test.ts features/collections/components/collection-session.test.tsx --configLoader runner --no-cache --no-fs-module-cache --maxWorkers 2 --reporter verbose
