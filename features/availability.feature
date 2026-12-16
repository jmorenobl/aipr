Feature: A key that some step produces, read where no path has produced it, is unavailable_key
  Every key a step reads is produced on every path to it, or declared on Start
  (AIP 0.9 spec, section 2.2, "The state contract"). The table of codes names
  two cases: unknown_key, "a key no step produces is read, interpolated, looped
  over or collected", and unavailable_key, "a key is read where some path to the
  step has not produced it". So a key that a step of the file does produce, but
  later or on another branch, is unavailable_key wherever it is read too early:
  in a Read, in the prompt of a Task_Agent or in a question (section 2.1,
  "Questions composed from data": an interpolated key counts as a read).
  unknown_key stays for a key nothing in the file produces.

  @AVL-001
  Scenario: A Read of a key only a later step produces is unavailable_key
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello." {
        Read name, farewell
        Produce greeting: string "The greeting."
        Next_Step bye
      }

      Task_Agent bye "Say goodbye." {
        Read name
        Produce farewell: string "The farewell."
        Next_Step end
      }

      End "The greeting." {
        Read greeting, farewell
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unavailable_key: farewell is read in hello but not every path to it produces it"
    And the output does not contain "unknown_key"

  @AVL-002
  Scenario: A prompt that interpolates a key only a later step produces is unavailable_key
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}, and remember: {farewell}" {
        Read name
        Produce greeting: string "The greeting."
        Next_Step bye
      }

      Task_Agent bye "Say goodbye to {name}." {
        Read name
        Produce farewell: string "The farewell."
        Next_Step end
      }

      End "The greeting." {
        Read greeting, farewell
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unavailable_key: farewell is read in hello but not every path to it produces it"
    And the output does not contain "unknown_key"

  @AVL-003
  Scenario: A question that interpolates a key only a later step produces is unavailable_key
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Check a text against a policy."

      Start "Input." {
        text: string "The text."
        Next_Step check
      }

      Decide check "Check the text." {
        Read text
        Answer_Questions {
          follows: true_or_false "Does the text follow this policy? {policy}"
        }
        Produce verdict
        Next_Step fetch
      }

      Task_Agent fetch "Write the policy down." {
        Read text
        Produce policy: string "The policy."
        Next_Step end
      }

      End "The verdict." {
        Read verdict
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error unavailable_key: policy is read in check but not every path to it produces it"
    And the output does not contain "unknown_key"

  @AVL-004
  Scenario: A key produced only on the other arm of a Route is unavailable_key
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate or answer."

      Start "Input." {
        message: string "The message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route by_tone "Escalate or answer." {
        Read tone
        angry -> escalate
        calm -> reply
      }

      Task_Agent escalate "Open a ticket for {message}." {
        Read message
        Produce ticket: string "The ticket."
        Next_Step end
      }

      Task_Agent reply "Answer {message}." {
        Read message, ticket
        Produce answer: string "The answer."
        Next_Step end
      }

      End "What was done." {
        Read ticket, answer
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:27: error unavailable_key: ticket is read in reply but not every path to it produces it"
    And the output does not contain "unknown_key"

  @AVL-005
  Scenario: A Route on an answer only a later step produces is unavailable_key
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate or answer."

      Start "Input." {
        message: string "The message."
        Next_Step by_tone
      }

      Route by_tone "Escalate or answer." {
        Read tone
        angry -> classify
        calm -> classify
      }

      Task_Agent classify "Classify the tone of {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unavailable_key: tone is read in by_tone but not every path to it produces it"
    And the output does not contain "unknown_key"

  @AVL-006
  Scenario: A key nothing in the file produces is still unknown_key
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello." {
        Read name, farewell
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unknown_key: farewell is read in hello before any step produces it"
    And the output does not contain "unavailable_key"
