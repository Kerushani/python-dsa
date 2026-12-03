"""Prompt 1: "Write a function that gives me the top destinations."

Steps:
  1. SPEC (4 min): fill in the docstring below BEFORE writing code. Name the function and its arguments too.
  2. CONFIRM: compare with interviewer_answers.md section 1 (or have Claude interview you), then adjust.
     check.py calls the function name from the model spec there, so rename yours if it differs.
  3. BUILD (10-15 min): implement it, following your Plan.
  4. CHECK:  ../../.venv/bin/python check.py 1
"""
import sys
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wayfare_client import WayfareClient, WayfareError  # noqa: E402,F401  (given, already works)

def top_k_destinations(client, n = 5):
    """
    What it does: returns the top destinations
        what does top mean: each destination has rating -> highest rating

    Inputs:
        just client
        TODO: fetch GET /v1/destinations
    Returns:
        top k rated destinations
        [dest_ids...]
    Raises:
      if malformed request, 
    Edge cases (and what I do for each):
      - what if there is no destinations -> return empty list
      - what if there are destinations that have the same rating and just make the cut for top k destionations ; what is the tiebreaker
      - 

    Questions I asked / assumptions I'm making (each with my proposed answer):
      -
      -

    Out of scope (v1):
        sort for v1, if the incoming data was very large, i would use a heap to make the time complexity O(nlogk)
    API calls this makes:
      GET /v1/destinations

    Plan: 
      1. get data from endpoint
      2. collect (dest_id, rating) into list
      3. sort + slice for k amount

      2b. min heap -> add up until k values
        once you reached max -> compare the incoming rating with the min rating in the heap
          incoming > min_heap[0] -> pop() and append incoming
          might not be needed because we have a tie breaker situation
    """
    destinations = client.list_destinations()
    dest_ratings = []
    for destination in destinations:
        dest_ratings.append((destination["id"], destination["rating"]))
    dest_ratings.sort(key=lambda item:(-item[1], item[0]))
    result = []
    for id, _ in dest_ratings[:n]:
        result.append(id)
    return result


if __name__ == "__main__":
    client = WayfareClient()   # needs the server: ../../.venv/bin/python ../02-backend-practical/server.py
    print(top_k_destinations(client))
