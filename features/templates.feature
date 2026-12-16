Feature: An interpolation in a prompt or a question is a read
  The prompt of a Task_Agent is its description, or the file its Prompt names
  (AIP 0.9 spec, section 2.1, "Steps", the Task_Agent row; section 5, item 2).
  In it, {key} or {decision.question} is an interpolation and any other brace is
  a brace (section 2.1, "Strings"). For availability an interpolated key counts
  as a read (section 2.1, "Questions composed from data"), so it is checked like
  one: a key no step produces is unknown_key, a key some path has not produced
  is unavailable_key and a field the key does not have is unknown_field (section
  2.2, table of codes: "a key no step produces is read, interpolated, looped
  over or collected"). It is a read of its own: the key need not be in Read.
  Section 2.1 says so of a question ("any key available at the step"); for a
  prompt the spec does not say and aipr treats both alike. The same holds for the
  instruction of a Decide question, which names a key or a field of one as a
  Read does (section 2.4).

  @TPL-001
  Scenario: A description that interpolates a key nothing produces is unknown_key at the line of the step
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {nme}." {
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
    And the output contains the line "procedure.aip:8: error unknown_key: nme is read in hello before any step produces it"

  @TPL-002
  Scenario: A description given by a named string is checked at the line of the step that uses it
    Given a procedure folder "greet" with procedure.aip:
      """
      hello_text = "Greet {nme}, warmly."

      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello
        hello_text {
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
    And the output contains the line "procedure.aip:10: error unknown_key: nme is read in hello before any step produces it"

  @TPL-003
  Scenario: A prompt file that interpolates a key nothing produces is unknown_key at the line of the Prompt
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet someone." {
        Read name
        Prompt assets/hello.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/assets/hello.md" with:
      """
      You greet people in one line.
      Greet {nme}.
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error unknown_key: nme is read in hello before any step produces it"

  @TPL-004
  Scenario: A prompt that interpolates a key only some paths produce is unavailable_key
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone, with a title for some."

      Start "Input." {
        name: string "A name."
        vip: true_or_false "Whether the person is a VIP."
        Next_Step by_vip
      }

      Route by_vip "Only a VIP gets a title." {
        Read vip
        true  -> find_title
        false -> hello
      }

      Task_Agent find_title "Find a title for {name}." {
        Read name
        Produce title: string "The title."
        Next_Step hello
      }

      Task_Agent hello "Greet {title} {name}." {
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
    And the output contains the line "procedure.aip:21: error unavailable_key: title is read in hello but not every path to it produces it"

  @TPL-005
  Scenario: A prompt that interpolates a field of a plain key is unknown_field
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name.first}." {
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
    And the output contains the line "procedure.aip:8: error unknown_field: name is a string and has no field first"

  @TPL-006
  Scenario: A prompt that interpolates a field an answer does not have is unknown_field
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply to it."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step reply
      }

      Task_Agent reply "Reply to {message} in a tone that fits {tone.label}." {
        Read message, tone
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:14: error unknown_field: tone is a choice answer; its fields are value and confidence"

  @TPL-007
  Scenario: A prompt that interpolates a question a decision does not ask is unknown_field
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply to it."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "What is the tone of the message?"
        }
        Produce classification
        Next_Step reply
      }

      Task_Agent reply "Reply to {message}; its mood is {classification.mood}." {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:17: error unknown_field: classification has no question mood"

  @TPL-008
  Scenario: A prompt in a loop body that interpolates the loop's iterations is unknown_field
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft."

      Start "Input." {
        draft: string "A draft."
        Next_Step refine
      }

      Loop refine 2 Times {
        Task_Agent improve "Improve this draft, after {refine.iterations} passes: {draft}" {
          Read draft
          Produce better: string "The better draft."
          Continue
        }
        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unknown_field: refine.iterations: refine is the key of Loop refine, which has only index inside its body"

  @TPL-009
  Scenario: A question may interpolate the value of an answer
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and check a reply against its tone."

      Start "Input." {
        message: string "The customer's message."
        reply: string "The reply to check."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step check
      }

      Decide check "Check the reply against the tone." {
        Read reply
        Answer_Questions {
          fits: true_or_false "Does the reply fit a customer who is {tone.value}?"
        }
        Produce verdict
        Next_Step end
      }

      End "The verdict." {
        Read verdict
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 4 steps"

  @TPL-010
  Scenario: A question that interpolates a field of a plain key is unknown_field at the line of the question
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Check a reply against a message."

      Start "Input." {
        message: string "The customer's message."
        reply: string "The reply to check."
        Next_Step check
      }

      Decide check "Check the reply." {
        Read reply
        Answer_Questions {
          fits: true_or_false "Does the reply answer {message.subject}?"
        }
        Produce verdict
        Next_Step end
      }

      End "The verdict." {
        Read verdict
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error unknown_field: message is a string and has no field subject"

  @TPL-011
  Scenario: A prompt may interpolate a key the step does not Read, and any other brace is a brace
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        language: string "The language of the greeting."
        Next_Step hello
      }

      Task_Agent hello "Greet {name} in {language}. Leave { name }, {}, {Name}, {_name}, {1}, {name.} and {\"greeting\": 1} as they are." {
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

  @TPL-012
  Scenario: With a Prompt, the file is the template and the description is not
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {someone}: the prompt is in the file." {
        Read name
        Prompt assets/hello.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/assets/hello.md" with:
      """
      Greet {name}.
      """
    When I run "aipr validate greet"
    Then the exit code is 0
    And the output contains "ok greet: 3 steps"

  @TPL-013
  Scenario: Only a prompt and a question are templates: a brace in any other description is a brace
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a {thing} and count it."
        Requires python 3.10

      Start "The {thing} to classify." {
        message: string "The {thing} itself."
        Next_Step classify
      }

      Decide classify "Classify the {thing}." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "What is the tone of the message?"
        }
        Produce classification
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone of the {thing}." {
        Read classification.tone
        angry -> count
        calm  -> end
      }

      Execute count "Count the {thing}." {
        Read message
        Run_Script scripts/count.py
        Produce total: integer "How many {thing} there are."
        Next_Step end
      }

      End "The {thing}, classified." {
        Read classification
      }
      """
    And the procedure "triage" has a script "scripts/count.py" that prints {"total": 1}
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 5 steps"
