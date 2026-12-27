#!/bin/bash
# Vendor documentation experiment: task 9 first drafts, Flash-Next on Gufo, on the Framework itself.
# Arm A: the API reference in the packet. Arm B: the documentation library. Arm C: the library and an instruction.
# Arm D: the library, the instruction and a research checklist. Arm E: arm A's reference plus arm C's library and instruction.
# Arm Z: the packet alone, no reference and no library (the baseline of the current packet version).
# Arm G: arm D with a checklist derived from the Prolog spec by checklist.py instead of the hand-written one.
# Arm F: arm D, and the files the deterministic generator writes are already in the output folder (generate.py, task 9).
# Arm S: arm D, and the simplicity text after the checklist (ladder tasks only; docs/ladder/phase-a-plan-2026-12-27.md).
# Arm R: arm D, and the Ansible pages of the library with their full return values (corrected-pages.json; the library is not changed). Ladder tasks only.
# Arm Q: arm R, and one more checklist item (docs/ladder/phase-e-plan-2026-12-28.md).
# The arms are interleaved. Rerunning skips finished drafts. The model that was loaded is restored.
#   run.sh <results folder>          ARMS="A" or "D E" (default), REPEATS=6
set -u
H=$(cd "$(dirname "$0")/.." && pwd); D=${1:?results folder}; ARMS=${ARMS:-D E}; REPEATS=${REPEATS:-6}
FLASH=qwen3.8-flash-next-q4-gufo
DOCS=https://docs-rag.lab.gibbsgreatly.xyz/mcp
M=/mnt/nvme2/models-gguf/qwen3.8-flash-next-q4/UD-Q4_K_XL/Qwen3.8-Flash-Next-UD-Q4_K_XL-00001-of-00004.gguf
TASK=${TASK:-9}   # 9 (the sign-on deployment) or a ladder task: 31 (level 1), 32 (level 2), 33 (level 3)
CHECKLIST=${CHECKLIST:-$H/arms/research.md}   # arm D: the level's own checklist, arms/research-l<level>.md; arm S reads the file of the same name ending in -simple.md, arm Q -fields.md
PAGES=$H/arms/corrected-pages.json
export HARNESS_MEMORY_MAX=${HARNESS_MEMORY_MAX:-8G}
mkdir -p "$D"; LOG=$D/run.log
exec 9>"$D/lock"; flock -n 9 || { echo "already running"; exit 1; }
echo $$ > "$D/pid"
say() { echo "$(date +%H:%M) $*" >> "$LOG"; }
api() { curl -s -H "Authorization: Bearer $(cat /etc/llamacpp/api-key)" "$@"; }
library() { case " $ARMS " in *" B "*|*" C "*|*" D "*|*" E "*|*" F "*|*" G "*|*" S "*) python3 "$H/docsproxy.py" $DOCS >> "$LOG" 2>&1 || return 1 ;; esac
  case " $ARMS " in *" R "*|*" Q "*) python3 "$H/docsproxy.py" $DOCS --pages "$PAGES" >> "$LOG" 2>&1 ;; esac; }
