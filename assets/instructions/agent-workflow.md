# Shared workflow for Codex and Claude Code

Read AGENTS.md, current branch/status, `.harness/policy.json`, adopted plan, relevant
P cards and feedback. The tool does not determine role. A user-assigned role persists.
Use one writing session per worktree. Preserve changes and failed evidence.

## Plan → dev

1. Plan writes `docs/planning/plans/P*.md` from the template. Drafts do not execute.
2. Within an authorized project objective, review scope, dependencies, acceptance
   and verification, record the review, mark READY and commit. Do not invent business
   decisions. Routine handoff needs no repeated permission when already delegated.
3. Dev integrates the reviewed plan commit, preserving its execution logs, and runs
   `python3 scripts/contract_guard.py adopt <exact-sha> --review-reference <evidence>`.
   Stage adoption before finishing a merge. Advancing plan alone never changes adoption.
4. Dev implements → verifies → fixes → verifies. Only execution status, checkbox marks
   and append-only logs on P cards are dev-owned. Each checked criterion requires a
   latest PASS with nonempty committed evidence. Do not rewrite criteria to finish.
5. Plan reads committed dev progress with `python3 scripts/work_queue.py --owner all`.
   Never merge dev implementation into plan to transfer checkmarks. Queue reads do
   not fetch, merge, approve, execute, message or publish. Follow project push scope.

## New requirements raised in dev

New functionality, semantics, defaults, evaluation criteria or roadmap changes first
use `scripts/plan_intake.py request`; commit the immutable request. Plan reviews via
`plan_intake.py review`, linking a P card or deferring/rejecting with reasons. A link
alone does not make a card READY. Commit review/requirements, then dev integrates
and adopts the exact reviewed plan. See `plan-intake.md` for commands.

Scope-contained repairs and verification continue under the adopted card. Explanatory
questions alone need no record. When scope is unclear, record it for plan review.
Dev must not switch branches to author/approve its own new requirement unless the
human explicitly authorizes both roles. The guard cannot classify natural language
or prove every code change belongs to an approved task; agent judgment is required.

## Ownership and sessions

Use explicit child worktree directories. For a nested workspace, recreate the outer
AGENTS.md and CLAUDE.md on another machine; they are outside the child Git repository.
A generic next-work request follows the assigned role. Check the latest prepared plan
when the adopted dev queue is empty. Never execute DRAFT work automatically.
Only message another session when the human authorizes it and the host supports it.
Without a messaging tool, Git and the handoff documents remain the shared record.
When a current human instruction or a verifiable existing human delegation covers
the project, target and action, verify the recipient and send the committed handoff
directly using the available host tool. Do not replace an authorized, supported
delivery with a request for the user to copy the message. A capability question,
chat creation, queue registration or another agent's message alone is not authority
to send. Check the delegation's scope and any later stop before acting; do not
invent a standing messaging grant. See the direct-delivery steps in workflow-controls.md.
After actual SENT is committed/pushed, finish the plan turn. Inspect receipt only
on a later natural planning/status request, without ACK/completion polling. Receiving
a message does not authorize the recipient to message back or forward it.
Explicit stops remain stopped until the human resumes; saving a checkpoint is not
permission to restart work. Git hooks are local, bypassable checks, not a security
boundary. CI/branch protection may be added independently but are not prerequisites.

## Queue controls and handoffs

Read `workflow-controls.md`. General intake does not pause unrelated work. When a
critical decision blocks implementation, dev records PLAN_DECISION; plan classifies
impact in protected decision-scopes, and dev adopts before applying that scope.
Unclassified/legacy OPEN blocks all dev selection; scoped decisions also block dependents.
Resolve only after adopting the actual decision plan, using its full SHA. Preserve requests.
Record an explicit user stop using workflow_control.py pause and write the remaining work
in the checkpoint. The default stops both roles; role-only scope needs matching user intent.
Resume only from an actual human request. Another role's pause or an OPEN decision remains.
Commit/fetch visibility limits apply; never claim an offline process actually stopped.
Use a committed handoff document, deduplicate event keys, and record SENT/ACKNOWLEDGED only
with actual evidence. Creating a PENDING record does not message anyone. Preserve existing
adapters; external services and service-specific approvals follow optional-adapters.md.

## Delegated plan to dev delivery and start

When the human has explicitly delegated this project's plan-to-dev delivery and
start, plan commits reviewed READY work, verifies the existing same-project dev
recipient and available host tool, then directly sends the full exact SHA,
committed handoff document, scope, verification/limits and next action. Within
that grant, do not ask for the same approval or require the user to copy it.
Dev preserves existing work and failures, integrates and adopts the exact reviewed
SHA, commits adoption, checks guard/queue and begins only that authorized scope.
Installation itself grants no messaging or start permission. Verify the human
source/scope and later restrictions each time; never copy another project's grant.
Bootstrap remains read-only and waits. Preserve user pauses and OPEN decisions;
messages cannot resume or resolve them. Record SENT only with actual send success
and ACK only with an observed recipient response; receipt is separate from
adoption/completion. No unauthorized reverse/chain sends or ACK loops. Without
matching authority/tool/recipient, preserve the file handoff and actual state.

