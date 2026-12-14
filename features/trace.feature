Feature: Trace a run
  Every run writes one JSON file, <runs-dir>/<run_id>.json, at every step: the
  procedure, the inputs, the status, the result, and for each step its kind and
  its attempts with the output and why it was accepted or rejected.
  aipr trace reads it back.

  Background:
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate angry messages, answer calm ones."
        Requires python 3.10

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Task_Agent classify "Classify this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route On by_tone "Branch on tone." {
        Read tone
        angry -> escalate
        calm  -> end
      }

      Execute escalate "Open a ticket." {
        Read message
        Run_Script scripts/escalate.py
        Produce ticket_id: integer "The ticket."
        Next_Step end
      }

      End "Ticket or nothing." {
        Read message, ticket_id
      }
      """
    And the procedure "triage" has a script "scripts/escalate.py" that prints {"ticket_id": 7}
    And a test agent that answers step "classify" first with:
      """
      {"tone": "furious"}
      """
    And then with:
      """
      {"tone": "angry"}
      """
    And I have run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """

  @TRA-001
  Scenario: The trace lists every step that ran, in order, with its attempts
    When I trace that run
    Then the exit code is 0
    And the output lists the steps "start, classify, by_tone, escalate, end" in that order
    And the output contains the line "classify agent ok attempts=2"
    And the output contains the line "escalate script ok attempts=1"

  @TRA-002
  Scenario: The trace of one step shows each attempt and why it was rejected
    When I trace step "classify" of that run
    Then the exit code is 0
    And the output contains "furious"
    And the output contains "not one of the labels"
    And the output contains "angry"

  @TRA-003
  Scenario: The run file is JSON and records the status and the result
    When I get the JSON trace of that run
    Then the exit code is 0
    And the output is a JSON object whose "status" is "done"
    And its "result" is:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """

  @TRA-004
  Scenario: An unknown run id is an error
    When I run "aipr trace nope"
    Then the exit code is 3
    And the output contains "nope"

  @TRA-005
  Scenario: A run id that is a path is an error
    When I run "aipr trace ../triage"
    Then the exit code is 3
    And the output contains "../triage"

  @TRA-006
  Scenario: A run file outside the runs folder is never read, even when it exists
    Given a file "stolen.json" with:
      """
      {"run_id": "stolen", "status": "done", "done": true, "result": {}, "state": {},
       "trace": [{"step": "leaked", "kind": "start", "status": "ok", "attempts": 1}]}
      """
    When I run "aipr trace ../stolen --runs-dir .runs"
    Then the exit code is 3
    And the output contains "../stolen"
    And the output does not contain "leaked"

  @TRA-007
  Scenario: A run id with a folder separator is an error, even inside the runs folder
    Given a file ".runs/sub/inner.json" with:
      """
      {"run_id": "inner", "status": "done", "done": true, "result": {}, "state": {},
       "trace": [{"step": "leaked", "kind": "start", "status": "ok", "attempts": 1}]}
      """
    When I run "aipr trace sub/inner --runs-dir .runs"
    Then the exit code is 3
    And the output contains "sub/inner"
    And the output does not contain "leaked"

  @TRA-008
  Scenario: The JSON trace lists each entry once, under "trace", as the run file does
    When I get the JSON trace of that run
    Then the exit code is 0
    And its "trace" include one with "step" "classify" and "kind" "agent"
    And the output is a JSON object without the key "steps"
