Feature: The answers to a pause
  Answers are as strict as inputs (AIP 0.9, runtime.md, "Pauses"): a key missing, a key or a task
  that was not asked for, a task left out, a value of another type or outside the labels, or a
  field beside the value, and they are refused whole, each fault named. Nothing is applied and
  the pause stands, so it can be answered again. The checks and the judge of the step run on
  them too, whoever answers: a gate is never skipped. The answers name their pause, so a late
  answer never counts for the pause after it. A refusal exits with code 3.

  Background:
    Given a procedure folder "refund" with procedure.aip:
      """
      Procedure refund "Refund a customer."

      Start "Input." {
        amount: integer "The amount."
        Next_Step approve
      }

      Task_Agent approve "Approve a refund of {amount}?" {
        Read amount
        Produce approved: choice [yes, no] "Whether the refund goes ahead."
        Produce reason: string "Why."
        Next_Step end
      }

      End "The output." {
        Read approved, reason
      }
      """
    And the procedure "refund" has aipr.toml:
      """
      [steps.approve]
      pause = true
      """

  @PAN-001
  Scenario: Every fault is named, nothing is applied and the pause can be answered again
    Given I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "maybe", "comment": "Hm."}
      """
    Then the exit code is 3
    And the output contains these lines, one after another:
      """
      the answers to pause 1 were refused:
      task 0: approved: 'maybe' is not one of the labels ['yes', 'no']
      task 0: reason: missing from the answer
      task 0: comment: not a key of this answer
      """
    And the refused resume left the run file of that run as it was, with status "paused"
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "no", "reason": "Too late."}
      """
    Then the exit code is 0

  @PAN-002
  Scenario: An answer object has only its value
    Given I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": {"value": "yes", "confidence": 0.9}, "reason": 7}
      """
    Then the exit code is 3
    And the output contains these lines, one after another:
      """
      the answers to pause 1 were refused:
      task 0: approved: unexpected field 'confidence'
      task 0: reason: 7 is not of type string
      """
    And the refused resume left the run file of that run as it was, with status "paused"

  @PAN-003
  Scenario: The one task may be answered by its index, and a task that does not exist is refused
    Given I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    When I answer pause 1 of that run of "refund" with:
      """
      {"1": {"approved": "yes", "reason": "Fine."}}
      """
    Then the exit code is 3
    And the output contains these lines, one after another:
      """
      the answers to pause 1 were refused:
      task 0: no answer
      task 1: there is no such task
      """
    When I answer pause 1 of that run of "refund" with:
      """
      {"0": {"approved": {"value": "yes"}, "reason": "Fine."}}
      """
    Then the exit code is 0
    And the value at "result.approved.value" is "yes"

  @PAN-004
  Scenario: A check of the step refuses an answer from outside
    Given the procedure "refund" has aipr.toml:
      """
      [steps.approve]
      pause = true
      checks = ["scripts/limit.py"]
      """
    And a file "refund/scripts/limit.py" with:
      """
      import json
      import sys

      given = json.load(sys.stdin)
      if given["state"]["amount"] > 100 and given["output"]["approved"]["value"] == "yes":
          print("nobody approves more than 100")
          sys.exit(1)
      """
    And I have run the procedure "refund" with inputs:
      """
      {"amount": 400}
      """
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "yes", "reason": "Fine."}
      """
    Then the exit code is 3
    And the output contains the line "task 0: nobody approves more than 100"
    And the refused resume left the run file of that run as it was, with status "paused"
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "no", "reason": "Too much."}
      """
    Then the exit code is 0

  @PAN-005
  Scenario: The judge of the step judges an answer from outside, once the rest has passed
    Given the procedure "refund" has aipr.toml:
      """
      [steps.approve]
      pause = true
      max_attempts = 1
      judge = "TEST_JUDGE"
      criteria = "The reason is polite."
      """
    And a test judge that answers first:
      """
      {"pass": false, "reason": "that is rude"}
      """
    And then answers:
      """
      {"pass": true, "reason": "ok"}
      """
    And I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "no"}
      """
    Then the exit code is 3
    And the test judge was called 0 times
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "no", "reason": "Go away."}
      """
    Then the exit code is 3
    And the output contains the line "task 0: that is rude"
    And the refused resume left the run file of that run as it was, with status "paused"
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "no", "reason": "Sorry, it is too late."}
      """
    Then the exit code is 0
    And the test judge was called 2 times

  @PAN-006
  Scenario: A judge that does not run rejects nothing, and the pause stands
    Given the procedure "refund" has aipr.toml:
      """
      [steps.approve]
      pause = true
      judge = "no-such-judge-command-xyz"
      criteria = "The reason is polite."
      """
    And I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "yes", "reason": "Fine."}
      """
    Then the exit code is 3
    And the output starts with "the judge command did not run"
    And the refused resume left the run file of that run as it was, with status "paused"

  @PAN-007
  Scenario: A late answer to a pause that is over does not count for the next one
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Improve a text until it is good."

      Start "Input." {
        text: string "A text."
        Next_Step rounds
      }

      Loop rounds Until good, At_Most 3, Else_Exit {
        Task_Agent review "Is this good: {text}" {
          Read text
          Produce good: true_or_false "Whether it is good."
          Continue
        }

        Next_Step end
      }

      End "The output." {
        Read text
      }
      """
    And I have run the procedure "polish" without an agent, with inputs:
      """
      {"text": "Hello."}
      """
    And I have answered pause 1 of that run of "polish", without an agent, with:
      """
      {"good": false}
      """
    When I answer pause 1 of that run of "polish", without an agent, with:
      """
      {"good": true}
      """
    Then the exit code is 3
    And the output contains "is at pause 2, not 1"
    And the refused resume left the run file of that run as it was, with status "paused"

  @PAN-008
  Scenario: The agent never answers a pause: resuming a paused run without answers is refused
    Given I have run the procedure "refund" without an agent, with inputs:
      """
      {"amount": 40}
      """
    And the procedure "refund" has aipr.toml:
      """
      [steps.approve]
      max_attempts = 2
      """
    When I resume that run of "refund"
    Then the exit code is 3
    And the output contains "is paused at approve: give its answers, or cancel it"
    And the refused resume left the run file of that run as it was, with status "paused"
    And the test agent was never called

  @PAN-009
  Scenario: A run that is not paused takes no answers
    Given I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    And I have answered pause 1 of that run of "refund" with:
      """
      {"approved": "yes", "reason": "Fine."}
      """
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "no", "reason": "Wait."}
      """
    Then the exit code is 3
    And the output contains "is done: only a paused run takes answers"
    And the refused resume left the run file of that run as it was, with status "done"

  @PAN-010
  Scenario: Answers that do not name their pause are refused
    Given I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    When I resume, with "--answers {}", that run of "refund"
    Then the exit code is 3
    And the output contains "--answers and --pause go together"
    And the refused resume left the run file of that run as it was, with status "paused"

  @PAN-011
  Scenario: A procedure that changed while the run waited is refused and the pause stands
    Given I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    And a file "refund/assets/notes.txt" with:
      """
      New notes.
      """
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "yes", "reason": "Fine."}
      """
    Then the exit code is 3
    And the output contains "ran another bundle: load the version it ran"
    And the refused resume left the run file of that run as it was, with status "paused"

  @PAN-012
  Scenario: The answers go through the gates of the aipr.toml of now
    Given a file "refund/scripts/closed.py" with:
      """
      print("refunds are closed")
      raise SystemExit(1)
      """
    And I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    And the procedure "refund" has aipr.toml:
      """
      [steps.approve]
      pause = true
      checks = ["scripts/closed.py"]
      """
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "yes", "reason": "Fine."}
      """
    Then the exit code is 3
    And the output contains the line "task 0: refunds are closed"
    And the refused resume left the run file of that run as it was, with status "paused"

  @PAN-013
  Scenario: A cancelled pause takes no answers, and resuming the run asks again
    Given I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    When I cancel that run
    Then the exit code is 0
    And the output is a JSON object whose "cancelled" is true
    And the value at "run_id" is the id of that run
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "yes", "reason": "Fine."}
      """
    Then the exit code is 3
    And the output contains "is cancelled: only a paused run takes answers"
    When I resume that run of "refund"
    Then the exit code is 4
    And the value at "pause.id" is 2
    And the value at "pause.tasks.0.prompt" is "Approve a refund of 40?"

  @PAN-014
  Scenario: Only a paused run can be cancelled from outside
    Given I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    And I have answered pause 1 of that run of "refund" with:
      """
      {"approved": "yes", "reason": "Fine."}
      """
    When I cancel that run
    Then the exit code is 3
    And the output contains "is done: only a paused run can be cancelled"
