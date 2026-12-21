Feature: Run a procedure with an orchestrator in control
  aipr walks the graph itself. Scripts and routes run without a model. At each
  Task_Agent step aipr launches the agent command (for example "claude -p"),
  sends it one prompt on stdin and reads one JSON object from its stdout. The
  agent never sees the whole procedure and never decides what runs next.

  The prompt names the step ("Step: <name>"), carries the step's instruction
  with its {key} interpolations filled in, the state the step reads as JSON,
  and the keys to produce with their types and labels.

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
        calm  -> reply
      }

      Execute escalate "Open a ticket." {
        Read message, tone
        Run_Script scripts/escalate.py
        Produce ticket_id: integer "The ticket."
        Next_Step end
      }

      Task_Agent reply "Draft a calm reply." {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "Ticket or reply." {
        Read message, ticket_id, reply
      }
      """
    And the procedure "triage" has a script "scripts/escalate.py" that prints {"ticket_id": 7}

  @RUN-001
  Scenario: An angry message goes to the script and the run ends with the ticket
    Given a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice, cancel everything!"}
      """
    Then the exit code is 0
    And the output is a JSON object whose "done" is true
    And its "result" is:
      """
      {"message": "Charged twice, cancel everything!", "ticket_id": 7}
      """
    And the test agent was called only for step "classify"

  @RUN-002
  Scenario: A calm message goes to the agent for a reply
    Given a test agent that answers step "classify" with:
      """
      {"tone": "calm"}
      """
    And the test agent answers step "reply" with:
      """
      {"reply": "Sorry about that, we are on it."}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "I think I was charged twice."}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"message": "I think I was charged twice.", "reply": "Sorry about that, we are on it."}
      """

  @RUN-003
  Scenario: The prompt names the step, fills the interpolations and lists what to produce
    Given a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the prompt the test agent received for step "classify" contains "Step: classify"
    And that prompt contains "Classify this message: Charged twice!"
    And that prompt contains "tone"
    And that prompt contains "angry"
    And that prompt contains "calm"
    And that prompt does not contain "escalate"

  @RUN-004
  Scenario: The script receives the state it reads on stdin
    Given a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the script "scripts/escalate.py" received a JSON object whose "state" is:
      """
      {"message": "Charged twice!", "tone": {"value": "angry"}}
      """

  @RUN-005
  Scenario: An answer outside the labels is rejected and the agent is asked again with the reason
    Given a test agent that answers step "classify" first with:
      """
      {"tone": "furious"}
      """
    And then with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "classify"
    And the second prompt for step "classify" contains "furious"
    And the second prompt for step "classify" contains "rejected"
    And the second prompt for step "classify" contains "not one of the labels"

  @RUN-006
  Scenario: A missing key is rejected like a wrong label
    Given a test agent that answers step "classify" first with:
      """
      {"mood": "angry"}
      """
    And then with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "classify"

  @RUN-007
  Scenario: After the last attempt the run fails and says why
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "furious"}
      """
    When I run the procedure "triage" with inputs and "--max-attempts 2":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 2
    And the test agent was called 2 times for step "classify"
    And the output is a JSON object whose "done" is false
    And its "failed_step" is "classify"

  @RUN-008
  Scenario: An agent that prints no JSON counts as a rejected attempt
    Given a test agent that answers step "classify" first with:
      """
      I think it is angry.
      """
    And then with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "classify"

  @RUN-009
  Scenario: The JSON envelope of "claude -p --output-format json" is understood
    Given a test agent that answers step "classify" with:
      """
      {"type": "result", "subtype": "success", "result": "{\"tone\": \"angry\"}"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """

  @RUN-010
  Scenario: A missing input is refused before any step runs
    Given a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {}
      """
    Then the exit code is 3
    And the output contains "message"
    And the test agent was never called

  @RUN-011
  Scenario: A script that fails stops the run
    Given the procedure "triage" has a script "scripts/escalate.py" that exits with code 1
    And a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "escalate"

  @RUN-012
  Scenario: The billing-support-agent example from the AIP repository runs end to end
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And a test agent that answers step "triage" with:
      """
      {"billing": true, "tone": "angry"}
      """
    When I run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice for March!"}
      """
    Then the exit code is 0
    And the output is a JSON object whose "done" is true
    And its "result" has the key "ticket_id"
    And its "result" has the key "queue"

  @RUN-013
  Scenario: An empty agent command is a usage error
    Given a test agent that answers step "classify" with:
      """
      {"tone": "calm"}
      """
    When I run the procedure "triage" with inputs and "--agent-cmd ''":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 3
    And the output contains "--agent-cmd"
    And the test agent was never called

  @RUN-014
  Scenario: Zero attempts is a usage error
    Given a test agent that answers step "classify" with:
      """
      {"tone": "calm"}
      """
    When I run the procedure "triage" with inputs and "--max-attempts 0":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 3
    And the output contains "--max-attempts"
    And the test agent was never called

  @RUN-015
  Scenario: An agent command that cannot start fails the step it was called for
    When I run the procedure "triage" with inputs and "--agent-cmd no-such-agent-command-xyz":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 2
    And the output is a JSON object whose "done" is false
    And its "failed_step" is "classify"

  @RUN-016
  Scenario: A failed step keeps every attempt and its reason in the run file
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "furious"}
      """
    And I have run the procedure "triage" with inputs and "--max-attempts 2":
      """
      {"message": "Charged twice!"}
      """
    When I trace step "classify" of that run
    Then the exit code is 0
    And the output contains the line "classify agent failed attempts=2"
    And the output contains "not one of the labels"

  @RUN-017
  Scenario: An agent command with an unclosed quote is a usage error
    When I run the procedure "triage" with inputs and "--agent-cmd python\'x":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 3
    And the output contains "--agent-cmd"
    And the folder ".runs" does not exist

  @RUN-018
  Scenario: A runs folder that cannot be created is a usage error
    Given a file "blocker" with:
      """
      not a folder
      """
    And a test agent that answers step "classify" with:
      """
      {"tone": "calm"}
      """
    When I run the procedure "triage" with inputs and "--runs-dir blocker/runs":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 3
    And the output contains "blocker"
    And the test agent was never called
    And the file "blocker" still contains "not a folder"

  @RUN-019
  Scenario: A JSON answer inside a markdown code block is understood
    Given a test agent that answers step "classify" with:
      """
      {"type": "result", "subtype": "success", "result": "```json\n{\"tone\": \"angry\"}\n```"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    And the test agent was called 1 times for step "classify"

  @RUN-020
  Scenario: The trace keeps the literal text of an answer that is not JSON
    Given a test agent that answers step "classify" first with:
      """
      The tone is angry.
      """
    And then with:
      """
      {"tone": "angry"}
      """
    And I have run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    When I trace step "classify" of that run
    Then the exit code is 0
    And the output contains "The tone is angry."
    And the output contains "not a JSON object"

  @RUN-021
  Scenario: An agent answer written as an answer object counts by its value
    Given a test agent that answers step "classify" with:
      """
      {"tone": {"value": "angry"}}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the script "scripts/escalate.py" received a JSON object whose "state" is:
      """
      {"message": "Charged twice!", "tone": {"value": "angry"}}
      """

  @RUN-022
  Scenario: An agent answer object with a measured field is rejected
    Given a test agent that answers step "classify" first with:
      """
      {"tone": {"value": "angry", "confidence": 0.9}}
      """
    And then with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "classify"
    And the second prompt for step "classify" contains "tone: unexpected field 'confidence'"

  @RUN-023
  Scenario: An agent command that cannot start counts as one attempt of the step
    Given I have run the procedure "triage" with inputs and "--agent-cmd no-such-agent-command-xyz":
      """
      {"message": "Charged twice!"}
      """
    When I trace step "classify" of that run
    Then the exit code is 0
    And the output contains the line "classify agent failed attempts=1"
    And the output contains "the agent command did not run"

  @RUN-024
  Scenario: An agent command that runs past its time fails the step with the code server
    Given an agent may run for 0.2 seconds
    And a test agent that takes 30 seconds to answer step "classify"
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And its "code" is "server"
    And the output contains "the agent command did not run"
