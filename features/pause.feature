Feature: A run pauses for an answer from outside
  In AIP every Task_Agent pauses and whoever drives the run answers (AIP 0.9, runtime.md,
  "Pauses"). In aipr the agent command answers, except at the steps that aipr.toml marks with
  "pause = true"; a run with no agent command pauses at every Task_Agent. A paused run is
  saved and its process ends, with exit code 4. Its pause has one step and a list of tasks,
  each with what is needed to answer it. procedure.aip does not change.

  Background:
    Given a procedure folder "refund" with procedure.aip:
      """
      Procedure refund "Refund a customer."

      Start "Input." {
        amount: integer "The amount."
        Next_Step draft
      }

      Task_Agent draft "Write a note for a refund of {amount}." {
        Read amount
        Produce note: string "The note."
        Next_Step approve
      }

      Task_Agent approve "Approve a refund of {amount}?" {
        Read amount, note
        Use references/policy.md "The refund policy."
        Produce approved: choice [yes, no] "Whether the refund goes ahead."
        Produce reason: string "Why."
        Next_Step tell
      }

      Task_Agent tell "Tell the customer: {reason}" {
        Read reason
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The output." {
        Read approved, reply
      }
      """
    And a file "refund/references/policy.md" with:
      """
      Refunds under 100 are fine.
      """
    And the procedure "refund" has aipr.toml:
      """
      [steps.approve]
      pause = true
      """
    And a test agent that answers step "draft" with:
      """
      {"note": "Charged twice."}
      """
    And the test agent answers step "tell" with:
      """
      {"reply": "It is on its way."}
      """

  @PAU-001
  Scenario: A step marked with pause stops the run and does not ask the agent
    When I run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    Then the exit code is 4
    And the output is a JSON object whose "done" is false
    And the value at "pause.id" is 1
    And the value at "pause.kind" is "task"
    And the value at "pause.step" is "approve"
    And the value at "pause.tasks" is:
      """
      [
        {
          "index": 0,
          "pass": null,
          "passes": [],
          "prompt": "Approve a refund of 40?",
          "state": {"amount": 40, "note": "Charged twice."},
          "references": [{"path": "references/policy.md", "description": "The refund policy."}],
          "answer_with": {"approved": "choice", "reason": "string"},
          "labels": {"approved": ["yes", "no"]},
          "descriptions": {"approved": "Whether the refund goes ahead.", "reason": "Why."}
        }
      ]
      """
    And the test agent was called only for step "draft"

  @PAU-002
  Scenario: The answer goes in the state and the run goes on to its end
    Given I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    When I answer pause 1 of that run of "refund" with:
      """
      {"approved": "yes", "reason": "It was our mistake."}
      """
    Then the exit code is 0
    And the output is a JSON object whose "done" is true
    And its "result" is:
      """
      {"approved": {"value": "yes"}, "reply": "It is on its way."}
      """
    And the value at "run_id" is the id of that run
    And the runs folder holds 1 run files
    And the test agent was called 1 times for step "draft"
    And the test agent was called 1 times for step "tell"

  @PAU-003
  Scenario: A run with no agent command pauses at every Task_Agent
    When I run the procedure "refund" without an agent, with inputs:
      """
      {"amount": 40}
      """
    Then the exit code is 4
    And the value at "pause.step" is "draft"
    When I answer pause 1 of that run of "refund", without an agent, with:
      """
      {"note": "Charged twice."}
      """
    Then the exit code is 4
    And the value at "pause.id" is 2
    And the value at "pause.step" is "approve"
    When I answer pause 2 of that run of "refund", without an agent, with:
      """
      {"approved": "no", "reason": "Too late."}
      """
    Then the exit code is 4
    And the value at "pause.id" is 3
    And the value at "pause.tasks.0.prompt" is "Tell the customer: Too late."
    And the test agent was never called
    When I get the JSON trace of that run
    Then the trace entry of step "draft" has "answered_by":
      """
      {"agent": null, "session": null}
      """

  @PAU-004
  Scenario: The trace of a paused run shows what ran and what waits
    Given I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    When I trace that run
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      start start ok attempts=1
      draft agent ok attempts=1
      approve agent paused attempts=0
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "status" is "paused"
    And the value at "pause.id" is 1
    And the value at "pause.tasks.0.prompt" is "Approve a refund of 40?"

  @PAU-005
  Scenario: The trace of an answered run says which answer came from outside and who gave it
    Given I have run the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    And I have answered pause 1 of that run of "refund", with "--answered-by ana", with:
      """
      {"approved": "yes", "reason": "It was our mistake."}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "status" is "done"
    And the output is a JSON object without the key "pause"
    And the trace entry of step "approve" has "pause":
      """
      1
      """
    And the trace entry of step "approve" has "answered_by":
      """
      {"agent": "ana", "session": null}
      """
    And the trace entry of step "approve" has "log":
      """
      [{"answer": {"approved": "yes", "reason": "It was our mistake."}, "rejection": null}]
      """
    And the value at "resumes.0.status" is "paused"
    And the value at "trace.1" has no key "pause"

  @PAU-006
  Scenario: A task in a loop with a cap says whether its pass is the last
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Improve a text until it is good."

      Start "Input." {
        text: string "A text."
        Next_Step rounds
      }

      Loop rounds Until good, At_Most 2, Else_Exit {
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
    When I run the procedure "polish" without an agent, with inputs:
      """
      {"text": "Hello."}
      """
    Then the value at "pause.tasks.0.pass" is 0
    And the value at "pause.tasks.0.pass_of" is 2
    And the value at "pause.tasks.0.last_pass" is false
    When I answer pause 1 of that run of "polish", without an agent, with:
      """
      {"good": false}
      """
    Then the exit code is 4
    And the value at "pause.id" is 2
    And the value at "pause.tasks.0.pass" is 1
    And the value at "pause.tasks.0.last_pass" is true

  @PAU-007
  Scenario: A pause that is not true or false is not valid
    Given the procedure "refund" has aipr.toml:
      """
      [steps.approve]
      pause = "yes"
      """
    When I run "aipr validate refund"
    Then the exit code is 1
    And the output contains the line "aipr.toml: error invalid_config: pause must be true or false"

  @PAU-008
  Scenario: A key that a step of aipr.toml does not have is not valid, so a misspelt pause is not ignored
    Given the procedure "refund" has aipr.toml:
      """
      [steps.approve]
      pauses = true
      """
    When I run "aipr validate refund"
    Then the exit code is 1
    And the output contains the line "aipr.toml: error invalid_config: approve has an unknown key: pauses"

  @PAU-009
  Scenario: A run that can pause is not recorded for the AIP console
    When I run the procedure "refund" with inputs and "--aip-home home":
      """
      {"amount": 40}
      """
    Then the exit code is 3
    And the output contains "--aip-home records only runs that cannot pause: step approve pauses"
    And the test agent was never called

  @PAU-010
  Scenario: A procedure that pauses is not benched
    When I bench the procedure "refund" with inputs:
      """
      {"amount": 40}
      """
    Then the exit code is 3
    And the output contains "aipr bench runs only procedures that cannot pause: step approve pauses"
    And the test agent was never called
