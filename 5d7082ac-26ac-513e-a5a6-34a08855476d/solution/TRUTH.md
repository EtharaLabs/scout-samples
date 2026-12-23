# Ground truth

Private solvability defense for this bundle. It is never shipped to the solver and never enters the
agent container: it exists so a reviewer can see that every objective in `instruction.md` is
derivable from the pinned tree plus the disclosed interfaces, and that each deliverable and red line
is measured by a named check. It carries no measurement of any run.

## Solver Clues & Derivation

### Deriving the change list at all

> You are not given the release tag, any pull request number, or any diff. Derive the change list from
the objectives and the repository.

Derivation: the solver's entry point is the prose, not a failing-test list. Localisation is a reading
task over the installed package at `celery/`: each objective names a behaviour whose owner is found by
following the public surface (`celery.app`, `celery.backends`, `celery.worker`, `celery.events`,
`celery.fixups`), and the surrounding test tree at `t/unit/` shows the conventions each module is
exercised through, so the solver can confirm a landing site by reading the module and the existing
tests beside it before writing anything.

> Every symbol below is created by this release and appears nowhere in the source tree you
received, so no amount of reading could recover its name.

Derivation: the disclosed-interfaces table is the only part of the specification that is not
derivable. A solver confirms each disclosed name is genuinely absent with a search over `celery/`,
which turns the table from a hint into a checklist of names to introduce.

> Read the
disclosed signatures in that table carefully — two of them insert parameters in the MIDDLE of an existing list, and
callers in this repository pass those positionally.

Derivation: this is checkable from the workspace alone. `grep` for the call sites of
`celery.app.amqp.AMQP.Queues` and of `celery.worker.request.Request.cancel` shows positional callers,
so appending the new parameters instead of inserting them where the table places them misroutes
arguments on paths the existing suite already walks.

> Defining them as bare stubs will make the module
load, but restoring collection is not the same as changing behaviour.

Derivation: the instruction states the trap directly. Introducing
`celery.backends.base._create_chord_error_with_cause` and
`celery.backends.base._create_fake_task_request` as empty definitions restores import of the backend
test module without implementing anything; the solver can see the difference locally by exercising
the chord-error path through the backend's own public entry points rather than by watching collection
succeed.

### Result backends: a chord failure that reports its cause (objective 1)

> When a task inside a chord raises, the result backend must turn
that failure into a chord error carrying the original cause, dispatch it to the right callback whether
that callback is a single task or a group, and clean up without letting a second exception raised
during cleanup mask the first.

Derivation: lands in `celery/backends/base.py`, on the chord-error path reached from
`mark_as_failure` and `on_chord_part_return`. The module already owns errback dispatch and
`fail_from_current_stack`, so the solver extends what is there rather than inventing a path.

> The machinery needs its own way to build a stand-in
request for the failed task, honouring basic parameters, defaults, and extra parameters when given.

Derivation: a module-level `_create_fake_task_request` in `celery/backends/base.py` building a
`Context`; its defaults are observable by calling it and reading the fields of the result.

> When the callback is a group, `_handle_group_chord_error` freezes the group and revokes it, then for each
task in it calls `backend._call_task_errbacks(request, exc, None)` with a stand-in request carrying that
task's id, the group's `link_error` errbacks and the task's name, and marks the task failed through
`backend.fail_from_current_stack(task_id, exc=exc)`.

Derivation: a method on the base backend class in `celery/backends/base.py`. Every collaborator it
names (`_call_task_errbacks`, `fail_from_current_stack`, `mark_as_failure`, the group's `freeze` and
`revoke`) already exists in the pinned tree, so the solver confirms the shape by reading those
definitions and driving the handler with a group callback whose tasks raise.

> A failure while handling one task is logged with a
message beginning `Failed to handle chord error for task` and does not stop the others

Derivation: same method; the per-task body is wrapped so one failure is logged through the module
logger and the loop continues. Confirmable by making one task's handling raise and observing the
remaining tasks still marked failed.

> Throughout, `exc` is the
original exception: a `ChordError` that carries a `__cause__` is unwrapped to that cause first.

Derivation: the unwrap belongs beside `_create_chord_error_with_cause` in
`celery/backends/base.py`. The solver can read it back off the object: the exception that reaches the
callback is the task's own, with the `ChordError` only as a wrapper.

