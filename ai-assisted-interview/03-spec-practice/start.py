"""Start a prompt:  ../../.venv/bin/python start.py 3

Prints the vague prompt and creates your work file (never overwrites it):
    work/p3.py   your spec (as the function's docstring) + your implementation
Spec-only prompts (6, 8) get work/p6_spec.md instead.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
BUILDABLE = {1, 2, 3, 4, 5, 7, 9, 10, 11}
PURE = {9, 10, 11}  # no API: plain Python with the data passed in

CODE_TEMPLATE = '''"""Prompt {n}: "{prompt}"

Steps:
  1. SPEC (4 min): fill in the docstring below BEFORE writing code. Name the function and its arguments too.
  2. CONFIRM: compare with interviewer_answers.md section {n} (or have Claude interview you), then adjust.
     check.py calls the function name from the model spec there, so rename yours if it differs.
  3. BUILD (10-15 min): implement it, following your Plan.
  4. CHECK:  ../../.venv/bin/python check.py {n}
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wayfare_client import WayfareClient, WayfareError  # noqa: E402,F401  (given, already works)


def your_function_name(client):
    """
    What it does:

    Inputs:

    Returns:

    Raises:

    Edge cases (and what I do for each):
      -
      -
      -

    Questions I asked / assumptions I'm making (each with my proposed answer):
      -
      -

    Out of scope (v1):

    API calls this makes:

    Plan:
      1.
      2.
      3.
    """
    raise NotImplementedError


if __name__ == "__main__":
    client = WayfareClient()   # needs the server: ../../.venv/bin/python ../02-backend-practical/server.py
    # try your function by hand here
'''


PURE_TEMPLATE = '''"""Prompt {n}: "{prompt}"

Pure Python: no API, no server. Decide what the input data looks like as part of your spec.

Steps:
  1. SPEC (4 min): fill in the docstring below BEFORE writing code. Name the function and its arguments too.
  2. CONFIRM: compare with interviewer_answers.md section {n} (or have Claude interview you), then adjust.
     check.py calls the function name from the model spec there, so rename yours if it differs.
  3. BUILD (15 min): implement it, following your Plan.
  4. CHECK:  ../../.venv/bin/python check.py {n}
"""


def your_function_name():
    """
    What it does:

    Inputs (exact shape and format of each):

    Returns (exact shape):

    Raises:

    Edge cases (and what I do for each):
      -
      -
      -

    Questions I asked / assumptions I'm making (each with my proposed answer):
      -
      -

    Out of scope (v1):

    Complexity (time / space):

    Plan:
      1.
      2.
      3.
    """
    raise NotImplementedError


if __name__ == "__main__":
    # try your function by hand here with a small example
    pass
'''


def prompt_text(n):
    text = (HERE / "prompts.md").read_text()
    m = re.search(rf"### {n}\..*?\n> (.+?)\n", text, re.S)
    return m[1].strip().strip('"') if m else "(see prompts.md)"


def main():
    if len(sys.argv) != 2 or not sys.argv[1].isdigit() or not 1 <= int(sys.argv[1]) <= 11:
        sys.exit("usage: start.py <prompt number 1-11>")
    n = int(sys.argv[1])
    prompt = prompt_text(n)
    work = HERE / "work"
    work.mkdir(exist_ok=True)

    if n in BUILDABLE:
        path = work / f"p{n}.py"
        if not path.exists():
            path.write_text((PURE_TEMPLATE if n in PURE else CODE_TEMPLATE).format(n=n, prompt=prompt))
    else:
        path = work / f"p{n}_spec.md"
        if not path.exists():
            path.write_text((HERE / "spec_template.md").read_text().replace("Prompt #__: ________________",
                                                                             f"Prompt #{n}: {prompt}"))

    print(f'\nThe interviewer says:\n\n    "{prompt}"\n')
    print(f"Your file:  {path.relative_to(HERE)}\n")
    print("Steps:")
    if n in BUILDABLE:
        print("  1. SPEC (4 min): fill in the docstring (behaviour, edge cases, questions, plan) before any code.")
        print(f"  2. CONFIRM: compare with interviewer_answers.md section {n}, or say 'interview me on prompt {n}'.")
        print("  3. BUILD (10-15 min): implement it under the docstring.")
        print(f"  4. CHECK: ../../.venv/bin/python check.py {n}   (no setup needed)")
    else:
        print("  1. SPEC: fill in the spec file. This prompt is spec-only: grade it with the rubric in README.md.")
    print()


if __name__ == "__main__":
    main()
