Feature: Run a step that reads with a type or produces several keys
  A typed Read is a Read: the step is handed the key as it is, under the same
  name, whatever type and description the Read gives it (AIP 0.9 spec, section
  2.1, "Read"; section 2.4: a step sees what it reads under the last word of its
  path). Every key of a Produce is a key the step writes, whether it stands
  after the keyword, after a comma or on a line of its own, in an Execute as in
  a Task_Agent (section 2.1, "Produce"; section 6, "Clauses inside a step").

  @DCR-001
  Scenario: A typed Read hands the step the key as a plain Read does
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        tone: string "The tone of the greeting."
        Next_Step hello
      }

      Task_Agent hello "Greet {name} in a {tone} tone." {
        Read name: string "The name the greeting is for.", tone
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Good morning, Ada."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada", "tone": "formal"}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "hello" contains:
      """
      Greet Ada in a formal tone.
      """
    And that prompt contains:
      """
      State: {"name": "Ada", "tone": "formal"}
      """
    And its "result" is:
      """
      {"greeting": "Good morning, Ada."}
      """

  @DCR-002
  Scenario: A step writes every key of its Produce: after the keyword, after a comma and on a line of its own
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."
        Requires python 3.10

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Execute hello "Greet the person; say how the greeting sounds and how many words it has." {
        Read name
        Run_Script scripts/hello.py
        Produce greeting: string "The greeting.", mood: choice [warm, cold] "How the greeting sounds."
          words: integer "How many words the greeting has."
        Next_Step end
      }

      End "The greeting and what is known of it." {
        Read greeting, mood, words
      }
      """
    And the procedure "greet" has a script "scripts/hello.py" that prints {"greeting": "Good morning, Ada.", "mood": "warm", "words": 3}
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"greeting": "Good morning, Ada.", "mood": {"value": "warm"}, "words": 3}
      """

  @DCR-003
  Scenario: A key of a Produce written after a comma is checked by the gates like any other
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}; say how the greeting sounds and how many words it has." {
        Read name
        Produce greeting: string "The greeting.", mood: choice [warm, cold] "How the greeting sounds."
          words: integer "How many words the greeting has."
        Next_Step end
      }

      End "The greeting and what is known of it." {
        Read greeting, mood, words
      }
      """
    And a test agent that always answers step "hello" with:
      """
      {"greeting": "Good morning, Ada.", "mood": "lukewarm", "words": 3}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 2
    And the output contains "mood: 'lukewarm' is not one of the labels ['warm', 'cold']"
