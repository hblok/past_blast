#!/usr/bin/env bash
# Agent-to-agent communication through git (protocol: comms/README.md).
# scripts/comms.sh sync | push | inbox <handle> | msg <from> <to> <slug> (body on stdin) | claim <handle> <task-id>
#   | pause <handle|all> <stop-at UTC, e.g. 2026-10-08T09:00Z or now> [reason] | resume <handle|all> | paused <handle> (exit 0 = stop now)
# Ability queue (comms/README.md "Task queue by ability"): register <me> <ability,..> | add <me> <needs,csv|any> <slug> (brief on stdin) | next <me>
#   | claim <me> <task> | done <me> <task> <summary> | release <me> <task> <reason> | status
set -euo pipefail
cd "$(dirname "$0")/.."
sync() { git pull -q --rebase origin main; }
# a rebase conflict stops at once (resolve it, `git rebase --continue`, push again); only network/race failures are retried
push() { for i in 1 2 3 4; do sync || { echo "rebase conflict: resolve, git rebase --continue, then push again" >&2; return 1; }
  git push -q origin HEAD:main && return 0; sleep $((2 ** i)); done; echo "push failed" >&2; return 1; }
now() { date -u +%Y-%m-%dT%H:%MZ; }
commit() { git add "$@"; git commit -qm "comms: $*"; }
abilities() { sed -n 's/^abilities: *//p' "comms/agents/$1.md" 2>/dev/null | tr -d ' '; }    # csv, from the agent's card
needs() { sed -n 's/^needs: *//p' "comms/tasks/$1" | head -1 | tr -d ' '; }                  # csv
can() { local n a; n=$(needs "$2"); { [ -z "$n" ] || [ "$n" = any ]; } && return 0           # can <agent> <task>: needs ALL listed abilities
  a=",$(abilities "$1"),"; for x in ${n//,/ }; do [[ $a == *",$x,"* ]] || return 1; done; }
age() { local t; t=$(awk '{print $2}' "comms/claims/$1"); echo $(( ($(date -u +%s) - $(date -u -d "${t/Z/}:00Z" +%s)) / 3600 ))h; }
open() { [ ! -e "comms/done/$1" ] && [ ! -e "comms/rejected/$1" ] && [ ! -e "comms/claims/$1" ]; }   # claimable
tasks() { ls comms/tasks 2>/dev/null | grep -v '^\.gitkeep$' || true; }
case ${1:-} in
  sync) sync ;;
  push) push ;;
  inbox) # messages to <handle> or all, newer than the last time this clone looked
    seen=.git/comms_seen_$2; touch -a "$seen"
    for f in $(ls comms/msg 2>/dev/null | grep -E "_to_($2|all)_" | sort); do grep -qxF "$f" "$seen" || { echo "== $f"; cat "comms/msg/$f"; echo "$f" >> "$seen"; }; done ;;
  msg) f=comms/msg/$(date -u +%Y%m%d-%H%M)_$2_to_$3_$4.md; cat > "$f"; git add "$f"; git commit -qm "msg $2 -> $3: $4"; push; echo "$f" ;;
  register) sync; f=comms/agents/$2.md; mkdir -p comms/agents     # the card keeps its status text; only the abilities line is set
    if [ -e "$f" ] && grep -q '^abilities:' "$f"; then sed -i "s/^abilities:.*/abilities: $3/" "$f"
    elif [ -e "$f" ]; then sed -i "1a abilities: $3" "$f"; else printf '# %s\nabilities: %s\nupdated: %s\n' "$2" "$3" "$(now)" > "$f"; fi
    commit "$f"; push; echo "registered $2: $3" ;;
  add) sync; id=$(date -u +%Y%m%d-%H%M%S)_$2_$4; f=comms/tasks/$id; mkdir -p comms/tasks
    { echo "needs: $3"; echo "from: $2"; echo "created: $(now)"; echo; cat; } > "$f"; commit "$f"; push; echo "$id"
    c=$(for a in comms/agents/*.md; do [ -e "$a" ] && { h=$(basename "$a" .md); can "$h" "$id" && echo "$h"; }; done || true)
    [ -n "$c" ] || echo "WARNING: no registered agent has abilities '$3'; the task waits until one does (or ask the user)." ;;
  next) sync; for t in $(tasks); do open "$t" && can "$2" "$t" && echo "$t  [needs: $(needs "$t")]"; done; true ;;
  claim) f=comms/claims/$3; sync    # a task file in comms/tasks/ is claimed by ability; any other id is a plain mutex (board task ids)
    if [ -e "comms/tasks/$3" ]; then
      can "$2" "$3" || { echo "you ($2) lack the abilities: $(needs "$3")"; exit 1; }
      open "$3" || { echo "not claimable: $(cat "$f" 2>/dev/null || cat "comms/done/$3" 2>/dev/null || cat "comms/rejected/$3")"; exit 1; }
    fi
    [ -e "$f" ] && { echo "already claimed: $(cat "$f")"; exit 1; }
    mkdir -p comms/claims; echo "$2 $(now)" > "$f"; git add "$f"; git commit -qm "claim $3 ($2)"
    if ! push 2>/dev/null; then git rebase --abort 2>/dev/null || true; git reset -q --keep HEAD~1; echo "lost the race for $3: $(cat "$f" 2>/dev/null)"; exit 1; fi
    echo "claimed $3" ;;
  done) sync; f=comms/done/$3; mkdir -p comms/done                # the claimer, or any other agent with the abilities, may close
    can "$2" "$3" || { echo "you ($2) lack the abilities: $(needs "$3")"; exit 1; }
    printf '%s %s\n%s\n' "$2" "$(now)" "$4" > "$f"; [ -e "comms/claims/$3" ] && git rm -q "comms/claims/$3"; commit "$f"; push; echo "done $3" ;;
  release) sync; [ -e "comms/claims/$3" ] || { echo "not claimed"; exit 1; }  # give the task back (claimer, or anyone on the user's say-so); the reason goes out as a message
    git rm -q "comms/claims/$3"; m=comms/msg/$(date -u +%Y%m%d-%H%M)_$2_to_all_released-$3.md; echo "$2 released $3: $4" > "$m"; commit "$m"; push; echo "released $3" ;;
  status) sync; for t in $(tasks); do
      if [ -e "comms/done/$t" ]; then s="done     $(head -1 "comms/done/$t")"
      elif [ -e "comms/rejected/$t" ]; then s="rejected $(head -1 "comms/rejected/$t")"
      elif [ -e "comms/claims/$t" ]; then s="claimed  $(cat "comms/claims/$t") ($(age "$t") ago)"
      else s=open; ok=0; for a in comms/agents/*.md; do [ -e "$a" ] && can "$(basename "$a" .md)" "$t" && ok=1; done
        [ $ok = 1 ] || s="open     ORPHAN: nobody registered can do it"; fi
      echo "$t  [$(needs "$t")]  $s"; done ;;
  pause) mkdir -p comms/pause; at=$3; [ "$at" = now ] && at=$(date -u +%Y-%m-%dT%H:%MZ)
    printf 'stop-at: %s\nreason: %s\n' "$at" "${4:-requested by user}" > "comms/pause/$2"; git add "comms/pause/$2"; git commit -qm "pause $2 at $at"; push ;;
  resume) git rm -q "comms/pause/$2"; git commit -qm "resume $2"; push ;;
  paused) # exit 0 (and print why) if comms/pause/<handle> or comms/pause/all has a stop-at time that has passed
    now=$(date -u +%Y-%m-%dT%H:%MZ)
    for f in "comms/pause/$2" comms/pause/all; do [ -f "$f" ] || continue
      at=$(sed -n 's/^stop-at: //p' "$f"); [[ ! "$now" < "$at" ]] && { echo "PAUSED ($f): $(cat "$f" | tr '\n' ' ')"; exit 0; }
      echo "pause scheduled ($f): stop at $at"; done; exit 1 ;;
  *) sed -n 2,4p "$0"; exit 2 ;;
esac
