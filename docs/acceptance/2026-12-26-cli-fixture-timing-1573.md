---
owner: lead
status: historical
kind: measurement
date: '2026-12-26'
scope: 'Offline CLI fixture startup, request wait and cut controls (#1573)'
---

# Where the CLI fixture stopped

## At a glance

The failed cut case in #1565 stopped before MCP connection. A delayed fixture reproduced
the same event sequence. In the signal test, the CLI and its MCP child could both exit
while the test waited indefinitely for the first broker request. The listening test
server kept the process alive. These results locate two fixture hazards. They leave
the original machine slowdown and the identity of the #1576 hung case open.

## Retained controls

- On `181c08f9` the held-back case took 4.93 s. Host events in the local check
  log `20261226T155720Z-q88mhdbi` showed start at 2.82 ms, abort with
  `mcp-connection-closed` at 3007.74 and settlement at 3519.51. No connection,
  request or cut was recorded. The isolated case passed in 1.29 s.
- In `20261226T160116Z-vsjpisbo` the case passed but 25 of 574 adapter cases failed.
  The adapter, rehearsal and spend expiry passed in the sequential comparison.
  [#1575](https://github.com/CVX-Hull/enactive/issues/1575) covers retrieval separately.
- In `20261226T162322Z-9exxtcxn` the adapter reached its 360 s watchdog after
  3,375 other Python passes. A remaining CLI file and incomplete suite output
  cannot identify a test. The adapter passed alone in 81.43 s.

## Same case at three levels of parallelism

On `2eff5f7a`, the host, CLI test, lifecycle double and adapter were unchanged from
the first failure. One sample per condition, Node 26.13.1 on 16 logical CPUs. No
competing build, CI or browser suite. A temporary test-only probe sampled host
event times from the CLI output at child exit, checked the fixture PID and timed
entry to the cleanup hook. The first probe used an out-of-scope callback in the
signal tests. Its failed run is retained locally and excluded. The corrected runs
used these commands from the project root.

```sh
export ENACTIVE_TEST_PYTHON="$PWD/.venv/bin/python"
node --test --test-name-pattern='held-back cut' tools/player_host/test/cli.test.mjs
.venv/bin/python -m pytest -q tests/test_player_host_adapter.py
.venv/bin/python -m pytest -q -n 8 --dist worksteal --max-worker-restart=0 --durations=20 tests --ignore=tests/test_live_path_dress_rehearsal.py
```

The last command uses the profile's parallel Python scheduling with the browser
rehearsal excluded for measurement. The protected profile runs separately.
Load is the one-minute average at CLI exit. Times in ms use the host clock
through settlement and elapsed time from fixture setup for exit and hook entry.

| Condition | Load | Start | Connected | First request | Held back | Settled | CLI exit | Hook |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Alone | 7.83 | 0.86 | 312.19 | 320.90 | 339.98 | 456.21 | 668.67 | 669.92 |
| Adapter, parallel Node files | 7.87 | 1.03 | 351.29 | 360.54 | 379.53 | 490.04 | 741.89 | 742.64 |
| Parallel pytest and Node | 15.10 | 1.11 | 356.78 | 367.03 | 390.61 | 711.43 | 973.18 | 974.70 |

All three passed with exit 0. The parallel Python run passed 3,385 cases with
7 skips and 397 subtests. This comparison did not reproduce the historical failure.

## Delayed startup and cleanup

Repeating the Node command with the lifecycle fixture's delay argument
set to 4 seconds delayed MCP import after PID publication. The 3 s startup
setting produced start, abort and settlement at 1.07, 3005.11 and 3508.92 ms.
The CLI exited 1 at 3722.92 ms and entered cleanup at 3723.76 (load 7.45).
With the pattern `CLI SIGINT exits` the wait began at 5.37 ms. Host start,
abort and settlement were at 1.00, 3004.94 and 3508.93 ms. Exit 1 at
3749.69 ms (load 7.01) left the test waiting. The probe stopped the group
at 10.005 s without a request or cleanup hook. In all five samples the CLI
exited without a signal and the MCP PID was already gone (`ESRCH`).

The host registers the close handler before connecting and emits
`mcp-connected` only after connect resolves. Closure alone cannot prove a
timeout. The delayed double demonstrates one sufficient cause and the
signal test reproduces a wait *after* child exit. Neither establishes a
dropped healthy live connection.

The ordinary run fixture now uses the scenario fixture's 5 s startup allowance.
The same 4 s delay reached the held-back assertions in 4.69 s. With a 6 s
delay the SIGINT case failed before connection with zero requests in 5.71 s.
The test races the first request against CLI completion. Cut cases report
connection and request progress separately. One bounded negative subprocess
(about 1.7 s here) exercises early failure and PID cleanup to catch a hanging
suite under R-REGRESSION. No retry, production deadline or watchdog change.
