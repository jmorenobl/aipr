Feature: A step whose result does not fit its Produce, or whose script fails, fails the run
  A step's Produce keys are checked on its result and added to the state. A
  missing key or a wrong type fails the step; the runtime does not fill in a
  value (AIP 0.9 runtime.md, "The state"). The types are section 6's, the same
  table for an agent's answer, a script's output and an input: float and number
  take any number but true and false, integer a whole number, boolean true or
  false, list and array a list, object an object. Only the Produce keys are
  added: any other key of the result is left out, and does not fail the step
  (aipr's decision: runtime.md refuses such a key only under "Pauses").
  For a Task_Agent that check is the first of aipr's gates, before the checks
  and the judge of aipr.toml: a rejected answer goes back to the agent with
  the reason, and after the last attempt the step fails with invalid_output,
  "rejected after <n> attempts: <reason>". An Execute is not asked again: its
  output fails the step at once with invalid_output and the same reason, or
  "<script> did not produce: <keys>".
  A non-zero exit fails the step (runtime.md, "Steps", Execute), whatever the
  script printed: script_failed (the reference runtime's name: runtime.md
  names no code for it), "<script> exited with code <n>", followed by ": " and
  the last non-empty line the script wrote to stderr when it wrote any. A
  script that exits with 0 and prints anything but one JSON object fails with
  script_failed too, "<script> did not print a JSON object". The failure in the
  run file keeps the script, its exit code and all its stderr. Nothing a
  failed step wrote is in the state, and the line of a failed script in the
  trace says attempts=1: the script ran once. The run exits with code 2.

  Background:
    Given a procedure folder "survey" with procedure.aip:
      """
      Procedure survey "Measure a text and say what was found."

      Start "The text." {
        text: string "The text."
        Next_Step measure
      }

      Task_Agent measure "Measure this text: {text}" {
        Read text
        Produce ratio: float "The share of long words."
        Produce clean: boolean "Whether it is clean."
        Produce words: list "Its words."
        Produce lines: array "Its lines."
        Produce meta: object "What else was found."
        Next_Step end
      }

      End "What was found." {
        Read ratio, clean, words, lines, meta
      }
      """
    And a procedure folder "parcel" with procedure.aip:
      """
      Procedure parcel "Weigh a parcel with a script and label it."
        Requires python 3.10

      Start "The parcel." {
        parcel: string "The parcel."
        Next_Step scale
      }

      Execute scale "Weigh the parcel." {
        Read parcel
        Run_Script scripts/scale.py
        Produce grams: float "Its weight."
        Produce fragile: boolean "Whether it is fragile."
        Next_Step label
      }

      Task_Agent label "Write the label of {parcel}: {grams} g." {
        Read parcel, grams
        Produce label: string "The label."
        Next_Step end
      }

      End "The label and what the scale said." {
        Read label, grams, fragile
      }
      """

  @OUF-001
  Scenario: An answer of the declared plain types is accepted, a whole number as a float too, and a key the step does not produce is left out
    Given a test agent that answers step "measure" with:
      """
      {"ratio": 1, "clean": true, "words": ["a", "cat"], "lines": ["a cat"], "meta": {"language": "en"}, "thoughts": "Easy."}
      """
    And I have run the procedure "survey" with inputs:
      """
      {"text": "a cat"}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "status" is "done"
    And its "state" is:
      """
      {"text": "a cat", "ratio": 1, "clean": true, "words": ["a", "cat"], "lines": ["a cat"], "meta": {"language": "en"}}
      """
    And its "result" is:
      """
      {"ratio": 1, "clean": true, "words": ["a", "cat"], "lines": ["a cat"], "meta": {"language": "en"}}
      """

  @OUF-002
  Scenario: An answer whose float is a text goes back to the agent with the reason
    Given a test agent that answers step "measure" first with:
      """
      {"ratio": "high", "clean": true, "words": ["a", "cat"], "lines": ["a cat"], "meta": {"language": "en"}}
      """
    And then with:
      """
      {"ratio": 0.4, "clean": true, "words": ["a", "cat"], "lines": ["a cat"], "meta": {"language": "en"}}
      """
    When I run the procedure "survey" with inputs:
      """
      {"text": "a cat"}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "measure"
    And the second prompt for step "measure" contains "Your previous answer was rejected: ratio: 'high' is not of type float"

  @OUF-003
  Scenario: An answer whose float is true is rejected
    Given a test agent that always answers step "measure" with:
      """
      {"ratio": true, "clean": true, "words": ["a", "cat"], "lines": ["a cat"], "meta": {"language": "en"}}
      """
    When I run the procedure "survey" with inputs and "--max-attempts 1":
      """
      {"text": "a cat"}
      """
    Then the exit code is 2
    And its "failed_step" is "measure"
    And its "code" is "invalid_output"
    And its "reason" is "rejected after 1 attempts: ratio: True is not of type float"

  @OUF-004
  Scenario: An answer whose boolean is a number is rejected
    Given a test agent that always answers step "measure" with:
      """
      {"ratio": 0.4, "clean": 1, "words": ["a", "cat"], "lines": ["a cat"], "meta": {"language": "en"}}
      """
    When I run the procedure "survey" with inputs and "--max-attempts 1":
      """
      {"text": "a cat"}
      """
    Then the exit code is 2
    And its "failed_step" is "measure"
    And its "code" is "invalid_output"
    And its "reason" is "rejected after 1 attempts: clean: 1 is not of type boolean"

  @OUF-005
  Scenario: An answer whose list is a text is rejected
    Given a test agent that always answers step "measure" with:
      """
      {"ratio": 0.4, "clean": true, "words": "a cat", "lines": ["a cat"], "meta": {"language": "en"}}
      """
    When I run the procedure "survey" with inputs and "--max-attempts 1":
      """
      {"text": "a cat"}
      """
    Then the exit code is 2
    And its "failed_step" is "measure"
    And its "code" is "invalid_output"
    And its "reason" is "rejected after 1 attempts: words: 'a cat' is not of type list"

  @OUF-006
  Scenario: An answer whose array is a text is rejected
    Given a test agent that always answers step "measure" with:
      """
      {"ratio": 0.4, "clean": true, "words": ["a", "cat"], "lines": "a cat", "meta": {"language": "en"}}
      """
    When I run the procedure "survey" with inputs and "--max-attempts 1":
      """
      {"text": "a cat"}
      """
    Then the exit code is 2
    And its "failed_step" is "measure"
    And its "code" is "invalid_output"
    And its "reason" is "rejected after 1 attempts: lines: 'a cat' is not of type array"

  @OUF-007
  Scenario: An answer whose object is a list is rejected
    Given a test agent that always answers step "measure" with:
      """
      {"ratio": 0.4, "clean": true, "words": ["a", "cat"], "lines": ["a cat"], "meta": ["en"]}
      """
    When I run the procedure "survey" with inputs and "--max-attempts 1":
      """
      {"text": "a cat"}
      """
    Then the exit code is 2
    And its "failed_step" is "measure"
    And its "code" is "invalid_output"
    And its "reason" is "rejected after 1 attempts: meta: ['en'] is not of type object"

  @OUF-008
  Scenario: An answer that keeps missing a key fails the step after the last attempt, and nothing of it is in the state
    Given a test agent that always answers step "measure" with:
      """
      {"ratio": 0.4}
      """
    And I have run the procedure "survey" with inputs and "--max-attempts 2":
      """
      {"text": "a cat"}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "status" is "failed"
    And its "failure" is:
      """
      {"code": "invalid_output", "step": "measure", "message": "rejected after 2 attempts: clean: missing from the answer"}
      """
    And its "state" is:
      """
      {"text": "a cat"}
      """
    And the test agent was called 2 times for step "measure"

  @OUF-009
  Scenario: The type check is the first gate: an answer of another type goes back to the agent without reaching the judge
    Given the procedure "survey" has aipr.toml:
      """
      [steps.measure]
      judge = "TEST_JUDGE"
      criteria = "The words are the words of the text."
      """
    And a test judge that answers:
      """
      {"pass": true, "reason": "they are"}
      """
    And a test agent that answers step "measure" first with:
      """
      {"ratio": "high", "clean": true, "words": ["a", "cat"], "lines": ["a cat"], "meta": {"language": "en"}}
      """
    And then with:
      """
      {"ratio": 0.4, "clean": true, "words": ["a", "cat"], "lines": ["a cat"], "meta": {"language": "en"}}
      """
    When I run the procedure "survey" with inputs:
      """
      {"text": "a cat"}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "measure"
    And the test judge was called 1 times
    And the second prompt for step "measure" contains "ratio: 'high' is not of type float"

  @OUF-010
  Scenario: A script whose float is a text fails the step at once, and the trace says it ran once
    Given the procedure "parcel" has a script "scripts/scale.py" that prints {"grams": "heavy", "fragile": false}
    When I run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    Then the exit code is 2
    And its "failed_step" is "scale"
    And its "code" is "invalid_output"
    And its "reason" is "grams: 'heavy' is not of type float"
    And the test agent was never called
    When I trace that run
    Then the output contains the line "scale script failed attempts=1"

  @OUF-011
  Scenario: A script whose boolean is a text fails the step
    Given the procedure "parcel" has a script "scripts/scale.py" that prints {"grams": 120, "fragile": "no"}
    When I run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    Then the exit code is 2
    And its "code" is "invalid_output"
    And its "reason" is "fragile: 'no' is not of type boolean"

  @OUF-012
  Scenario: A script that leaves out a Produce key fails the step, and the keys it did print are not in the state
    Given the procedure "parcel" has a script "scripts/scale.py" that prints {"grams": 120}
    And I have run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    When I get the JSON trace of that run
    Then its "failure" is:
      """
      {"code": "invalid_output", "step": "scale", "message": "scripts/scale.py did not produce: fragile"}
      """
    And its "state" is:
      """
      {"parcel": "P-7"}
      """
    When I trace that run
    Then the output contains the line "scale script failed attempts=1"

  @OUF-013
  Scenario: A key a script prints beyond its Produce is left out of the state
    Given the procedure "parcel" has a script "scripts/scale.py" that prints {"grams": 120, "fragile": false, "operator": "Ada"}
    And a test agent that answers step "label" with:
      """
      {"label": "P-7, 120 g"}
      """
    And I have run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "status" is "done"
    And its "state" is:
      """
      {"parcel": "P-7", "grams": 120, "fragile": false, "label": "P-7, 120 g"}
      """

  @OUF-014
  Scenario: A script that exits with a non-zero code fails the step even when it printed its keys, and the reason ends with its last line of stderr
    Given a file "parcel/scripts/scale.py" with:
      """
      import sys

      sys.stdin.read()
      print('{"grams": 120, "fragile": false}')
      print("the scale is offline", file=sys.stderr)
      sys.exit(3)
      """
    When I run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    Then the exit code is 2
    And the output is a JSON object whose "done" is false
    And its "failed_step" is "scale"
    And its "code" is "script_failed"
    And its "reason" is "scripts/scale.py exited with code 3: the scale is offline"
    And the test agent was never called
    When I get the JSON trace of that run
    Then its "failure" is:
      """
      {"code": "script_failed", "step": "scale", "message": "scripts/scale.py exited with code 3: the scale is offline", "script": "scripts/scale.py", "exit_code": 3, "stderr": "the scale is offline\n"}
      """
    And its "state" is:
      """
      {"parcel": "P-7"}
      """

  @OUF-015
  Scenario: A script that exits with a non-zero code and writes nothing to stderr fails with its exit code alone
    Given the procedure "parcel" has a script "scripts/scale.py" that exits with code 1
    When I run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    Then the exit code is 2
    And its "code" is "script_failed"
    And its "reason" is "scripts/scale.py exited with code 1"
    When I trace that run
    Then the output contains the line "scale script failed attempts=1"

  @OUF-016
  Scenario: Of several lines on stderr the reason takes the last one, and the failure keeps them all
    Given a file "parcel/scripts/scale.py" with:
      """
      import sys

      sys.stdin.read()
      print("warming up", file=sys.stderr)
      print("ValueError: no reading", file=sys.stderr)
      print("", file=sys.stderr)
      sys.exit(1)
      """
    When I run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    Then the exit code is 2
    And its "reason" is "scripts/scale.py exited with code 1: ValueError: no reading"
    When I get the JSON trace of that run
    Then the value at "failure.stderr" is "warming up\nValueError: no reading\n\n"
    And the value at "failure.exit_code" is 1

  @OUF-017
  Scenario: A script that exits with 0 and prints no JSON object fails with script_failed and exit code 0
    Given a file "parcel/scripts/scale.py" with:
      """
      import sys

      sys.stdin.read()
      print("the scale is slow today", file=sys.stderr)
      print("120 grams")
      """
    When I run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    Then the exit code is 2
    And its "code" is "script_failed"
    And its "reason" is "scripts/scale.py did not print a JSON object"
    When I get the JSON trace of that run
    Then the value at "failure.exit_code" is 0
    And the value at "failure.script" is "scripts/scale.py"

  @OUF-018
  Scenario: What a script writes to stderr does not fail a step that exits with 0
    Given a file "parcel/scripts/scale.py" with:
      """
      import sys

      sys.stdin.read()
      print("the scale is slow today", file=sys.stderr)
      print('{"grams": 120.5, "fragile": true}')
      """
    And a test agent that answers step "label" with:
      """
      {"label": "P-7, 120.5 g, fragile"}
      """
    When I run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"label": "P-7, 120.5 g, fragile", "grams": 120.5, "fragile": true}
      """

  @OUF-019
  Scenario: A script that prints NaN has printed no JSON object
    Given a file "parcel/scripts/scale.py" with:
      """
      import sys

      sys.stdin.read()
      print('{"grams": NaN, "fragile": false}')
      """
    When I run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    Then the exit code is 2
    And its "failed_step" is "scale"
    And its "code" is "script_failed"
    And its "reason" is "scripts/scale.py did not print a JSON object"
    When I get the JSON trace of that run
    Then the value at "failure.exit_code" is 0

  @OUF-020
  Scenario: An answer with Infinity is not a JSON object and goes back to the agent
    Given a test agent that answers step "measure" first with:
      """
      {"ratio": Infinity, "clean": true, "words": ["a", "cat"], "lines": ["a cat"], "meta": {"language": "en"}}
      """
    And then with:
      """
      {"ratio": 0.4, "clean": true, "words": ["a", "cat"], "lines": ["a cat"], "meta": {"language": "en"}}
      """
    When I run the procedure "survey" with inputs:
      """
      {"text": "a cat"}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "measure"
    And the second prompt for step "measure" contains "Your previous answer was rejected: the answer is not a JSON object"
