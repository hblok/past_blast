# Task template (copy into `scripts/comms.sh add <me> <needs> <slug> <<'EOF' ... EOF`)

Write the brief so an agent that has never seen this repo can finish it. Weaker or cheaper agents need every field filled.

    Goal: one sentence, what exists afterwards that does not exist now.
    Read first: exact paths (plan file, the DEVLOG/PROCESS note, the nearest CLAUDE.md). Nothing else is assumed.
    Touch only: the files/folders the agent may edit. Everything else is read-only.
    Do not: things that look tempting but are out of scope (no new abstractions, no art changes, no re-tuning of goldens).
    Steps: numbered, small, one commit each. Name the commit message pattern.
    Check: the exact command(s) and the expected result (exit 0, golden unchanged, N frames identical).
    Done = check green + pushed to `main` (pull --rebase first; never force-push) + a DEVLOG line + `scripts/comms.sh done` with the output paths.
    If stuck: `scripts/comms.sh release` with the reason; do not guess at visual intent.
    Needs: coder,tester  (add `designer`/`image-gen` only for a task the agent can really do; see plans/multi_agent_comms.md "Mixed-ability agents")

Rules for every task: named-path `git add` (never `-A`), checks green before each commit, push each step, no edits outside "Touch only".
