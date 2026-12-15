Feature: Named strings are defined once, used where a string goes, and reported when unused
  A named string, <name> = "...", is written at top level and stands where a
  string would be written (AIP 0.9 spec, section 2.1, "Names for long strings";
  section 6, "Procedure header"). The spec names three diagnostics for it
  (section 2.2, table of codes): duplicate_name, an error, for a name defined
  twice; unknown_name, an error, for a name used but not defined; unused_name,
  an info, for a name defined but not used. Compilation fails on an error and
  not on an info (section 2.2, "Severities"). A name is used wherever a string
  may be written: the description of the procedure, of a step, of an input or of
  a produced key, a header line, the instruction of a question, the text of a
  criterion and the description of a reference. aipr reports the first error
  alone; warnings and infos are printed, in the order of their lines, for a
  procedure that validates.

  @NAM-001
  Scenario: A named string defined twice is duplicate_name at the second definition
    Given a procedure folder "greet" with procedure.aip:
      """
      greet_text = "Greet {name}."
      greet_text = "Greet {name} warmly."

      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello greet_text {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:2: error duplicate_name: greet_text is already a named string, defined on line 1"

  @NAM-002
  Scenario: A second definition far from the first, below the steps, is duplicate_name at its own line
    Given a procedure folder "greet" with procedure.aip:
      """
      greet_text = "Greet {name}."

      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello greet_text {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }

      greet_text = "Greet {name} warmly."
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:20: error duplicate_name: greet_text is already a named string, defined on line 1"

  @NAM-003
  Scenario: A step whose description names a string nobody defined is unknown_name at the line of the step
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello greet_text {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unknown_name: greet_text is used where a string goes, but no named string has that name"

  @NAM-004
  Scenario: A produced key whose description names a string nobody defined is unknown_name at the line of its Produce
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string
          greeting_text
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error unknown_name: greeting_text is used where a string goes, but no named string has that name"

  @NAM-005
  Scenario: A question whose instruction names a string nobody defined is unknown_name at the line of the question
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
          tone: choice [angry, calm] tone_question
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error unknown_name: tone_question is used where a string goes, but no named string has that name"

  @NAM-006
  Scenario: A header line that names a string nobody defined is unknown_name at the line of its keyword
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."
        Use_When "Someone new joins the team."
        Do_Not_Use_When
          too_formal

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:3: error unknown_name: too_formal is used where a string goes, but no named string has that name"

  @NAM-007
  Scenario: A named string nothing uses is an info, printed before the ok line, and the procedure validates
    Given a procedure folder "greet" with procedure.aip:
      """
      spare_text = "Nobody uses this."

      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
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
    And the output contains these lines, one after another:
      """
      procedure.aip:1: info unused_name: spare_text is a named string, but nothing uses it
      ok greet: 3 steps
      """

  @NAM-008
  Scenario: Infos and warnings are printed in the order of their lines, each with its severity
    Given a procedure folder "blind" with procedure.aip:
      """
      first_spare = "Nobody uses this."

      Procedure blind "Ask the model without showing it anything."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
        Produce classification
        Next_Step end
      }

      last_spare = "Nor this."

      End "The classification." {
        Read message, classification
      }
      """
    When I run "aipr validate blind"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      procedure.aip:1: info unused_name: first_spare is a named string, but nothing uses it
      procedure.aip:10: warning decide_reads_nothing: Decide classify has no Read, so the model judges nothing but its questions
      procedure.aip:18: info unused_name: last_spare is a named string, but nothing uses it
      ok blind: 3 steps
      """

  @NAM-009
  Scenario: The info of an unused named string is in the JSON diagnostics of a valid procedure
    Given a procedure folder "greet" with procedure.aip:
      """
      spare_text = "Nobody uses this."

      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet --json"
    Then the exit code is 0
    And the output is a JSON object whose "ok" is true
    And its "diagnostics" include one with "code" "unused_name" and "severity" "info"

  @NAM-010
  Scenario: A name counts as used wherever a string may be written, so only the one nothing uses is reported
    Given a procedure folder "triage" with procedure.aip:
      """
      spare_text = "Nobody uses this."
      about = "Classify a message and answer it."
      when_to_use = "A customer writes in."
      inputs_text = "Input."
      message_text = "The customer's message."
      tone_question = "How does the customer sound?"
      reply_task = "Answer the message: {message}"
      style_note = "Read it when the customer is angry."
      reply_text = "The reply."

      Procedure triage about
        Use_When when_to_use

      Start inputs_text {
        message: string message_text
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] tone_question
        }
        Produce classification
        Next_Step reply
      }

      Task_Agent reply reply_task {
        Read message, classification
        Use references/style.md style_note
        Produce reply: string reply_text
        Next_Step end
      }

      End "The reply." {
        Read reply
      }
      """
    And a file "triage/references/style.md" with:
      """
      Be kind.
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      procedure.aip:1: info unused_name: spare_text is a named string, but nothing uses it
      ok triage: 4 steps
      """

  @NAM-011
  Scenario: A named string may be the text of a criterion
    Given a procedure folder "triage" with procedure.aip:
      """
      angry_text = "The customer is frustrated or threatens to leave."

      Procedure triage "Classify a message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "How does the customer sound?"
            angry: angry_text
            calm:  "Anything else."
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 3 steps"
    And the output does not contain "unused_name"

  @NAM-012
  Scenario: An error is reported alone: the unused names of a procedure that does not validate are not printed
    Given a procedure folder "greet" with procedure.aip:
      """
      spare_text = "Nobody uses this."

      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello greet_text {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error unknown_name: greet_text is used where a string goes, but no named string has that name"
    And the output does not contain "unused_name"

  @NAM-013
  Scenario: A criterion whose text names a string nobody defined is unknown_name at the line of the criterion
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "How does the customer sound?"
            angry: angry_text
            calm:  "Anything else."
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error unknown_name: angry_text is used where a string goes, but no named string has that name"

  @NAM-014
  Scenario: The first error in the file wins: an unknown name above a second definition is the one reported
    Given a procedure folder "greet" with procedure.aip:
      """
      spare_text = "Nobody uses this."

      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello greet_text {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }

      spare_text = "Nor this."
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error unknown_name: greet_text is used where a string goes, but no named string has that name"
    And the output does not contain "unused_name"
    And the output does not contain "duplicate_name"
