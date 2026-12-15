Feature: Strings at run time
  A double-quoted string may span lines, and \", \\, \n and \t are its escapes; a
  triple-quoted string may span lines too and has no escapes: what is written is what
  it says (AIP 0.9 spec, section 2.1, "Strings"). aipr reads escapes from left to
  right, keeps any other backslash as written, with the character after it, and keeps
  the line breaks and indentation of a string as written. {key} is interpolated on the
  decoded text. Every string is read this way: a step's description, a question, a
  criterion, the description of a key or of a reference, and a named string. A named
  string, <name> = "...", is used where a string would be written, also when it is
  defined further down the file ("Names for long strings").

  @PAR-015
  Scenario: A double-quoted string that spans two lines keeps the line break and the indentation as written
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Line one,
        line two for {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "prompt":
      """
      "Line one,\n  line two for Ada."
      """

  @PAR-016
  Scenario: Lines inside a string that look like clauses, braces or comments are text
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}.
      }
      Next_Step nowhere
      # not a comment
      a, b -> c" {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "prompt":
      """
      "Greet Ada.\n}\nNext_Step nowhere\n# not a comment\na, b -> c"
      """

  @PAR-017
  Scenario: The escapes of a double-quoted string are read from left to right
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say \"hi\"\tto {name}.\nKeep C:\\new\\tmp" {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "prompt":
      """
      "Say \"hi\"\tto Ada.\nKeep C:\\new\\tmp"
      """

  @PAR-018
  Scenario: A backslash that starts no escape stays as written, and an escaped backslash is one backslash
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Match \d+ or \q, 100\% sure, {name}, in C:\\" {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "prompt":
      """
      "Match \\d+ or \\q, 100\\% sure, Ada, in C:\\"
      """

  @PAR-019
  Scenario: A triple-quoted description is taken as written, quotes, backslashes, line breaks and indentation included
    Given a procedure folder "hello" with procedure.aip:
      ```
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello """
        Say "hi" to {name}.
          Keep \n and \\ as written.""" {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      ```
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "prompt":
      """
      "\n  Say \"hi\" to Ada.\n    Keep \\n and \\\\ as written."
      """

  @PAR-020
  Scenario: An empty double-quoted string and an empty triple-quoted string are strings
    Given a procedure folder "hello" with procedure.aip:
      ```
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello """""" {
        Read name
        Produce greeting: string ""
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      ```
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "prompt":
      """
      ""
      """

  @PAR-021
  Scenario: The description of a produced key and of a reference keep their escaped quotes and their commas
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Use references/help.md "Plans, \"pro\" ones, and refunds."
        Produce greeting: string "The greeting, \"warm\", short."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "hello/references/help.md" with:
      """
      Help.
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "references":
      """
      [{"path": "references/help.md", "description": "Plans, \"pro\" ones, and refunds."}]
      """
    And prompt 1 the test agent received for step "hello" contains:
      """
      - greeting: string The greeting, "warm", short.
      """

  @PAR-022
  Scenario: A question and a criterion that span lines and use escapes reach the decision model decoded
    Given a procedure folder "classify" with procedure.aip:
      """
      Procedure classify "Classify a customer message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "How does the customer sound?
          Answer \"angry\" only if they shout."
            angry: "Shouting,\tthreats or\nCAPITALS."
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    And the procedure "classify" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.9, "calm": 0.1}, "confidence": 0.8}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And request 1 to the test decision model is:
      """
      {
        "model": "d3",
        "state": {"message": "I was charged twice!"},
        "questions": {
          "tone": {"type": "choice", "instructions": "How does the customer sound?\n    Answer \"angry\" only if they shout.", "criteria": {"angry": "Shouting,\tthreats or\nCAPITALS.", "calm": "calm"}}
        }
      }
      """

  @PAR-023
  Scenario: A named string written over three lines below the step that uses it is that step's description, decoded
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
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

      greet_text
        =
        "Say \"hello\" to {name}.\tNow."
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "prompt":
      """
      "Say \"hello\" to Ada.\tNow."
      """

  @PAR-024
  Scenario: A triple-quoted named string is taken as written, and a comment may follow it
    Given a procedure folder "hello" with procedure.aip:
      ```
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      greet_text = """Say "hello" to {name}.
      }
      Keep \n as written.""" # the greeting

      Task_Agent hello greet_text {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      ```
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "prompt":
      """
      "Say \"hello\" to Ada.\n}\nKeep \\n as written."
      """

  @PAR-025
  Scenario: A named string above the header is used and decoded, and the header clauses after Procedure still count
    Given a procedure folder "hello" with procedure.aip:
      """
      greet_text = "Say \"hello\" to {name}."

      Procedure hello "Greet someone."
        Use_When "Someone needs a greeting."

      Start "Input." {
        name: string "A name."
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
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "prompt":
      """
      "Say \"hello\" to Ada."
      """

  @PAR-026
  Scenario: A named string defined below may be the description of an input and of a produced key
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string name_text
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string greeting_text
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }

      name_text = "A name."
      greeting_text = "The greeting, \"warm\"."
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "hello" contains:
      """
      Greet Ada.
      State: {"name": "Ada"}
      Answer with one JSON object with these keys:
      - greeting: string The greeting, "warm".
      """