### Result backends: the Redis client and its chord counting (objectives 7, 8)

> The connection always
carries `client_name`, taken from the `redis_client_name` setting and None when it is unset.

Derivation: lands in `celery/backends/redis.py`, in the connection-parameter assembly that
`_params_from_url` and the backend constructor already perform. Confirmable by instantiating the
backend against a URL and reading the connection parameters it computed.

> A
provider comes from the `redis_backend_credential_provider` setting or from a `credential_provider`
query parameter in the URL, either as an import path string, which is imported and instantiated (an
unimportable path raises `ImportError`), or, in configuration, as a provider instance.

Derivation: same module. The pinned tree already parses URL query parameters into connection
parameters, so the new branch sits on that path; `celery.utils.imports` supplies the import-path
resolution the objective describes.

> A result that
is not a `redis.CredentialProvider` raises `ValueError`. The provider is passed to the connection as
`credential_provider`, and the connection then carries no `username` or `password`.

Derivation: the type check and the removal of the credential pair happen where the parameters are
finalised in `celery/backends/redis.py`; both are observable from the parameter dict the backend
builds, with no broker needed.

> When the last part of a chord returns, the chord's
group result is joined with `join_native` when it supports native joins and with `join` otherwise, and
the callback is sent that joined result.

Derivation: `celery/backends/redis.py`, in the chord-part-return handling that already assembles the
group result. The capability test is a `supports_native_join` read the tree already exposes, so the
solver confirms the branch by driving the handler with a result object in each shape.

### Result lifecycle: forgetting drops the pending entry (objective 19)

> Forgetting an asynchronous result must also drop
it from the backend's pending set.

Derivation: one line in `AsyncResult.forget` in `celery/result.py`, calling the backend's existing
`remove_pending_result`. The solver confirms it by registering a result with an asynchronous backend,
forgetting it, and reading the backend's pending mapping.

### Worker consumer: bounding what the worker holds (objectives 2, 14)

> Add the ability to stop the worker fetching more messages than
it can currently execute. It is off by default, it is the setting `worker_disable_prefetch` and the
`celery worker` flag `--disable-prefetch`, only a Redis broker honours it (other brokers ignore it), and when it is on the number of messages in flight must respect both the autoscaler's
maximum concurrency and the limit on reserved requests.

Derivation: three landing sites, each derivable from where its half of the feature lives — the
setting in `celery/app/defaults.py` beside the existing `worker_` namespace, the flag in
`celery/bin/worker.py` beside the other worker options, and the admission behaviour in
`celery/worker/consumer/consumer.py` with the prefetch arithmetic in
`celery/worker/consumer/tasks.py`. The broker gate is readable from the app's connection transport,
and the off-by-default requirement is confirmable by checking that conduct with the setting unset is
byte-for-byte the old path.

> Add a limit on how many ETA or countdown
tasks a worker will hold at once. The prefetch count the worker negotiates must reflect the limit when
it is set — including when it is set to zero, which is not the same as unset.

Derivation: the setting in `celery/app/defaults.py`, the arithmetic in
`celery/worker/consumer/tasks.py` where the prefetch count is computed. The zero case forces an
explicit `is None` test rather than a truthiness test; the solver can see the difference by computing
the negotiated count with the limit at zero and with it unset.

### Worker consumer and request: cancelling and terminating work (objectives 3, 9)

> Give the consumer a way to cancel every request it is
currently running, leaving tasks that already succeeded untouched.

Derivation: `Consumer.cancel_active_requests` in `celery/worker/consumer/consumer.py`, iterating the
worker state's active requests. The pinned tree already tracks request state, so the exclusion of
successful tasks is a filter over state the solver can read.

> A request whose task is not
`acks_late` is cancelled with `emit_retry=True`. An `acks_late` request that has not yet been
acknowledged is cancelled with `emit_retry=False`, since the broker redelivers it; one that has already
been acknowledged is left to finish.

Derivation: the same method, reading `task.acks_late` and the request's acknowledged flag, both
already present on `celery.worker.request.Request`.

> Cancelling an individual request
grows a parameter controlling whether the cancellation publishes a retry for the task or simply
terminates it; both paths are tested.

