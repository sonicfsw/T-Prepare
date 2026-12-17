set -e
/tmp/tp17-tests/bin/python toc.py > /tmp/tpf17/map0
bash render.sh
/tmp/tp17-tests/bin/python toc.py > /tmp/tpf17/map1
if ! cmp /tmp/tpf17/map0 /tmp/tpf17/map1; then bash render.sh; /tmp/tp17-tests/bin/python toc.py >/tmp/tpf17/map2; fi