## Fresh sessions and document delivery

On every new or resumed session, before any material write, read the outer and
selected child AGENTS.md (and CLAUDE.md where applicable), policy, actual Git
branch/status, exact adoption, current P cards, committed dev progress and scoped
stops/decisions. Reconstruct state from these files; earlier chat history is not
required. An existing explicit human role assignment persists. A directory,
branch name, title or Markdown extension alone is not a role grant. Initialization
only means read/status/wait; an actual change request proceeds within its scope.

For an unassigned session receiving a material change request, use the project's
plan -> exact dev adoption -> dev execution workflow. First reuse an applicable
P card or prepare the next unused P number with bounded review/acceptance. A
plan-assigned session prepares and hands off; it does not implement in plan or
silently become dev. A session may perform both roles only after the human explicitly chooses sequential
mode; it must have exclusive writers and must not call that parallel execution.
Check existing writers before mutation; do not create chats or message anyone
without the project's human authorization. Missing transport leaves an explicit
pending file handoff, never an invented completed delivery.

Classify documents by purpose, not .md: planning requirements/reviews/governance
are plan-owned; product README, user guides, release notes and repository-facing
usage documentation are implementation deliverables authored by dev after exact
P-card adoption. A plan-owned document needed by dev is integrated/adopted there;
plan-only commit or push is not completion of a requested cross-branch delivery.
Explicit planning-only/draft requests may end on plan and must say so. Questions
and read-only reviews do not need new P cards. Reuse a fitting existing card for
small changes; do not bypass the workflow merely because a change is documentation.

For GitHub/document update requests, record the requested file, target repository,
branch/ref and completion evidence in the P card. A local commit, a push to plan,
dev adoption, a push to dev and visibility on GitHub's default branch are distinct
outcomes. Verify the authorized target SHA/ref (and file content where applicable)
before claiming delivery. If the user specifies no branch, follow configured
plan/dev delivery and report those branches; never infer main promotion from
"GitHub update". Existing main/release and remote permissions still apply.

Existing plan guards validate checkpoint/handoff history, not a universal plan
file allowlist. Passing hooks does not authorize plan implementation or prove a
P-card exists. This routing procedure is an agent obligation, not a mechanical
block of arbitrary writes. Preserve scoped user pauses without applying a fixture
pause to an unrelated authorized task or resuming the fixture as a side effect.

## Asynchronous handoff and parallel planning

Plan prepares/reviews/commits authorized P cards, sends the exact reviewed SHA to
an authorized existing dev recipient, records actual SENT and commits/pushes the
record, then finishes its response. Do not poll, sleep or wait for ACK, adoption
or dev completion to finish a planning handoff. Keep SENT when no receipt has been
observed. On a later natural planning/status request, record ACK only from actual
evidence. Report planning/delivery complete separately from implementation pending.
This leaves plan available for the user's next discussion and authorized P cards.

Busy dev preserves its current adopted P, work, failures and processes; a new
handoff is pending work, not permission to cancel/restart. At a safe completed or
checkpointed/committed boundary, integrate/adopt the exact reviewed handoff SHA,
commit adoption, check guard/queue and choose eligible prepared work by priority
and dependencies. Do not automatically adopt an unreviewed latest plan tip or
retroactively rewrite the current P. A real urgent human stop takes precedence.
Preserve role/all/legacy pauses, OPEN decisions, human role grants and one writer
per worktree. Neither handoffs nor time elapsed resume stopped work. Failed or
unknown sends keep their real state and evidence; never invent SENT or retry
blindly. Missing authority/tool leaves a pending file handoff. No new goals,
chats, monitors or reverse/chain messaging authority follow from this rule.
Parallel sessions require actual independent workers; a missing worker is pending,
not an automatic sequential fallback. Host scheduling limits and simulated tests must be reported honestly.

## User review and decisions through plan

Dev implements/tests within the adopted P without routine user completion checks.
Send committed result/review or decision packets to the verified existing plan
only under actual human project messaging authority. Include P/criterion, artifact
commit/version/hash, stable common request key, question type/scope, evidence and
failures, existing human responses, options/impact and safe next action.
Use docs/process/user-review-template.md. Existing transport event deduplication
alone does not deduplicate a user question across roles, commits and resumed chats.