library || { say "STOP: the documentation library cannot serve a run; nothing was unloaded"; exit 1; }
pgrep -x gufo >/dev/null && { say "STOP: a gufo is already running"; exit 1; }
was=$(curl -s localhost:8099/running | python3 -c 'import json,sys; print((json.load(sys.stdin).get("running") or [{}])[0].get("model",""))')
gufo_pid=""
restore() {
  if [ -n "$gufo_pid" ]; then
    kill "$gufo_pid" 2>/dev/null
    for _ in $(seq 12); do kill -0 "$gufo_pid" 2>/dev/null || break; sleep 5; done
    kill -0 "$gufo_pid" 2>/dev/null && { kill -9 "$gufo_pid"; sleep 5; }
  fi
  if pgrep -x gufo >/dev/null; then say "STOP: a gufo is still running, $was not restored"; return; fi
  if [ -n "$was" ]; then
    say "restoring $was"
    api -m 1500 -o /dev/null -w "%{http_code}\n" -H "Content-Type: application/json" -d "{\"model\":\"$was\",\"max_tokens\":1,\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}]}" localhost:8099/v1/chat/completions >> "$LOG" 2>&1
  fi
  say "finished"
}
trap restore EXIT
[ "$TASK" = 9 ] || case " $ARMS " in *" A "*|*" E "*|*" F "*|*" G "*) say "STOP: arms A, E, F and G are task 9 only"; exit 1 ;; esac
case " $ARMS " in *" S "*) [ "$TASK" != 9 ] && [ -f "${CHECKLIST%.md}-simple.md" ] || { say "STOP: arm S needs a ladder task and ${CHECKLIST%.md}-simple.md"; exit 1; } ;; esac
case " $ARMS " in *" R "*|*" Q "*) [ "$TASK" != 9 ] && [ -f "${CHECKLIST%.md}-fields.md" ] || { say "STOP: arms R and Q need a ladder task and ${CHECKLIST%.md}-fields.md"; exit 1; } ;; esac
[ "$TASK" = 9 ] || [ "$(basename "$CHECKLIST")" = "research-l$((TASK-30)).md" ] || { say "STOP: task $TASK needs CHECKLIST=arms/research-l$((TASK-30)).md"; exit 1; }
say "start: arms $ARMS, $REPEATS each (was loaded: $was)"
api -m 120 localhost:8099/unload >/dev/null 2>&1; sleep 30
free=$(awk '/^MemAvailable:/ {print int($2/1048576)}' /proc/meminfo)
[ "$free" -ge 95 ] || { say "STOP: only $free GiB free"; exit 1; }
cd /storage/gufo || exit 1
/storage/gufo/install/bin/gufo serve --host 127.0.0.1 --port 8090 --sessions 1 llm --model $M --context 131072 --speculative off --served-model-name $FLASH --cache-ram-bytes 8589934592 --think off --presence-penalty 1.5 --min-p 0 --repeat-penalty 1.0 > "$D/serve.log" 2>&1 9>&- &
gufo_pid=$!
ready=0; for _ in $(seq 90); do curl -sf localhost:8090/ready >/dev/null 2>&1 && ready=1 && break; kill -0 $gufo_pid 2>/dev/null || break; sleep 10; done
[ $ready = 1 ] || { say "STOP: gufo not ready"; exit 1; }
say "gufo ready"
order=($ARMS); n=${#order[@]}
for rep in $(seq "$REPEATS"); do
  for i in $(seq 0 $((n-1))); do
    arm=${order[$(((i+rep-1)%n))]}
    case $arm in
      Z) options=() ;;
      A) options=(--reference "$H/../reference/authentik-2026.8.5-api.txt") ;;
      B) options=(--vendor-docs $DOCS) ;;
      C) options=(--vendor-docs $DOCS --instruction "$H/arms/consult.md") ;;
      D) options=(--vendor-docs $DOCS --instruction "$CHECKLIST") ;;
      S) options=(--vendor-docs $DOCS --instruction "${CHECKLIST%.md}-simple.md") ;;
      R) options=(--vendor-docs $DOCS --instruction "$CHECKLIST" --vendor-pages "$PAGES") ;;
      Q) options=(--vendor-docs $DOCS --instruction "${CHECKLIST%.md}-fields.md" --vendor-pages "$PAGES") ;;
      F) [ -d "$D/generated-09" ] || python3 "$H/../generate.py" 9 --out "$D/generated-09" >> "$LOG" 2>&1 || { say "STOP: generate.py failed"; exit 1; }
         options=(--vendor-docs $DOCS --instruction "$H/arms/research-generated.md" --prefill "$D/generated-09") ;;
      G) options=(--vendor-docs $DOCS --instruction "$H/arms/research-derived.md") ;;
      E) options=(--reference "$H/../reference/authentik-2026.8.5-api.txt" --vendor-docs $DOCS --instruction "$H/arms/consult.md") ;;
      *) say "STOP: unknown arm $arm"; exit 1 ;;
    esac
    curl -sf localhost:8090/ready >/dev/null 2>&1 || { say "STOP: gufo stopped answering"; exit 1; }
    mkdir -p "$D/results-$arm"
    echo '{"url": "http://127.0.0.1:8090", "ssh": "local"}' > "$D/results-$arm/server.json"
    say "run arm $arm r$rep"
    python3 -u "$H/repair.py" build --model $FLASH --profile flash-nothink-gufo --external \
      --results "$D/results-$arm" --drafts "$TASK:$rep" "${options[@]}" >> "$LOG" 2>&1 || say "  exit $? for arm $arm r$rep"
  done
done
say "all runs attempted"
