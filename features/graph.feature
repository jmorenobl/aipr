Feature: Show the graph of a procedure
  aipr graph prints the steps of a valid procedure, what kind of work each one
  is (script, agent, route) and where the flow goes.

  Background:
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate angry messages, answer calm ones."
        Requires python 3.10

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Task_Agent classify "Classify {message}." {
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
        Read message
        Run_Script scripts/escalate.py
        Produce ticket_id: integer "The ticket."
        Next_Step end
      }

      Task_Agent reply "Draft a calm reply to {message}." {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "Ticket or reply." {
        Read ticket_id, reply
      }
      """
    And the procedure "triage" has a script "scripts/escalate.py" that prints {"ticket_id": 7}

  @GRA-001
  Scenario: The text graph names each step with its kind and its flow
    When I run "aipr graph triage"
    Then the exit code is 0
    And the output contains the line "classify [agent] -> by_tone"
    And the output contains the line "by_tone [route] angry -> escalate, calm -> reply"
    And the output contains the line "escalate [script] -> end"
    And the output contains the line "reply [agent] -> end"

  @GRA-002
  Scenario: The graph can be exported as Mermaid
    When I run "aipr graph triage --format mermaid"
    Then the exit code is 0
    And the output starts with "flowchart TD"
    And the output contains "classify --> by_tone"
    And the output contains "by_tone -->|angry| escalate"

  @GRA-003
  Scenario: An invalid procedure has no graph
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "No end."

      Start "Input." {
        name: string "A name."
        Next_Step end
      }
      """
    When I run "aipr graph broken"
    Then the exit code is 1
    And the output contains "error missing_end"

  @GRA-004
  Scenario: The Mermaid graph draws the end as a node labelled end, never with the id end
    When I run "aipr graph triage --format mermaid"
    Then the exit code is 0
    And the output contains the line "escalate --> End"
    And the output contains the line "reply --> End"
    And the output contains the line "End([end])"
    And the output does not contain "--> end"

  @GRA-005
  Scenario: A Route branch that goes straight to the end points at the same end node
    Given a procedure folder "gate" with procedure.aip:
      """
      Procedure gate "Answer angry messages with a closing note, stop on calm ones."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Task_Agent classify "Classify {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route On by_tone "Branch on tone." {
        Read tone
        angry -> end_note
        calm  -> end
      }

      Task_Agent end_note "Write a closing note for {message}." {
        Read message
        Produce note: string "The note."
        Next_Step end
      }

      End "The tone, and the note if there is one." {
        Read tone
      }
      """
    When I run "aipr graph gate --format mermaid"
    Then the exit code is 0
    And the output contains the line "by_tone -->|angry| end_note"
    And the output contains the line "end_note --> End"
    And the output contains the line "by_tone -->|calm| End"
    And the output contains the line "End([end])"
