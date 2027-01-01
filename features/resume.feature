Feature: Resume a failed run
  aipr resume runs again the step a run failed at, from the state before it, and goes
  on from there (AIP 0.9, runtime.md, "The record": "the failed step runs again on a
  retry, from the state before it"). The steps before it do not run again, and the run
  keeps its id and its run file. The history is added to, never rewritten: the entry of
  the failed step stays in the trace, and "resumes" keeps, for each resume, how many
  entries the trace had, the status and the failure the run had, and the aipr.toml it had
  run with. A run that fails and is resumed ends with the result and the state of one that
  did not fail.

  Background:
    Given a procedure folder "letters" with procedure.aip:
      """
      Procedure letters "Classify a letter and answer it."

      Start "Input." {
        message: string "The letter."
        Next_Step classify
      }

      Task_Agent classify "Classify this letter: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step reply
      }

      Task_Agent reply "Answer this letter: {message}" {
        Read message, tone
        Produce reply: string "The answer."
        Next_Step end
      }

      End "The tone and the answer." {
        Read tone, reply
      }
      """
    And a test agent that answers step "classify" with:
      """
      {"tone": "calm"}
      """
    And the test agent answers step "reply" with:
      """
      {"reply": 7}
      """
    And then with:
      """
      {"reply": "It is on its way."}
      """

  @RSM-001
  Scenario: A resumed run runs the failed step again and ends, without running the steps before it
    Given I have run the procedure "letters" with inputs and "--max-attempts 1":
      """
      {"message": "Where is my order?"}
      """
    When I resume that run of "letters"
    Then the exit code is 0
    And the output is a JSON object whose "done" is true
    And its "result" is:
      """
      {"tone": {"value": "calm"}, "reply": "It is on its way."}
      """
    And the value at "run_id" is the id of that run
    And the runs folder holds 1 run files
    And the test agent was called 1 times for step "classify"
    And the test agent was called 2 times for step "reply"

  @RSM-002
  Scenario: The trace of a resumed run keeps the failed step and adds what ran after it
    Given I have run the procedure "letters" with inputs and "--max-attempts 1":
      """
      {"message": "Where is my order?"}
      """
    And I have resumed that run of "letters"
    When I trace that run
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      start start ok attempts=1
      classify agent ok attempts=1
      reply agent failed attempts=1
      reply agent ok attempts=1
      end end ok attempts=1
      """

  @RSM-003
  Scenario: The JSON trace of a resumed run says what it was resumed from
    Given I have run the procedure "letters" with inputs and "--max-attempts 1":
      """
      {"message": "Where is my order?"}
      """
    And I have resumed that run of "letters"
    When I get the JSON trace of that run
    Then the exit code is 0
    And the output is a JSON object whose "status" is "done"
    And its "state" is:
      """
      {"message": "Where is my order?", "tone": {"value": "calm"}, "reply": "It is on its way."}
      """
    And the output is a JSON object without the key "failure"
    And its "resumes" is:
      """
      [
        {
          "entries": 3,
          "status": "failed",
          "config_id": null,
          "failure": {"code": "invalid_output", "step": "reply", "message": "rejected after 1 attempts: reply: 7 is not of type string"}
        }
      ]
      """

  @RSM-004
  Scenario: The JSON trace of a run nobody resumed has no resumes
    Given I have run the procedure "letters" with inputs and "--max-attempts 1":
      """
      {"message": "Where is my order?"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the output is a JSON object whose "status" is "failed"
    And the output is a JSON object without the key "resumes"
    And the output is a JSON object without the key "position"

  @RSM-005
  Scenario: The step starts over, with all its attempts and without the reason of the rejection before
    Given a test agent that answers step "reply" first with:
      """
      {"reply": 7}
      """
    And then with:
      """
      {"reply": 8}
      """
    And then with:
      """
      {"reply": "It is on its way."}
      """
    And I have run the procedure "letters" with inputs and "--max-attempts 1":
      """
      {"message": "Where is my order?"}
      """
    When I resume, with "--max-attempts 2", that run of "letters"
    Then the exit code is 0
    And the second prompt for step "reply" contains "Answer this letter: Where is my order?"
    And that prompt does not contain "Your previous answer was rejected"
    And prompt 3 the test agent received for step "reply" contains:
      """
      Your previous answer was rejected: reply: 8 is not of type string
      """
    When I trace that run
    Then the output contains these lines, one after another:
      """
      reply agent failed attempts=1
      reply agent ok attempts=2
      """

  @RSM-006
  Scenario: A script that fails again when the run is resumed fails the run again
    Given a procedure folder "parcel" with procedure.aip:
      """
      Procedure parcel "Weigh a parcel."
        Requires python 3.10

      Start "Input." {
        parcel: string "The parcel."
        Next_Step weigh
      }

      Execute weigh "Put the parcel on the scale." {
        Read parcel
        Run_Script scripts/weigh.py
        Produce grams: integer "What it weighs."
        Next_Step end
      }

      End "The weight." {
        Read parcel, grams
      }
      """
    And a file "parcel/scripts/weigh.py" with:
      """
      import json
      import sys
      from pathlib import Path

      scale = Path("scale.txt")
      if not scale.is_file():
          sys.exit("the scale is off")
      print(json.dumps({"grams": int(scale.read_text())}))
      """
    And I have run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    When I resume that run of "parcel"
    Then the exit code is 2
    And the output is a JSON object whose "done" is false
    And its "failed_step" is "weigh"
    And its "code" is "script_failed"
    And its "reason" is "scripts/weigh.py exited with code 1: the scale is off"
    When I trace that run
    Then the output contains these lines, one after another:
      """
      start start ok attempts=1
      weigh script failed attempts=1
      weigh script failed attempts=1
      """

  @RSM-007
  Scenario: A run resumed twice ends, and says both failures it was resumed from
    Given a procedure folder "parcel" with procedure.aip:
      """
      Procedure parcel "Weigh a parcel."
        Requires python 3.10

      Start "Input." {
        parcel: string "The parcel."
        Next_Step weigh
      }

      Execute weigh "Put the parcel on the scale." {
        Read parcel
        Run_Script scripts/weigh.py
        Produce grams: integer "What it weighs."
        Next_Step end
      }

      End "The weight." {
        Read parcel, grams
      }
      """
    And a file "parcel/scripts/weigh.py" with:
      """
      import json
      import sys
      from pathlib import Path

      scale = Path("scale.txt")
      if not scale.is_file():
          sys.exit("the scale is off")
      print(json.dumps({"grams": int(scale.read_text())}))
      """
    And I have run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    And I have resumed that run of "parcel"
    And a file "scale.txt" with:
      """
      750
      """
    When I resume that run of "parcel"
    Then the exit code is 0
    And its "result" is:
      """
      {"parcel": "P-7", "grams": 750}
      """
    When I get the JSON trace of that run
    Then its "resumes" is:
      """
      [
        {
          "entries": 2,
          "status": "failed",
          "config_id": null,
          "failure": {"code": "script_failed", "step": "weigh", "message": "scripts/weigh.py exited with code 1: the scale is off", "script": "scripts/weigh.py", "exit_code": 1, "stderr": "the scale is off\n"}
        },
        {
          "entries": 3,
          "status": "failed",
          "config_id": null,
          "failure": {"code": "script_failed", "step": "weigh", "message": "scripts/weigh.py exited with code 1: the scale is off", "script": "scripts/weigh.py", "exit_code": 1, "stderr": "the scale is off\n"}
        }
      ]
      """

  @RSM-008
  Scenario: A run goes on with the aipr.toml of now, and says which one it had before
    Given the procedure "letters" has aipr.toml:
      """
      [steps.reply]
      max_attempts = 1
      """
    And I have run the procedure "letters" with inputs:
      """
      {"message": "Where is my order?"}
      """
    And the procedure "letters" has aipr.toml:
      """
      [steps.reply]
      max_attempts = 2
      """
    And I have resumed that run of "letters"
    When I get the JSON trace of that run
    Then the output is a JSON object whose "status" is "done"
    And its "config_id" is "c16dc8ab261fedac3b3d0da42fc039ed44082ad7843c1675b72cdbfa3af27169"
    And the value at "resumes.0.config_id" is "c937f458a021f201e1f96125cea1ea9242bb7eb7524bda65e74855cd5f70c1b1"

  @RSM-009
  Scenario: A run that had no decision model goes on once aipr.toml names one
    Given a procedure folder "rate" with procedure.aip:
      """
      Procedure rate "Rate a reply."

      Start "Input." {
        reply: string "The reply."
        Next_Step judge
      }

      Decide judge "Rate the reply." {
        Read reply
        Answer_Questions {
          kind: true_or_false "Is the reply kind?"
        }
        Produce rating
        Next_Step end
      }

      End "The rating." {
        Read rating
      }
      """
    And I have run the procedure "rate" with inputs:
      """
      {"reply": "It is on its way."}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"kind": {"type": "noul", "noul": 0.9}}}
      """
    And the procedure "rate" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    When I resume that run of "rate"
    Then the exit code is 0
    And the test decision model received 1 requests
    When I get the JSON trace of that run
    Then the value at "resumes.0.failure.code" is "no_decision_model"
    And the value at "result.rating.kind.value" is true

  @RSM-050
  Scenario: A run resumed with no agent command pauses at the step it stopped at
    Given I have run the procedure "letters" with inputs and "--max-attempts 1":
      """
      {"message": "Where is my order?"}
      """
    When I resume that run of "letters" without an agent
    Then the exit code is 4
    And the output is a JSON object whose "done" is false
    And the value at "pause.id" is 2
    And the value at "pause.step" is "reply"
    And the test agent was called 1 times for step "reply"
