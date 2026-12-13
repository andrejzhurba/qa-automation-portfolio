# Test plan

The risks that drove scenario selection: a lost call, broken queue order, double assignment of an agent, state corruption caused by a repeated request, and UI divergence from the API/SQL.

| Scenario | Expected result | Coverage |
| --- | --- | --- |
| No available agents | The call waits with no assigned agent | API |
| Agent added while a call is waiting | The oldest call becomes ringing | API |
| Regular lifecycle | ringing → active → ended; the agent is available again | API + SQL + UI |
| Two waiting calls | After the agent is released, the earlier call is assigned | API |
| Cancelling a waiting call | It is not routed to an agent; the current call is unaffected | API |
| Repeated end of the old call | The new call stays on the busy agent | API |
| Repeated incoming request with the same key | One call ID and one record | API |
| Different caller with the previous key | 409, no new records created | API |
| Two concurrent requests and one agent | One ringing, one queued; in SQL at most one live call per agent | API + SQL |
| Two available agents | Sequential round-robin distribution | API |
| Invalid caller / JSON / Content-Type / body size | 400 / 415 / 413 with no call created | API |
| Answering a queued or ended call | 409 with no state change | API |
| Repeated answer on active | The active state is preserved | API |
| Unknown call / duplicate agent | 404 / 409 | API |

The concurrency test checks the outcome of two parallel HTTP requests in a single run. This is not a load test and not proof that all possible races are absent. The service additionally has a SQLite transaction and a unique index for live agent calls.

Out of scope for this example: real SIP/CSTA, audio, devices, authorization, multiple service processes, sustained load, and disaster recovery. No public product or employer network is tested.