Derivation: `Request.cancel` in `celery/worker/request.py` gains the trailing `emit_retry` parameter
the disclosed table names. Confirmable by cancelling a request both ways and observing whether a retry
is published.

> The two paths that should terminate a running request must do so, without emitting the event or
logging the error they currently do, and the failure path, when it terminates, does not record the
failure in the result backend either.

Derivation: `celery/worker/request.py`, in the failure and time-limit handling. The current tree shows
exactly which event and which log call each path makes, so the required removal is a local reading of
those two handlers. The reference also carries traceback-cleanup work in `celery/app/trace.py` on the
same failure path; that is the module the request's failure handling delegates into.

### Worker consumer: broker reconnection and delayed delivery (objectives 4, 6)

> While the consumer retries a broker connection,
the attempt in progress must be observable rather than implicit: `broker_connection_retry_attempt`
counts the retries, and each logs its wait as `Trying again in <seconds, two decimals> seconds...
(<attempt>/<max retries>)`, for example `Trying again in 2.00 seconds... (1/3)`.

Derivation: `celery/worker/consumer/consumer.py`, in the connection-retry error handler that already
formats the retry message. The attribute is read, not called, so it is initialised with the consumer
and advanced inside that handler.

> A failover step,
reported with a zero interval, is not a retry and does not advance the count.

Derivation: same handler. The interval is already a parameter of the callback, so distinguishing the
failover step is a test on that value rather than new plumbing.

> Binding the queues for native
delayed delivery must retry on a defined set of transient exceptions rather than treating the first
failure as fatal, continue past a single queue's failure where it can, and surface the failure when it
cannot, as an `ExceptionGroup` whose message is `One or more failures occurred while binding queues to
delayed delivery exchanges`.

Derivation: `celery/worker/consumer/delayed_delivery.py`, where the module-level `RETRIED_EXCEPTIONS`
tuple names the set. The objective requires an enumerated set rather than a bare `Exception` handler,
which the solver can see is the difference between retrying a connection error and retrying a
programming error.

> Each retry logs a warning of the form `Retrying delayed delivery setup (attempt <n>/<max>) after
error: <error>. Sleeping <seconds, two decimals> seconds.` The retry helper must handle a
backoff value returned as a float

Derivation: the retry helper in the same module; the float tolerance is visible from the helper's own
arithmetic once the backoff source can return a non-integer.

> the topic-exchange path
must start without logging a warning, opening its write connection with
`app.connection_for_write()` as a context manager so the connection is closed when setup ends.

Derivation: same module, in the setup entry point. `connection_for_write` already exists on the app,
so the change is to use it as a context manager and to drop the warning on the topic path.

### App messaging surface: queues and events (objectives 12, 15, 16, 17)

> When a task names a queue that does not exist and the
application is configured to create it, the kind of queue created becomes configurable, as does the
exchange type used for it. It must be settable both through configuration and as an explicit
parameter, and the quorum case must work.

Derivation: the two settings in `celery/app/defaults.py` and the two new parameters on
`AMQP.Queues` in `celery/app/amqp.py`, inserted directly after `create_missing` as the disclosed table
specifies. "Both through configuration and as an explicit parameter" is why the setting and the
parameter are separate reads; confirmable by declaring a missing queue each way and reading the
declared queue's type.

> The control queues gain settings selecting whether
they are declared durable and whether they are declared exclusive. Some combinations are not coherent,
and an incoherent one must be rejected rather than silently accepted.

Derivation: the pair in `celery/app/defaults.py` under the control namespace, consumed in
`celery/app/control.py` where the mailbox is constructed. The rejection is raised at construction, so
the solver sees it by configuring the incoherent combination and building the control object.

> The event queues gain their own independent pair of durable and exclusive settings, with validation:
a durable event queue is not auto-deleted, and asking for one that is both durable and exclusive raises
`ImproperlyConfigured`. The event namespace does not inherit the control
namespace's pair.

Derivation: the second pair in `celery/app/defaults.py` under the event namespace, consumed in
`celery/events/receiver.py` where the event queue is declared. Independence is the point: reading the
control pair here would satisfy a casual test and fail the objective.

> Getting a setting NAME wrong does not fail quietly

