#!/usr/bin/env bash
# Ask the spec a question. Example: ./ask.sh 'before(openbao, P)'
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
[ $# -eq 1 ] || { echo "usage: $0 '<prolog goal>'" >&2; exit 2; }
exec swipl -q -g "consult('$here/spec/load'), G = ($1), (forall(G, (print(G), nl)), (\\+ G -> writeln(false) ; true))" -t halt
