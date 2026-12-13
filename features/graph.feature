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