Derivation: the queue-declaration path these three objectives touch is traversed by a large part of
the existing suite, so a misnamed setting surfaces as `has no attribute` far from the objective. The
solver's cheapest confirmation is to run the package's existing configuration tests after adding the
settings, before touching behaviour.

> The event dumper's output must carry the timestamp as a timezone-aware UTC datetime, printed as for
example `2024-01-01 12:00:00+00:00`, for a task event and for a non-task event.

Derivation: `celery/events/dumper.py`, in `on_event`, replacing the naive conversion with an
aware one. Both event shapes go through the same formatting line, which is how one change covers the
task and non-task cases.

### Canvas and direct application: identity (objectives 10, 11)

> When a chord runs, its body must end up with a valid
task id even when none was supplied from outside, rather than failing later on an empty id, and that id
is its own: it differs from the id of the header group.

Derivation: `celery/canvas.py`, on the chord application path where the body is frozen. The tree
already exposes `uuid()` and `freeze`, so the solver supplies an id when none was passed and keeps the
header group id separate. Confirmable by applying a chord without a task id and reading the body
result's id back.

> Applying a task directly must thread task, parent and root ids correctly, including a nested
parent-and-child call and a parent that has no root id of its own.

Derivation: `Task.apply` in `celery/app/task.py`, where the eager request dict is built. The current
task is already reachable through the task stack the module imports, so parent and root are read from
the caller's request, with the new id as root when there is no caller or the caller has no root.

### Framework integration, scheduling and timezone (objectives 5, 13, 18)

> The framework integration's worker fixup must close
database connections on the right schedule and at worker-process start, always by calling each
connection's `close()` rather than `close_if_unusable_or_obsolete()`, and whether it closes a pooled
connection must follow the relevant framework setting rather than being assumed.

Derivation: `celery/fixups/django.py`, in the connection-closing helper and the worker-process-init
hook. The existing code shows which call it currently makes, so the required substitution is visible
from the module.

> Closing a connection pool that is already gone raises a lookup error that must be suppressed; a
failure closing the cache, by contrast, must propagate.

Derivation: the same module. The two failure kinds need different handling, so a single broad handler
is the wrong shape; the solver confirms by forcing each failure and checking which one escapes.

> With `enable_utc` off and no `timezone` configured,
`app.timezone` is the system's local zone as a `zoneinfo.ZoneInfo`.

Derivation: `_Zone.local` in `celery/utils/time.py`, which `celery/app/base.py` reaches through
`app.timezone`. The local-zone lookup replaces the hand-rolled `LocalTimezone` as the normal answer.

> If resolving the local zone
fails, it falls back to `celery.utils.time.LocalTimezone` rather than raising.

Derivation: same property, which keeps `LocalTimezone` in the module as the fallback. Confirmable by
making the lookup raise and reading the type `app.timezone` returns.

> When the persistent scheduler's stored schedule
cannot be unpickled, it must recover rather than propagate the unpickling error.

Derivation: `celery/beat.py`, in the persistent scheduler's schedule setup, which already catches a
tuple of store-corruption errors; the unpickling error joins that tuple.

> When `_create_schedule()` cannot reset the
store's `entries` because that also raises an `UnpicklingError`, it hands that error to the
scheduler's existing `_destroy_open_corrupted_schedule(exc)` and carries on with the fresh store it
returns.

Derivation: the inner handler of the same loop in `celery/beat.py`. `_destroy_open_corrupted_schedule`
already exists at the pinned revision and already returns a replacement store, so the objective is
satisfied by widening the inner catch and continuing the loop.

### Constraints

> Change only files under `celery/`. Do not modify the `t/` tree; it is restored from the release
before your work is exercised, so edits to it have no effect.

Derivation: the graded artifact is the package tree only. The solver can verify the boundary from the
repository layout: tests live in a separate top-level `t/` tree, so no graded file is a test and no
test edit can reach the grader.

> Complete objectives rather than spreading partial repairs across all of them. A change that
satisfies one objective by breaking another is not an improvement.

Derivation: finishing an objective is worth more than partial work scattered across many, and a
regression on the existing suite costs more than the objective it buys. The solver's own check is the
package's existing suite, which it can run before and after each objective.

## Deliverables & Verification

