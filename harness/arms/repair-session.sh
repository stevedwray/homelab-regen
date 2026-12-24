#!/bin/bash
# Brings the Framework's model server up for a repair loop and puts the previous model back. Not run yet; every use needs the operator's approval (GPU).
#   repair-session.sh start     unload the loaded model, require 95 GiB free, serve Gufo on 127.0.0.1:8090, wait until ready
#   repair-session.sh stop      stop the Gufo this script started (by the pid it recorded), then reload the model that was loaded before
# The same settings as arms/run.sh. State is kept in $SESSION_DIR (default: /tmp/repair-session-$USER) so `stop` works from a later ssh command.
set -u
H=$(cd "$(dirname "$0")/.." && pwd)
STATE=${SESSION_DIR:-/tmp/repair-session-$USER}
FLASH=qwen3.8-flash-next-q4-gufo
M=/mnt/nvme2/models-gguf/qwen3.8-flash-next-q4/UD-Q4_K_XL/Qwen3.8-Flash-Next-UD-Q4_K_XL-00001-of-00004.gguf
api() { curl -s -H "Authorization: Bearer $(cat /etc/llamacpp/api-key)" "$@"; }
mkdir -p "$STATE"
case "${1:-}" in
  start)
    [ -e "$STATE/gufo.pid" ] && { echo "a repair session is already recorded in $STATE" >&2; exit 1; }
    pgrep -x gufo >/dev/null && { echo "a gufo is already running" >&2; exit 1; }
    curl -s localhost:8099/running | python3 -c 'import json,sys; print((json.load(sys.stdin).get("running") or [{}])[0].get("model",""))' > "$STATE/was"
    api -m 120 localhost:8099/unload >/dev/null 2>&1; sleep 30
    free=$(awk '/^MemAvailable:/ {print int($2/1048576)}' /proc/meminfo)
    [ "$free" -ge 95 ] || { echo "only $free GiB free" >&2; exit 1; }
    cd /storage/gufo || exit 1
    # The flags are the ones in arms/run.sh, so repairs run under the same conditions as the drafts (test_remote.py checks they match).
    nohup /storage/gufo/install/bin/gufo serve --host 127.0.0.1 --port 8090 --sessions 1 llm --model $M --context 131072 --speculative off --served-model-name $FLASH --cache-ram-bytes 8589934592 --think off --presence-penalty 1.5 --min-p 0 --repeat-penalty 1.0 > "$STATE/gufo.log" 2>&1 9>&- &
    echo $! > "$STATE/gufo.pid"
    for _ in $(seq 90); do curl -sf localhost:8090/ready >/dev/null 2>&1 && { echo ready; exit 0; }; sleep 10; done
    echo "gufo did not become ready" >&2; exit 1 ;;
  stop)
    if [ -e "$STATE/gufo.pid" ]; then
      pid=$(cat "$STATE/gufo.pid"); kill "$pid" 2>/dev/null
      for _ in $(seq 12); do kill -0 "$pid" 2>/dev/null || break; sleep 5; done
      kill -0 "$pid" 2>/dev/null && { kill -9 "$pid"; sleep 5; }
      rm -f "$STATE/gufo.pid"
    fi
    pgrep -x gufo >/dev/null && { echo "a gufo is still running; the previous model was not restored" >&2; exit 1; }
    was=$(cat "$STATE/was" 2>/dev/null)
    if [ -n "$was" ]; then
      code=$(api -m 1500 -o /dev/null -w "%{http_code}" -H "Content-Type: application/json" -d "{\"model\":\"$was\",\"max_tokens\":1,\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}]}" localhost:8099/v1/chat/completions)
      echo "restore $was $code"
      [ "$code" = 200 ] || { echo "the previous model $was was not restored (http $code)" >&2; exit 1; }
    fi
    rm -f "$STATE/was"; echo stopped ;;
  *) echo "usage: repair-session.sh start|stop" >&2; exit 2 ;;
esac
