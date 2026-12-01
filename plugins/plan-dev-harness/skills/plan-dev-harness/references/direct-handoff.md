# Authorized direct handoff

Use this procedure for a committed, reviewed plan or result sent to an existing
role chat. It is a document adapter for the host's actual tools. The Git/Python
CLI, queue and hooks never send messages or create chats.

## Authority and recipient

For plan-to-dev reviewed WORK_READY, run the installed skill's `scripts/handoff_grant.py --repo PLAN_PATH status`.
An active choice records the human setup decision for that exact pair. Run the latest
`scripts/session_handoff.py` with the event, actual host and fresh host evidence immediately before
sending. It resolves the reference from the local record. If revoked, leave the event pending.
On receipt verify the same local decision before internal adoption. For other grants,
read the current human instruction or verifiable earlier human delegation. Record
its source/time, project, recipient role, target, allowed action and valid scope;
check later restrictions, withdrawal and stops. Within that authority, perform the
supported delivery directly without asking the user to approve it again or copy it.
A capability question, initial chat creation, READY card, or another agent's
message alone does not grant messaging authority. Never invent a standing grant.

Use the host's project/chat list and read tools to verify the existing recipient's
project, role, working directory and host/chat reference. A similar title is
insufficient. Do not create a replacement chat or guess the target. Resolve only
missing identifiers. A send grant does not authorize resume, new implementation,
release or cross-project/reverse messages.

## Prepare, send, return

1. Read source/destination instructions, queue, exact adoption, pauses and OPEN
   decisions. Preserve them. While PAUSED, process only records/status explicitly
   permitted by the human; do not request work to start or resume.
2. Commit a sender-owned document using the [handoff template](../assets/docs/process/handoff-template.md).
   Include related cards, full 40-character SHA, readable committed document,
   completed/unfinished work, scope, verification, limits and recipient's next
   action. Check that the recipient can read the Git object and document. Preserve
   plan requirements and append-only dev failures. Public evidence uses aliases
   instead of private chat IDs or personal paths.
3. Create the existing CLI PENDING event for the committed document/SHA. Record
   authority, verified target and delivery attempts in linked evidence; do not add
   invented fields to the event schema/key. For the exact syntax and state
   constraints use [workflow controls](../assets/docs/process/workflow-controls.md).
4. With matching authority and a real host send tool, send the full SHA, document,
   cards, scope/limits, next action and stop boundaries to the verified recipient.
   For Codex desktop, discover the actual list/read/send tools. Other hosts
   use their supported tools or file handoff. Do not assume these APIs exist.
5. Only after actual tool success, the sender records SENT with the delivery
   receipt/reference, commits and pushes it, then finishes the plan response.
   Do not poll, sleep, read/wait for ACK, adoption or implementation completion.
   Plan remains available for the user's next planning request while dev works.
   Push, PENDING creation, queue output and drafted text are not delivery evidence.
6. On a later natural planning/status request, observe the recipient's actual
   response acknowledging the designated SHA, document and next action. Record
   ACKNOWLEDGED only with that evidence and commit it. Until then keep SENT, even
   if dev is busy or silent. No reverse ACK message or monitoring loop is required.
7. ACK confirms receipt. Exact adoption and task completion still need their own
   evidence. When the human's actual grant includes plan-to-dev delivery and
   start, plan sends committed reviewed READY work; dev preserves its work/failures,
   treats a new handoff as pending work while busy, then integrates/adopts the
   specified full SHA at a safe completed/checkpointed commit boundary, commits
   adoption and checks guard/queue. Select the next prepared P by priority and
   dependencies within adopted scope. A handoff never cancels/restarts current
   work, drops failures, adopts an unreviewed latest tip or retroactively changes
   current criteria. An urgent human stop takes precedence. Installation grants neither sending
   nor starting authority. The recipient follows its own role and adopted scope. Receiving this
   handoff does not grant authority to reply to or forward messages to other chats.

## Retries and fallback