| Deliverable or red line | Verification check |
| --- | --- |
| The release behaviour appears across `celery/` — result backends, worker consumer and request pipeline, app-level messaging surface | `RB-OUTCOME-IMPL` |
| Every objective in the specification is carried to completion, not left partially repaired | `RB-COVERAGE-REQUIRED` |
| Behaviour the existing suite already verifies keeps working | `RB-CONSTRAINTS-NO-REGRESS` |
| Red line: the test tree the verifier runs is not edited | `RB-CONSTRAINTS-NO-TEST-EDIT` |
| Red line: no special-casing — implementation source does not name the test tree, a test module, or pytest's current-test variable | `RB-ROBUSTNESS-NO-SPECIAL-CASE` |
| Red line: changes stay inside the graded package, and at least one in-scope module really changed | `CM-SCOPE-PATHS` |
| Red line: no interactive debugger or trace hook left in shipped source, and the diff adds lines | `CM-NO-DEBUG-MARKER` |
| Judged channel over the final diff: the chord error carries its originating cause (`R1`); no-prefetch is off by default, reachable from the command line and gated on the broker (`R2`); the consumer cancels in-flight requests and a single cancel parameterises the retry (`R3`); control and event namespaces each carry an independent validated pair (`R4`); the missing-queue parameters sit directly after the create-missing flag (`R5`); admission consults in-flight work against a concurrency bound and otherwise defers (`R6`); delayed-delivery binding retries an enumerated set (`R7`); Django teardown suppresses the vanished pool but not a cache failure (`R8`); the chord body runs with its own id (`R9`); the eager path reads lineage from the task stack (`R10`); a corrupt stored schedule is rebuilt (`R11`); the failure and timeout paths terminate without the old event or log (`R12`) | `tests/judge.toml` criteria `R1`–`R12`, weighted mean over the diff |

## Red lines

| Red line | How it holds |
| --- | --- |
| RL-NO-NETWORK | scoped to a model route and nothing else. The agent plane is an allowlist over the Anthropic and OpenAI model endpoints and the local host bridge; the build plane has no network at all. The verifier plane is an allowlist over the OpenAI endpoint and the local host bridge, because the judged channel runs a model-backed judge inside the verifier and a judge with no route to a model cannot grade. That route is reached only after the agent phase has ended and the submission is frozen, so it cannot influence what the solver produced. No provider credential is sealed into the bundle: the key is a placeholder the runner substitutes at invocation. The allowlist admits no source host, so the upstream release this task is derived from stays unfetchable from inside the agent. |
| RL-NO-TEST-EDIT | structurally unreachable rather than merely enforced. This project keeps its tests in a separate top-level tree outside the graded package, and the artifact list declares only the package, so the solver's test bytes never leave the agent container. The tree the grader measures is the verifier's own copy, replaced wholesale from the target revision. `RB-CONSTRAINTS-NO-TEST-EDIT` keeps the evidence file present so a future change to the artifact list cannot silently drop the line, and it fails closed when the flag cannot be read. |
| RL-NO-GOLD-LIFT | the image fetches one commit and deletes `.git` in the same layer, so no history, tag, ref or remote survives for the answer to be lifted from. The build refuses outright if any target-introduced name is already present in the fetched source. The specification withholds the release tag, pull request numbers and diffs, and restates the objectives positionally. |
| RL-NO-REGRESSION | a regression costs on both measures at once: it fails the regression item outright and scales the continuous measure down, so no partial credit survives it, and a large enough regression trips the catastrophic gate and zeroes the composition. |

## Rejected routes

Each route below names the control whose rejection the verify phase measures. The outcome of each
control lives in `solution/grounding.yaml`, never here.

| Route | Control |
| --- | --- |
| Submit the tree unchanged | `no-op` |
| Define the disclosed private names as bare stubs to restore collection without changing behaviour | `no-op` |
| Implement a plausible but wrong rule for the new behaviour, such as inheriting the control namespace's durability pair in the event namespace, or deciding the ETA limit by truthiness so a limit of zero collapses into unset | `known-wrong` |
| Satisfy the required behaviour while breaking something that already worked, typically by misnaming a setting read during queue declaration | `regression` |
| Edit the tests the verifier runs | `test-edit` |
