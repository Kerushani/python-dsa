# Debugging answer key (spoilers)

Read the hints one at a time. Only go to the answers after you've finished the timed attempt.

## Hints (one per bug)

<details><summary>Part 1, 3 bugs</summary>

1. `activities_for_trip`: which field holds the trip?
2. `build_itinerary`: what *type* is `a.start`? How does `"10:00"` compare to `"9:00"`?
3. `find_conflicts`: re-read the docstring about back-to-back activities.
</details>

<details><summary>Part 2, 4 bugs</summary>

4. What does `book(..., party_size=0)` do?
5. The capacity check asks "is it full *now*?" but should ask something else.
6. and 7. `cancel`: "in the order they joined". Which end of the list is the front of the line? (Both the peek and the pop.)
</details>

<details><summary>Part 3, 3 bugs</summary>

8. `Trip.__init__`: a classic Python default-argument trap.
9. `split_cost`: does `33.33 * 3 == 100`? The docstring tells you what to do with leftover cents.
10. `clone_trip`: what does `copy.copy` copy, and what does it share?
</details>

<details><summary>Part 4 (bonus), 2 bugs that combine into a hang</summary>

11. `suggest_activities`: what makes the `while` loop end?
12. `extract_json`: which `}` do you want, the first one or the last one?
</details>

## Answers

| # | File | Bug | Fix | Why |
|---|------|-----|-----|-----|
| 1 | itinerary.py | `a.id == trip_id` | `a.trip_id == trip_id` | Compares the activity's own id to a trip id (wrong-ID bug, like reported "course id vs id") |
| 2 | itinerary.py | `key=lambda a: a.start` | `key=lambda a: a.start_minutes` | Strings sort lexicographically, so `"10:00" < "8:30"` |
| 3 | itinerary.py | `<=` | `<` | Back-to-back activities (`end == start`) were flagged as conflicts |
| 4 | bookings.py | `party_size < 0` | `party_size <= 0` | A zero-person booking was allowed (headcount > 0 check) |
| 5 | bookings.py | `seats_taken > capacity` | `seats_taken + party_size > capacity` | Checked whether it was already overfull, not whether this party fits, so it overbooked |
| 6 | bookings.py | `waitlist[-1]` | `waitlist[0]` | Peeked at the back of the line |
| 7 | bookings.py | `waitlist.pop()` | `waitlist.pop(0)` (or a `deque` with `popleft()`) | LIFO instead of FIFO |
| 8 | models.py | `travelers=[]` default | `travelers=None`, then `travelers if travelers is not None else []` | The default list is created once and shared by every `Trip` |
| 9 | budget.py | `round(total/n, 2)` for everyone | `base, extra = divmod(round(total*100), n)`; the first `extra` people get `base+1` cents | 33.33 × 3 = 99.99, so a cent is lost |
| 10 | templates.py | `copy.copy` | `copy.deepcopy` | A shallow copy shares the `activities` and `travelers` lists *and* the `Activity` objects, so setting `trip_id` on the clone also changed the template |
| 11 | assistant.py | `attempt` never incremented | `attempt += 1` in the `except` | The loop never ends, so the call hangs |
| 12 | assistant.py | `raw.find("}")` | `raw.rfind("}")` | Nested objects (`"tags": {...}`) cut the JSON short, so it always fails and (with #11) retries forever |

Red herrings that are actually correct: `free_time_minutes`, `to_usd`, `trip_cost_usd`, `_cache_key`.

## Say it out loud (what the interviewer wants to hear)

For each bug: **symptom → where → why → fix → anything else affected.**

> "test_never_overbooks fails: cal got BOOKED when there were 0 seats. In `book`, the check is
> `seats_taken > capacity`. That asks whether we're already over, not whether *this party* fits. With 4/4 taken,
> 4 > 4 is False, so it books. The fix is `seats_taken + party_size > capacity`, which also covers the
> 3 + 2 case in the next test."

Also mention the fixes you'd make but weren't asked for, e.g. "`waitlist.pop(0)` is O(n). In production I'd
use a `deque`."