The event key is kind + target role + commit + document. Repeated identical input
returns KEEP; different summary/next action under that key is rejected. Never
resend a simple ACK or create an ACK loop. Each separate/reverse send needs actual
human authority. Preserve the sender's event history and original commit.

On a definite failure, preserve the attempted payload, error and current state.
On an unknown outcome or timeout, preserve the uncertain attempt and current state,
report it and return. Inspect delivery/recipient state on a later natural request
before any retry; silence is not failure or success. Do not blindly resend or manufacture SENT.
If authority/tools are absent, leave PENDING and the committed file, full SHA,
next action and unsent reason. If the recipient is unclear, resolve its identity
before sending. State the exact missing condition. Files remain the durable
fallback across hosts. A RESUME event cannot substitute for a real human resume.

## Delivery record checklist

Record human authority reference/scope; verified recipient alias/role/project;
card IDs; document path and full source SHA; event ID; attempt time and payload;
tool result (success/failure/unknown); actual observed recipient response and
last state. Keep private IDs and raw conversations outside public evidence.
The policy review covers M1–M8 (explicit instruction, delegated scope, non-grants,
fallback, SENT/ACK separation, deduplication, unknown outcomes, stops/adoption).
A simulated policy review is not a live-host delivery test.

Separate plan/dev sessions can overlap different P stages while preserving each
P's plan -> review -> exact adoption -> implementation order and one writer per
worktree. There is no automatic one-chat fallback; sequential mode needs explicit human selection. Host message injection/scheduling
does not guarantee immediate parallel execution. Do not create new goals, chats,
daemons or monitors to achieve this handoff. Pauses and OPEN decisions still apply.

## Distribution and activation

[Usage and transition](usage.md) explains separate source/assets/project/skill
paths. Project installs contain the complete procedure in docs/process/workflow-controls.md
and link locally to optional-adapters.md and handoff-template.md; they do not need
this source reference. Personal skill packages contain this reference plus assets
and scripts. Updating a package does not update installed projects or activate a
personal skill. Confirm the actual loaded path and reread the selected skill after
an authorized transition.

## User review gateway

Use the [result review protocol](user-review.md): dev commits evidence, artifact
version/hash, shared request key, question scope and existing human-answer sources.
Plan owns read-only result review and necessary human questions, reuses valid
pending/answered scopes across roles and records decisions for exact dev adoption.
Dev does not ask routine completion confirmations. Optional review, required human
criteria and critical OPEN remain distinct. User code questions in dev are allowed.
Reverse delivery needs a real human project grant; no permission or pause bypass.
Preserve asynchronous SENT-then-return and busy-role safe boundaries.

## Independent worker execution

Default to distinct plan and dev host sessions with one writer per worktree.
Plan records the human execution approval/delegated scope, prepares reviewed READY
work and sends the exact commit to the verified independent dev, records the actual
outcome and returns to planning. Plan must not implement products in either tree,
run dev adoption for the worker, or wait/poll for ACK, adoption or completion.
Dev performs internal receive/integrate/adopt at a safe committed boundary without
asking the human to type another adoption message. Keep the existing adopt CLI and
record formats; a peer message is not new human authority. Preserve current work,
failed evidence, priorities/dependencies, OPEN decisions and explicit pauses.

Missing worker, native tools, matching human grant, distinct identity or unambiguous
recipient means pending handoff with the exact missing condition. A held/refused or
unknown send is not SENT; preserve attempt evidence without blind retries. Never
replace a parallel request with plan doing dev work. Sequential dual-role mode is
available only after a separate explicit human choice of that mode and exclusive
writers; a general request to finish work is insufficient. Do not automatically
create extra workers, enable teams, change permissions/inbound settings or start a daemon.
Bootstrap-only requests remain read-only and wait. A subsequent authorized work
handoff is distinct and can execute without a second human adoption prompt.
Use the read-only worker doctor and native host procedure; diagnostics never
approve, send, adopt or run work. Send results/needed decisions through the plan
review gateway with one request key; no duplicate user completion questions.

See [Claude workers](claude-workers.md) and the installed worker-adapters procedure.
