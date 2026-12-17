set -eu
cd "$(dirname "$0")"
L=$R/$1
client=$PWD/src/vue-project
export VITE_API_BASE_URL=http://127.0.0.1:18080/api
export DJANGO_DEBUG=true MONGO_URI=mongodb://127.0.0.1:27028 MONGO_DB_NAME=tp17_smoke_$(date +%s)_$RANDOM OPENAI_API_KEY=''
if [[ "$1" == original ]]; then cd src/backend; else cd packaged; fi
/tmp/tp17-tests/bin/python manage.py migrate --noinput > /tmp/tpf17/migrate.log
/tmp/tp17-tests/bin/python manage.py runserver 127.0.0.1:18080 --noreload > /tmp/tpf17/api.log 2>&1 &
api=$!
trap 'kill "$api" "${vite:-}" 2>/dev/null || true' EXIT
cd "$client"
dist=$client/dist; if [[ "$1" == transformed ]]; then dist=/tmp/tpf17/obfuscated; fi
node node_modules/vite/bin/vite.js preview --outDir "$dist" --host 127.0.0.1 --port 5173 --strictPort >/tmp/tpf17/vite.log 2>&1 &
vite=$!
sleep 2
kill -0 "$api" && kill -0 "$vite" || exit 1
cd "$L"
node /tmp/tp-tools/tpf17-smoke.mjs final "$1" >smoke.log 2>&1
