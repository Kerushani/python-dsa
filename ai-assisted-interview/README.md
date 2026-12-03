New Debugging Style + Backend Practical Type Questions :0 wow so fun

Mock rounds built around the "Trip Planner" prep doc. Both rounds: **no AI** (web search OK in backend).

| Folder | Round | Time |
|---|---|---|
| `01-debugging-trip-planner/` | Debugging practical: multi-file repo, failing tests, 12 bugs in 3 parts + bonus | 60 min |
| `02a-backend-warmup/` | Backend warm-up: the practical's skills in 8 small levels, with an instant checker (`check.py`). Do it first | untimed, then 45 min |
| `02-backend-practical/` | Backend practical: read API docs, build a client against a mock server | 60 min |
| `03-spec-practice/` | Vague request → precise spec: 8 interviewer-style prompts, a template, hidden interviewer answers, and a rubric | 5 min each |
| `_answer_key/` | Hints + answers for debugging (backend answer is `02-backend-practical/solution/`) | after |
| `setup_check.py` | The ipify snippet from the prep doc. Make sure it runs on the machine you'll interview on | - |

All commands assume you're in this folder and use the repo venv (Python 3.9, `requests` installed):

```bash
../.venv/bin/python setup_check.py
```

## What candidates report (so you know what's realistic)

- **Debugging:** small multi-file Python repo, 3 test cases/parts, about 7–8 bugs total. Reported bugs: a headcount > 0
  check, sort order on a class field, using the wrong id (course id vs id), and **deep vs shallow copy**.
  Several people ran out of time on part 3. One report: a model call that never returned (traced with prints).
- **Backend:** functions that call a model API, format the response, and **validate** it; also auth, session
  handling, and HTTP calls against docs you haven't seen. 45–60 min, and they want a lot of correct, clean code.
- One candidate was allowed AI in the backend round, leaned on it, and was rejected. Your doc says **no AI** in
  both rounds, so practise without it.

## Round 1: Debugging (60 min timer)

```bash
cd 01-debugging-trip-planner
../../.venv/bin/python -m unittest discover tests -v          # all
../../.venv/bin/python -m unittest tests.test_part1_itinerary  # one part
```

Rules for yourself: don't edit tests, don't open `_answer_key/`. Part 4 hangs on purpose (the tests time
out after 3s). Debug it like a hung model call.

**Method (do it every time):**
1. Run one part. Read the **assertion diff** first. It tells you the symptom.
2. Read only the code that test calls. Read the docstring: it's the spec, and the code disagrees with it.
3. State a hypothesis *out loud* before changing anything. Confirm it with a `print` or a REPL check.
4. Make the smallest fix, rerun that part, then rerun **everything** (fixes can break other tests).
5. Narrate: symptom → cause → fix → other places affected.

Bug patterns to scan for when you're stuck: `<` vs `<=`, wrong field/ID, string vs number comparisons,
`pop()` vs `pop(0)`, mutable defaults, shallow copy, float money, loop counters that never change,
`find` vs `rfind`, `sorted(..., reverse=...)`, `return` inside a loop.

Reset to the broken state for a second attempt: `git checkout -- 01-debugging-trip-planner/trip_planner`
(after you've committed this folder once).

## Round 2: Backend practical (60 min timer)

```bash
cd 02-backend-practical
../../.venv/bin/python server.py --token-ttl 15   # terminal 1, leave running
../../.venv/bin/python starter.py                 # terminal 2
```

Read `TASKS.md`, then `API_DOCS.md`. Don't open `server.py` or `solution/`. Restart the server to reset state.

**Spend the first 5 minutes on this**:
- Skim the whole doc: auth, errors, pagination, rate limits, idempotency. Then hit one endpoint by hand
  (`curl` or a 3-line script) to see a real response before writing abstractions.
- Put all HTTP in **one** `request()` method: base URL, auth header, timeout, error parsing, retries.
  Everything else calls it.

**What "production quality" means here**: `timeout=` on every call, a custom exception that carries status and code,
retry only what's retryable (429/5xx, never 400/404/409/422), honour `Retry-After`, exponential backoff with a cap,
idempotency keys on writes, no bare `except:`, `logging` instead of stray prints, and small functions with clear names.

## Coaching: how we'll use this

1. **Debugging run:** do a timed attempt. Then tell me (in chat) what you fixed and why, in the
   symptom → cause → fix form. I'll grade the explanation like an interviewer and ask follow-ups.
2. **Backend run:** do a timed attempt. Then ask me to review `starter.py`. I'll review it as a
   Scale interviewer would (correctness, resilience, structure) and run it against the server.
3. **Mock follow-ups:** ask me to "be the interviewer" for the follow-up questions at the bottom of `TASKS.md`.
4. **Second round:** ask me for a fresh buggy repo or a new API in a different domain, so you aren't just
   remembering this one.
