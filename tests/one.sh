# one.sh SITE T name port fill parts...   one test copy, its tests one after another
cd "$1"; T=$2; n=$3; p=$4; f=$5; shift 5; [ $f = 1 ] && YA_DATA="$T/$n" python -B tests/fill.py >"$T/$n.fill" 2>&1
YA_DATA="$T/$n" YA_PORT=$p YA_BASE=http://127.0.0.1:$p python -B tests/serve.py >"$T/$n.srv" 2>&1 & sp=$!; sleep 3; mkdir -p "$T/o-$n"
for c in "$@"; do YA_BASE=http://127.0.0.1:$p timeout 280 node --experimental-websocket --no-warnings tests/${c%%:*}.mjs "$T/o-$n" $(case $c in *:*) echo "${c#*:}";; esac) >"$T/$n-${c/:/-}.txt" 2>&1; echo "$n $c exit $?"; done; kill $sp