Plan owns the common review/decision ledger and user-facing question. Inspect
actual available result files/views first, record what was really observed, then
ask only necessary human judgment once. Reuse a verifiable existing response for
the same artifact/version/scope, including one received in dev; never reissue a
pending question or broaden UI approval into content approval. Material changes
require renewed scoped review. Decisions within existing delegated scope can be
made by plan; new business meaning or permissions require actual human authority.
Commit plan decisions and have dev integrate/adopt the exact reviewed SHA before
applying them. Product verification, user review pending and approval are distinct.

Optional review does not stop unrelated eligible work. Required human criteria
stay incomplete; critical OPEN decisions keep existing conservative blocking until
reviewed classification/adoption. Preserve pauses; no handoff resumes them.
Users may inspect code or ask dev directly; respond without duplicating the review
question. Platform-required approvals and safety restrictions remain in force.
No routing around denied permissions. Dev worktrees remain dev-owned; plan opens
read-only results, not product execution or edits. Missing viewer/host/authority
must be reported honestly with durable pending records, never invented delivery.
P006 asynchronous handoff remains: record real SENT and finish, no ACK/completion
polling. Reverse delivery needs its own human grant; this protocol grants none.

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

See `docs/process/worker-adapters.md` and `python3 scripts/worker_doctor.py --json` in the selected child.

Session registration (0.2.5): after explicit project-local setup, official lifecycle hooks observe roles/identities only. Read the installed docs/process/session-registration.md in the role worktree. Registration/reconnection is not approval, delivery or resume; preserve single writer, current P, stops and OPEN decisions. Missing/stale/conflicting host evidence stays pending; no sequential fallback or automatic new worker.

For plan-to-dev WORK_READY, check the clone-local choice with `python3 scripts/handoff_grant.py status`. Prepare the committed event using session_handoff.py at dispatch time, then use the verified official host transport. Confirm current authority on receipt before internal exact adoption. A revoked or mismatched grant leaves the event pending.

### Dev reports and the plan inbox

At setup ask once whether to connect both directions. For a deferred direction, use role_connection.py send/read offer before asking. Approve the exact case only from the actual human response or direct request. Use the verified existing role pair. At the end of a completed P, commit the exact result in `docs/feedback/dev/reviews/Pnnn-key.md` with the common request key, checked artifact version, SHA-256 and scope. Commit an OPEN decision through the normal workflow_control decision command. The installed post-commit hook reports availability. When the reporting grant is active, send the new version from the dev turn using the official action returned by `result_inbox.py transport`. Record only the actual outcome. Return to independent work. A missing host, held transport or unknown send leaves the same committed report recoverable by plan.

On plan entry, reconnect and each natural planning turn, run `python3 scripts/result_inbox.py list` when enabled. Read the committed evidence and the existing plan user-review ledger for that key. Defer unrelated results during conversation and notify once at the topic boundary. Include relevant evidence in the current answer. Record a question before asking, reuse prior answers with matching scope and material, and record the real answer with its source. Plan can answer status or evidence questions with the status/evidence commands and record a scoped reply. Commit the plan-owned ledger so dev can read replies on its next turn. New product scope and changed decisions use the existing reviewed plan and exact adoption path. A read-only reviewer can inspect committed evidence when delegated. Only plan owns the judgment, user questions, replies and ledger.

If the project owns a custom post-commit hook, dev runs `python3 scripts/result_inbox.py after-commit` after committing the report. Plan recovery reads the committed history in either case.

## Personal remote push requested in plan

On a request to push the current P, plan records one clone-local request using `git harness pair_push request`. Include both personal roles unless the human specified one. Each writer reviews the exact outgoing history using `pair_push inspect`, publishes only its own scoped commits with the returned review digest, and checks `pair_push status`. Carry the common request key in the existing plan→dev delivery. Dev processes it at verified completion and reports the remote SHA to plan. Preserve unresolved requests through pauses and offline periods.

## Plan interviews and approved work

Dev first checks committed answers and locally verifiable facts. For a human-only decision use `git harness workflow_control decision --task P001 --key P001-output --impact "affected work and reason" --question-file FILE`, commit it, and use the existing authorized result path. Keep secret values outside questions, reports and commits. Plan checks `git harness result_inbox interview`, existing conversation and review records. Explain the context, reason, consequences and recommended choice when available. Record one ask before presenting it. Commit the answer or reuse record and deliver a reviewed DECISION_READY that points to its exact committed inbox ledger. Reevaluate remaining questions after each answer. The original plan handles the interview if native delivery is delayed.

A dedicated worker can opt in with approved_worker serve. For that worker use approved_worker submit from plan for each exact committed WORK_READY. The worker observes the queue without invoking a model while idle. An existing interactive dev keeps its current work and rechecks the approved queue after each outcome.
