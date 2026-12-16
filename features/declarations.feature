Feature: A Read may declare the type it expects, and a Produce may name several keys
  A Read takes "name" or "name: type" with an optional description (AIP 0.9
  spec, section 2.1, "Read": "Read takes name or name: type "description"; without
  a type it inherits the producer's ... A Read never lists labels"). The keys of
  a Read are separated by commas (section 6, "Clauses inside a step": "Read
  <key>[, <key>...]", in "every kind but Start"), so typed and plain keys mix in
  one Read, in any step that reads, a Route and End included, and a typed Read
  goes on after a comma and nowhere else. A typed Read hands the step what a
  plain Read hands it. A Produce of an Execute or a Task_Agent names one key or
  several, each with its type (section 2.1, "Produce": "Produce always needs a
  type"; section 6: "may continue on indented lines"): the keys are separated by
  commas, as the spec's own example writes them ("Summary": "Produce reply:
  string, queue: string"), or written one per line under the Produce. A comma promises another key,
  so a comma with no key after it is a syntax_error on the line of its clause. A
  key a step produces twice has two producers on one path (section 2.3; section
  2.2, row duplicate_producer). The inputs of Start are lines, not a list.

  @DCL-001
  Scenario: A Read may give its key a type and a description
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name: string "The name the greeting is for."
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

  @DCL-002
  Scenario: Typed and plain keys mix in one Read, and the description of a typed key is optional
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        tone: string "The tone of the greeting."
        topic: string "What to mention."
        Next_Step hello
      }

      Task_Agent hello "Greet {name} in a {tone} tone and mention {topic}." {
        Read tone, name: string "The name the greeting is for.", topic: string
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

  @DCL-003
  Scenario: A Route and End take a typed Read, and so does a Read written Input
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Answer a message according to its tone."

      Start "Input." {
        message: string "The customer's message."
        tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone: choice "The tone the branch is on."
        angry -> soothe
        calm  -> end
      }

      Task_Agent soothe "Write a soothing reply to: {message}" {
        Input message: string
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The tone, and the reply when there is one." {
        Read tone: choice "The tone of the message.", reply: string "The reply."
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 4 steps"

  @DCL-004
  Scenario: The description of a typed Read may be a named string, which is then used
    Given a procedure folder "greet" with procedure.aip:
      """
      for_whom = "The name the greeting is for."

      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name: string for_whom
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
    And the output does not contain "unused_name"

  @DCL-005
  Scenario: A Read never lists labels
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        tone: choice [formal, friendly] "The tone of the greeting."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name, tone: choice [formal, friendly] "The tone of the greeting."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: a Read never lists labels: they go where tone is produced"

  @DCL-006
  Scenario: The type of a typed Read is one of the types of the language
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name: text "The name the greeting is for."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error syntax_error: expected a type after 'name:', got 'text'"

  @DCL-007
  Scenario: A comma after a typed Read promises another key
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name: string "The name the greeting is for.",
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error syntax_error: expected a key after ',', got 'Produce'"

  @DCL-008
  Scenario: A typed Read goes on after a comma only: a bare key line under it is not one more read
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        tone: string "The tone of the greeting."
        Next_Step hello
      }

      Task_Agent hello "Greet {name} in a {tone} tone." {
        Read tone: string "The tone of the greeting."
        name: string "The name the greeting is for."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error syntax_error: '<key>: <type>' continues a Produce, and hello has written none"

  @DCL-009
  Scenario: A Produce may name several keys separated by commas
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name} and say in one word how the greeting sounds." {
        Read name
        Produce greeting: string "The greeting.", mood: string "How the greeting sounds."
        Next_Step end
      }

      End "The greeting and its mood." {
        Read greeting, mood
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 0
    And the output contains "ok greet: 3 steps"

  @DCL-010
  Scenario: The keys of a Produce may wrap after a comma, carry labels, and go on in a line with no comma
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}; say how the greeting sounds, how long it is and in which language." {
        Read name
        Produce greeting: string "The greeting.",
                mood: choice [warm, cold] "How the greeting sounds.", words: integer
          language: string "The language of the greeting."
        Next_Step end
      }

      End "The greeting and what is known of it." {
        Read greeting, mood, words, language
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 0
    And the output contains "ok greet: 3 steps"

  @DCL-011
  Scenario: A comma after the last key of a Produce promises another key
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting.",
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: expected a key after ',', got 'Next_Step'"
    And the output does not contain "missing_type"

  @DCL-012
  Scenario: Every key of a Produce needs its type, also after a comma
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name} and say in one word how the greeting sounds." {
        Read name
        Produce greeting: string "The greeting.", mood
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_type: mood is produced in hello without a type; write mood: <type>"

  @DCL-013
  Scenario: A key written twice in one Produce is duplicate_producer, never type_mismatch
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting.", greeting: integer "How long the greeting is."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error duplicate_producer: greeting is produced twice in hello"
    And the output does not contain "type_mismatch"

  @DCL-014
  Scenario: A key written in two Produce clauses of one step is duplicate_producer on the second
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Produce greeting: string "The greeting, again."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error duplicate_producer: greeting is produced twice in hello"

  @DCL-015
  Scenario: An input written twice in Start is duplicate_producer on the second
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        name: string "The name, again."
        Next_Step end
      }

      End "The name." {
        Read name
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:5: error duplicate_producer: name is produced twice in start"

  @DCL-016
  Scenario: The inputs of Start are lines: a comma between two of them is a syntax_error
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet.", tone: string "The tone of the greeting."
        Next_Step end
      }

      End "The name." {
        Read name
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:4: error syntax_error: expected a clause or '}', got ','"
