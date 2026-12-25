#!/bin/bash
# restarts the test copy only: it stops the process whose id this script saved earlier
cd "$(dirname "$0")/.."; [ -f "$TEMP/ya-serve.pid" ] && taskkill //F //PID "$(cat "$TEMP/ya-serve.pid")" >/dev/null 2>&1
python - <<'P'
import subprocess,os,sys,tempfile
t=tempfile.gettempdir(); p=subprocess.Popen([sys.executable,'tests/serve.py'],stdout=open(t+'/ya-serve.log','w'),stderr=subprocess.STDOUT,creationflags=0x00000208); open(t+'/ya-serve.pid','w').write(str(p.pid))
P
for i in 1 2 3 4 5 6 7 8 9 10; do curl -sf -o /dev/null http://127.0.0.1:8090/robots.txt && break; sleep .5; done
