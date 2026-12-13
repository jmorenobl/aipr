Feature: Validate an AIP procedure
  aipr reads a procedure folder written in the AIP language 0.9 (procedure.aip
  plus assets/, references/ and scripts/) and checks it before anything runs.
  aipr supports a subset of the language: Start, Task_Agent, Execute, Route and
  End. Diagnostic codes reuse the names of the reference compiler.

  @VAL-001
  Scenario: A valid procedure is accepted
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello "Write a one-line greeting for {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 0
    And the output contains "ok greet: 3 steps"

  @VAL-002
  Scenario: Comments, keyword case, aliases and With/On are accepted
    Given a procedure folder "greet" with procedure.aip:
      """
      # a comment
      procedure greet "Greet a person by name."

      START "Who to greet." {
        name: string "The person's name."
        next hello
      }

      task With hello "Write a one-line greeting for {name}." {
        reads name
        produce greeting: string "The greeting."
        next_step end
      }

      end "The greeting." {
        read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 0
    And the output contains "ok greet: 3 steps"

  @VAL-003
  Scenario: A procedure without End is rejected
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "No end."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "error missing_end"

  @VAL-004
  Scenario: A step that points to a step that does not exist is rejected with its line
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "Unknown step."

      Start "Input." {
        name: string "A name."
        Next_Step helo
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "Result." {
        Read greeting
      }
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "procedure.aip:5: error unknown_step"
    And the output does not contain "unreachable_step"

  @VAL-005
  Scenario: A step that nothing reaches is rejected
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "Orphan step."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      Task_Agent orphan "Nobody calls me." {
        Read name
        Produce note: string "A note."
        Next_Step end
      }

      End "Result." {
        Read greeting
      }
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "error unreachable_step"
    And the output contains "orphan"

  @VAL-006
  Scenario: A key read before any step produces it is rejected
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "Reads too early."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name, mood
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "Result." {
        Read greeting
      }
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "error unknown_key"
    And the output contains "mood"

  @VAL-007
  Scenario: A route must name every label of the answer it reads
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "Incomplete route."

      Start "Input." {
        message: string "A message."
        Next_Step triage
      }

      Task_Agent triage "Classify {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route On by_tone "Branch on tone." {
        Read tone
        angry -> end
      }

      End "Result." {
        Read tone
      }
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "error missing_branch"
    And the output contains "calm"

  @VAL-008
  Scenario: A script that does not exist is rejected
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "Missing script."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step shout
      }

      Execute shout "Upper-case the name." {
        Read name
        Run_Script scripts/shout.py
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "error missing_file"
    And the output contains "scripts/shout.py"

  @VAL-009
  Scenario: Step kinds aipr does not support yet are reported as unsupported
    Given a procedure folder "decider" with procedure.aip:
      """
      Procedure decider "Uses a decision model."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about billing?"
        }
        Produce classification
        Next_Step end
      }

      End "Result." {
        Read classification
      }
      """
    When I run "aipr validate decider"
    Then the exit code is 1
    And the output contains "error unsupported"
    And the output contains "Decide"

  @VAL-010
  Scenario: Diagnostics can be printed as JSON
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "No end."

      Start "Input." {
        name: string "A name."
        Next_Step end
      }
      """
    When I run "aipr validate broken --json"
    Then the exit code is 1
    And the output is a JSON object whose "ok" is false
    And its "diagnostics" include one with "code" "missing_end" and "severity" "error"

  @VAL-011
  Scenario: The billing-support-agent example from the AIP repository is accepted
    Given the fixture procedure "billing-support-agent" from the AIP repository
    When I run "aipr validate billing-support-agent"
    Then the exit code is 0
    And the output contains "ok billing_support_agent: 6 steps"
