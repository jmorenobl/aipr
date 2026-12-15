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
  Scenario: A question type aipr does not support yet is reported as unsupported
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
          urgency: score [low, medium, high] "How urgent is it?"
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
    And the output contains "score"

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

  @VAL-012
  Scenario: A line that is not part of any step is rejected
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "A stray line."

      Start "Input." {
        name: string "A name."
        Next_Step end
      }

      Bogus_Keyword hello

      End "The name." {
        Read name
      }
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "syntax_error"
    And the output contains "Bogus_Keyword"

  @VAL-013
  Scenario: Two steps with the same name are rejected
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "A name used twice."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      Task_Agent hello "Greet {name} again." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "duplicate_step"
    And the output contains "hello"

  @VAL-014
  Scenario: A step without its closing brace is rejected
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "An unclosed step."

      Start "Input." {
        name: string "A name."
        Next_Step end

      End "The name." {
        Read name
      }
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "unclosed_step"

  @VAL-015
  Scenario: A script outside the procedure folder is rejected
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "A script that climbs out."
        Requires python 3.10

      Start "Input." {
        message: string "A message."
        Next_Step escalate
      }

      Execute escalate "Open a ticket." {
        Read message
        Run_Script ../outside.py
        Produce ticket_id: integer "The ticket."
        Next_Step end
      }

      End "The ticket." {
        Read ticket_id
      }
      """
    And a file "outside.py" with:
      """
      import json, sys
      json.dump({"ticket_id": 1}, sys.stdout)
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "unsafe_path"
    And the output contains "../outside.py"

  @VAL-016
  Scenario: A script with an absolute path is rejected
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "A script with an absolute path."
        Requires python 3.10

      Start "Input." {
        message: string "A message."
        Next_Step escalate
      }

      Execute escalate "Open a ticket." {
        Read message
        Run_Script /usr/bin/env
        Produce ticket_id: integer "The ticket."
        Next_Step end
      }

      End "The ticket." {
        Read ticket_id
      }
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "unsafe_path"
    And the output contains "/usr/bin/env"

  @VAL-017
  Scenario: JSON diagnostics keep the code of an error found on a line
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "A step that goes nowhere."

      Start "Input." {
        name: string "A name."
        Next_Step nowhere
      }

      End "The name." {
        Read name
      }
      """
    When I run "aipr validate broken --json"
    Then the exit code is 1
    And the output is a JSON object whose "ok" is false
    And its "diagnostics" include one with "code" "unknown_step" and "severity" "error"

  @VAL-018
  Scenario: A procedure.aip without a Procedure header is a syntax error
    Given a procedure folder "broken" with procedure.aip:
      """
      Start "Input." {
        name: string "A name."
        Next_Step end
      }

      End "Done." {
        Read name
      }
      """
    When I run "aipr validate broken"
    Then the exit code is 1
    And the output contains "error syntax_error"
