# Spec practice: vague request → precise spec

> "Practice turning a vague request into a precise spec: ask what's in scope, probe the edge cases,
> and confirm before you build."

In the interview, the prompt will be shorter and vaguer than `TASKS.md`. Part of the grade is the
**3–5 minutes before you code**: did you find the ambiguity that changes the design, decide sensibly,
and get agreement? This folder trains exactly that, using the Wayfare API you already know.

## The loop: spec → confirm → build → check

```bash
cd ai-assisted-interview/03-spec-practice
../../.venv/bin/python start.py 3      # prints the vague prompt, creates work/p3.py
#   1. SPEC (4 min)      fill in the function's docstring: behaviour, edge cases, questions + proposed answers, plan
#   2. CONFIRM (2 min)   open interviewer_answers.md, section 3 only (or say "interview me on prompt 3")
#   3. BUILD (10-15 min) implement it under the docstring (use the model spec's function name)
../../.venv/bin/python check.py 3      # acceptance tests (starts its own fresh server)
```

The acceptance tests encode the **interviewer's answers**, not just correctness. When one fails, `check.py`
lists the question that would have revealed the requirement, for example:

```
[ FAIL ] ties broken by name A-Z
      got ['Tokyo', 'Lisbon', 'Kyoto', ...], expected ['Tokyo', 'Kyoto', 'Lisbon', ...]

Questions that would have revealed what failed. Were they in your spec?
  - What happens with ties? (propose a deterministic order)
```

For the real thing, skip step 2's peek: build from your *own* spec first, run the check, and see which
questions you missed. That's the closest simulation of an interviewer who only answers what you ask.

| File | What |
|---|---|
| `prompts.md` | 11 vague requests, worded the way an interviewer says them. 1–8 use the Wayfare API; 9–11 are pure-Python scheduling, interval and grid problems |
| `start.py` | Starts a prompt: shows it and creates `work/pN.py` with a spec docstring to fill in (never overwrites) |
| `spec_template.md` | Spec sheet for the spec-only prompts (6, 8) |
| `interviewer_answers.md` | The interviewer's hidden intent, answers and model spec. **Open only after writing your spec** |
| `check.py` | Acceptance tests for prompts 1, 2, 3, 4, 5, 7, 9, 10 and 11 (6 and 8 are spec-only) |
| `wayfare_client.py` | Given: a working client (auth, retries, pagination, `book`, `cancel`). Use it, don't rebuild it |
| `solutions/` | Reference implementations. `check.py N --solution` runs the tests on them |
| `work/` | Your files, created by `start.py` |

## The method (say these steps out loud)

**1. Restate (15 s).** "So you want X, given Y, returning Z. Is that right?" Restating surfaces
misunderstandings for free.

**2. Scope (1 min).** Find the 1–2 questions whose answers change the *design*, not just a detail:
- Inputs: what exactly comes in, and in what form (ids or names? one or many?)
- Output: what comes back (a value, a list, a dict, side effects?)
- In or out: what am I deliberately *not* doing in v1?

**3. Edge cases (1–2 min).** Run the checklist below. Don't ask about all of them. Pick the ones that matter,
and **state the rest as assumptions**.

**4. Propose, don't just ask (throughout).** Weak: "What should happen if the list is empty?"
Strong: "If the list is empty I'll return an empty result rather than raise. OK?"
The interviewer wants to see judgement, not a questionnaire.

**5. Confirm (30 s).** Read back a short spec (a docstring is ideal), then: "Does that match? I'll start with ___."

### Edge-case checklist

| Area | Ask yourself |
|---|---|
| **Inputs** | empty / None / zero / negative? duplicates? unknown ids? case and whitespace? units, currency, timezone, date format? |
| **Data** | missing fields? no results? ties (and is the order deterministic)? pagination? stale data (seats change)? |
| **Failures** | 4xx vs 5xx? timeouts? rate limits? **partial failure** halfway through a multi-step job? |
| **Scale** | how many items? how many API calls does my design make? latency? cost (LLM calls)? |
| **Output** | exact shape? sorted how? what goes in an error message? |

### Phrases that work

- "Before I start, can I check a couple of things that change how I'd build this?"
- "For v1 I'd leave out ___ and mention it as a follow-up. Is that OK?"
- "I'll assume ___ unless you'd rather ___."
- "So to confirm: input ___, output ___, errors ___, out of scope ___. I'll start with ___."

### Red flags interviewers note

- Starting to code within 30 seconds of a vague prompt.
- Asking 12 questions. That's analysis paralysis: pick 3–4 and assume the rest out loud.
- Asking without proposing ("what should I do?") instead of recommending.
- Not writing the spec down, then building something different from what was agreed.
- Spending 10 minutes on spec for a 15-minute task. Keep it to about 20% of the time.

## How to practise

**Solo (5 min per prompt).** Set a 4-minute timer. Write your questions and a mini spec in the template.
Then open `interviewer_answers.md` for that prompt only and grade yourself with the rubric below.

**With me as the interviewer.** Say "interview me on prompt 3". I'll give the vague prompt and answer
**only** what you ask, the way an interviewer would (sometimes "your call"). Then I'll grade your questions
and spec against the rubric.

**Then build it.** Prompts 1, 2, 3, 4, 5 and 7 have acceptance tests (`check.py N`). Building from your own
spec is the real test, because any gaps in the spec show up as questions you have to stop and answer mid-code.
To try your code by hand, run the Wayfare server (`../../.venv/bin/python ../02-backend-practical/server.py`)
and use the `__main__` block in your work file.

**Suggested order:** 1 → 2 → 3 → 5 → 4 → 7. Do 6 and 8 as spec-only once you're comfortable.

**Scheduling, intervals and grids (9–11):** do these early if your interview leans that way. They're
pure Python, so the spec also has to pin down the *input format*, and the tie-breaking and ordering rules
are where the hidden requirements live.

### Self-grading rubric (score 0–2 each, out of 10)

| | 0 | 1 | 2 |
|---|---|---|---|
| **Key ambiguity** | missed it | found it late or vaguely | found it first and explained why it matters |
| **Scope** | no in/out stated | some boundaries | explicit v1 scope, with follow-ups named |
| **Edge cases** | none, or 10+ unprioritised | a few generic ones | the 3–4 that matter for *this* problem |
| **Proposals** | only questions | some defaults | every question comes with a recommendation |
| **Written spec** | none | partial | inputs, output, errors and assumptions, readable in 30 s |
