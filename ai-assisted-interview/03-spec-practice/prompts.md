# Vague prompts

Each prompt is what the interviewer says, word for word. Assume you have the Wayfare API
(`02-backend-practical/API_DOCS.md`) and a working `WayfareClient`.

Write your questions and spec **before** opening `interviewer_answers.md`. Aim for 4 minutes each.
Start one with `../../.venv/bin/python start.py N`. 🔨 = has acceptance tests (`check.py N`); 📝 = spec-only.

---

### 1. Warm-up ⭐ 🔨
> "Write a function that gives me the top destinations."
is there a particular number -> top k destinations
1. gather a list of destinations from the json data
2. order by what top means

### 2. ⭐ 🔨
> "Can you tell me which bookings are affected if a flight gets cancelled?"

### 3. ⭐⭐ 🔨
> "Find me the cheapest flight to Lisbon next week."

### 4. ⭐⭐ 🔨
> "Add caching to the client so we stop hitting the API so much."

### 5. ⭐⭐ 🔨
> "Show a traveller their upcoming trips."

### 6. ⭐⭐⭐ 📝
> "Booking isn't safe enough. Make it safer."

### 7. ⭐⭐⭐ 🔨
> "Given a budget, suggest a trip."

### 8. ⭐⭐⭐ 📝
> "The route planner is too slow. Speed it up."

### Scheduling, intervals and grids
Pure Python, no API needed (reportedly common at Scale AI). The data is passed in as arguments.

### 9. ⭐⭐ 🔨 Intervals
> "Check a traveller's itinerary for conflicts."

### 10. ⭐⭐ 🔨 Scheduling
> "We run airport shuttles for pickups. How many shuttles do we need?"

### 11. ⭐⭐⭐ 🔨 Grid simulation
> "Simulate the baggage robots moving around the warehouse floor."

---

**Tip:** for ⭐⭐⭐ prompts, the most important question is usually "what does *X* mean here?"
(for example: safer against what? slow where? suggest optimising for what?). Get that pinned down before any
edge cases.
