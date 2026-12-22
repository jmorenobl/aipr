Feature: Cancel a run
  aipr asks whether the run has to stop at least before each step and before each new
  attempt of an agent step. A cancelled run did not fail: its status is "cancelled", it
  has no failure and no code, and its run file keeps what ran. A step cancelled between
  two attempts is in the trace as "cancelled", with the attempts it made.

  Background:
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And a library agent that gives these answers:
      | step   | answer                                         |
      | triage | {"billing": true, "tone": "calm"}              |
      | reply  | {"reply": "The duplicate charge is refunded."} |

  @CAN-001
  Scenario: A run cancelled during a step ends after it, without starting the next one
    Given the run is cancelled while step "triage" runs
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "cancelled" and run id "case-1"
    And the library result has no failure
    And the run file of "case-1" has status "cancelled"
    And the steps in the run file of "case-1" are "start, triage"
    And the run file of "case-1" has no "failure"

  @CAN-002
  Scenario: A run cancelled before it starts runs no step and still leaves its run file
    Given the run is cancelled from the start
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "cancelled" and run id "case-1"
    And the library result has no failure
    And the run file of "case-1" has status "cancelled"
    And the run file of "case-1" has no steps
    And the observer got these events, in order:
      | event        | step | detail    |
      | run_finished |      | cancelled |
    And the library agent was not called

  @CAN-003
  Scenario: Bad inputs are refused even when the run is already cancelled
    Given the run is cancelled from the start
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {}
      """
    Then the library raises UsageError containing "missing input: message"
    And the library store holds no run

  @CAN-004
  Scenario: A cancelled step makes no new attempt and keeps the ones it made
    Given a library agent that gives these answers:
      | step   | answer                               |
      | triage | {"billing": true, "tone": "furious"} |
      | triage | {"billing": true, "tone": "calm"}    |
    And the run is cancelled while step "triage" runs
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "cancelled" and run id "case-1"
    And the library result has no failure
    And the run file of "case-1" has status "cancelled"
    And the steps in the run file of "case-1" are "start, triage"
    And step "triage" in the run file of "case-1" has status "cancelled" and 1 attempt
    And the observer got these events, in order:
      | event            | step   | detail    |
      | step_started     | start  | start     |
      | step_finished    | start  | ok        |
      | step_started     | triage | agent     |
      | attempt_rejected | triage | 1, type   |
      | step_finished    | triage | cancelled |
      | run_finished     |        | cancelled |

  @CAN-005
  Scenario: A run cancelled inside a loop starts no other pass
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Improve a text twice."

      Start "Input." {
        text: string "A text."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        Task_Agent improve "Improve this text: {text}" {
          Read text
          Produce better: string "The better text."
          Continue
        }

        Next_Step end
      }

      End "The output." {
        Read text
      }
      """
    And a library agent that gives these answers:
      | step    | answer                    |
      | improve | {"better": "Hello there"} |
    And the run is cancelled while step "improve" runs
    When I run "polish" through the library as run "case-1" with inputs:
      """
      {"text": "Hello"}
      """
    Then the library result has status "cancelled" and run id "case-1"
    And the library result has no failure
    And the run file of "case-1" has status "cancelled"
    And the steps in the run file of "case-1" are "start, improve"

  @CAN-006
  Scenario: A run cancelled while its last step ends is done
    Given the run is cancelled while step "end" runs
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "done" and run id "case-1"

  @CAN-007
  Scenario: A step rejected at its last attempt failed, even when the run is already cancelled
    Given a library agent that gives these answers:
      | step   | answer                               |
      | triage | {"billing": true, "tone": "furious"} |
    And the run is cancelled while step "triage" runs
    When I run "billing-support-agent" through the library, with at most 1 attempts, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "failed" and run id "case-1"
    And the library failure has code "invalid_output" and step "triage"
