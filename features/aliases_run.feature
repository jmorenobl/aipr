Feature: A procedure written with aliases runs as the same procedure
  An alias is the same keyword as the canonical word (AIP 0.9 spec, section 6,
  first paragraph, and the Aliases column of "Step kinds", "Clauses inside a
  step" and "Loops"), so a procedure written with aliases is the same procedure:
  it starts, routes, hands each step its files and ends as the one written with
  the canonical words (section 2.1, "Steps"; section 2.6, Continue and the cap).

  @ALR-001
  Scenario: A procedure written with aliases runs from Start to End
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and open a ticket for an angry one."
        Requires python 3.10

      Start "Input." {
        Input message: string "The customer's message."
        Go_To classify
      }

      Agent_Task classify "Classify this message as {assets[tones]}: {message}" {
        Input message
        Asset assets/tones.md
        Reference references/help.md "Only for messages in another language."
        Output tone: choice [angry, calm] "The tone of the message."
        Go_To by_tone
      }

      Route by_tone "Branch on the tone." {
        Input tone
        When angry -> escalate
        When calm -> end
      }

      Execute escalate "Open a ticket." {
        Input message
        Script scripts/escalate.py
        Uses assets/queue.json
        Return ticket_id: integer "The ticket."
        Go_To end
      }

      End "The tone and the ticket." {
        Input tone, ticket_id
      }
      """
    And a file "triage/assets/tones.md" with:
      """
      angry or calm
      """
    And a file "triage/references/help.md" with:
      """
      Help.
      """
    And a file "triage/assets/queue.json" with:
      """
      {"queue": "billing"}
      """
    And the procedure "triage" has a script "scripts/escalate.py" that prints {"ticket_id": 7}
    And a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "I want a refund"}
      """
    Then the exit code is 0
    And the output is a JSON object whose "done" is true
    And its "result" is:
      """
      {"tone": {"value": "angry"}, "ticket_id": 7}
      """
    And the prompt the test agent received for step "classify" contains "Classify this message as angry or calm"
    And the script "scripts/escalate.py" received a JSON object whose "state" is:
      """
      {"message": "I want a refund"}
      """
    And the script "scripts/escalate.py" received a JSON object whose "assets" is:
      """
      {"queue": "{\"queue\": \"billing\"}\n"}
      """

  @ALR-002
  Scenario: Max bounds a loop and Next_Pass ends each pass
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft at most twice."

      Start "Input." {
        draft: string "The draft."
        Next_Step revise
      }

      Loop revise Until passed, Max 2, Else_Exit {
        Task_Agent check "Check this draft: {draft}" {
          Read draft
          Produce passed: true_or_false "Whether the draft is ready."
          Next_Pass
        }

        Next_Step wrap
      }

      Task_Agent wrap "Wrap up this draft after {revise.iterations} passes: {draft}" {
        Read draft
        Produce final: string "The final text."
        Next_Step end
      }

      End "The final text." {
        Read final
      }
      """
    And a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    And the test agent answers step "wrap" with:
      """
      {"final": "Done."}
      """
    When I run the procedure "polish" with inputs:
      """
      {"draft": "A draft."}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "check"
    And the prompt the test agent received for step "wrap" contains "Wrap up this draft after 2 passes: A draft."
