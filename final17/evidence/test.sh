set -eu
R=$PWD/final17/evidence
export TPREPARE_TEST_MONGO_URI=mongodb://127.0.0.1:27028 VITE_API_BASE_URL=http://127.0.0.1:18080/api
cd /tmp/tpf17
(
 cd src/backend
 /tmp/tp17-tests/bin/python -m pip check > "$R/pip-check.log"
 /tmp/tp17-tests/bin/python -m pytest -v --cov --cov-report=xml --cov-report=term >"$R/pytest.log" 2>&1
 cd ../../server
 /tmp/tp17-tests/bin/python -m pytest -v >"$R/minified.log" 2>&1
) &
backend=$!
/tmp/tp-venv/bin/pip-audit --disable-pip --no-deps -r "$R/requirements.txt" -f json -o "$R/pip-audit.json" &
audit=$!
cd src/vue-project
npm ci --no-audit --no-fund >"$R/npm-ci.log" 2>&1
npm audit --json >"$R/npm-audit.json" || echo "Review npm audit"
npm run test:coverage >"$R/vue.log" 2>&1
npm run build >"$R/build.log" 2>&1
node check-preview.mjs >"$R/preview.log"
PATH="/tmp/tp-tools/node_modules/.bin:$PATH" bash ../tools/obfuscate_client.sh dist /tmp/tpf17/obfuscated >"$R/obfuscation.log" 2>&1
wait "$backend"
wait "$audit"
