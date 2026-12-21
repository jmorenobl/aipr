Feature: The references of a Task_Agent are handed to the agent
  A Use item under references/ is a reference: a file the agent loads only when
  it needs it, written with "the description of when to load each" (AIP 0.9
  spec, section 6, "Clauses inside a step", the Use row; section 2.1, "Steps",
  the Task_Agent row: "a reference's description follows its path"). A task
  carries its references, each a path and a description
  (docs/language/runtime.md, "Pauses"); the agent loads one when it needs it, so
  aipr names them and does not insert their text. aipr launches the
  agent in the directory it was launched from, so the prompt names each
  reference by the path that opens it from there: the procedure folder as aipr
  was given it, then the path as written. An asset is handed over by its text
  and is not a reference. A description is not a template: only prompts and
  questions interpolate (docs/language/limitations.md, "No expressions").

  @RFR-001
  Scenario: The prompt names a reference by its path from the launch directory, with its description, and does not load it
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Use references/names.md "Only for a name you cannot pronounce."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/references/names.md" with:
      """
      Ada is said AY-da.
      """
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "hello" contains:
      """
      Say hello to Ada.
      State: {"name": "Ada"}
      References, files to read only if the task calls for them:
      - greet/references/names.md: Only for a name you cannot pronounce.
      Answer with one JSON object with these keys:
      - greeting: string The greeting.
      """
    And that prompt does not contain "AY-da"

  @RFR-002
  Scenario: References are listed in the order written, one without a description by its path alone, and an asset is not among them
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}. Tone: {assets[tone]}" {
        Read name
        Use references/titles.md "Only for a formal greeting.", assets/tone.md
        Reference references/names.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/references/titles.md" with:
      """
      Dr., Prof.
      """
    And a file "greet/references/names.md" with:
      """
      Ada is said AY-da.
      """
    And a file "greet/assets/tone.md" with:
      """
      Warm.
      """
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "hello" contains:
      """
      References, files to read only if the task calls for them:
      - greet/references/titles.md: Only for a formal greeting.
      - greet/references/names.md
      Answer with one JSON object with these keys:
      """
    And that prompt contains "Tone: Warm."
    And that prompt does not contain "assets/tone.md"

  @RFR-003
  Scenario: The path is the procedure folder as aipr was given it, then the path as written
    Given a procedure folder "work/greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Use references/names.md "Only for a name you cannot pronounce."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "work/greet/references/names.md" with:
      """
      Ada is said AY-da.
      """
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "work/greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "hello" contains "- work/greet/references/names.md: Only for a name you cannot pronounce."

  @RFR-004
  Scenario: The description of a reference is not a template
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Use references/names.md "Only when {name} or {nickname} is hard to say."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/references/names.md" with:
      """
      Ada is said AY-da.
      """
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "hello" contains "- greet/references/names.md: Only when {name} or {nickname} is hard to say."

  @RFR-005
  Scenario: A prompt sent again after a rejected answer names the references again
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Use references/names.md "Only for a name you cannot pronounce."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/references/names.md" with:
      """
      Ada is said AY-da.
      """
    And a test agent that answers step "hello" first with:
      """
      Hello, Ada.
      """
    And then with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And the second prompt for step "hello" contains "- greet/references/names.md: Only for a name you cannot pronounce."
    And that prompt contains "Your previous answer was rejected: the answer is not a JSON object"

  @RFR-006
  Scenario: A step with no reference gets no References line, and a script is handed none
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step shout
      }

      Execute shout "Upper-case the name." {
        Read name
        Run_Script scripts/shout.py
        Use references/names.md "Only for a name you cannot pronounce."
        Produce loud: string "The name in capitals."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {loud}. Tone: {assets[tone]}" {
        Read loud
        Use assets/tone.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And the procedure "greet" has a script "scripts/shout.py" that prints {"loud": "ADA"}
    And a file "greet/references/names.md" with:
      """
      Ada is said AY-da.
      """
    And a file "greet/assets/tone.md" with:
      """
      Warm.
      """
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Hello, ADA."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "hello" contains:
      """
      State: {"loud": "ADA"}
      Answer with one JSON object with these keys:
      """
    And that prompt does not contain "References"
    And the script "scripts/shout.py" received a JSON object whose "assets" is:
      """
      {}
      """

  @RFR-007
  Scenario: Of two assets of one step with the same name without extension, the last one written is the one handed
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}. Tone: {assets[tone]}" {
        Read name
        Use assets/tone.txt, assets/tone.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/assets/tone.txt" with:
      """
      Formal.
      """
    And a file "greet/assets/tone.md" with:
      """
      Warm.
      """
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "hello" contains "Say hello to Ada. Tone: Warm."
