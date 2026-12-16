Feature: A file that is not UTF-8 text is refused with a diagnostic, never with a traceback
  procedure.aip is one file, UTF-8 (AIP 0.9 spec, section 2.1): one that is not
  does not parse, a syntax_error (section 2.2, table of codes) on the line of
  the first byte that is not UTF-8. The files under assets/, references/ and
  scripts/ are carried as bytes (section 3, "the files"), so a file of any
  bytes is valid AIP. The runtime hands an asset on as text: by its stem in
  the JSON object on a script's stdin and at {assets[stem]} in a prompt, and
  the prompt file is the prompt (runtime.md, "Steps", Execute and Task_Agent).
  The spec does not say what a script or an agent is handed for bytes that are
  no text, so aipr does not run such a procedure: a prompt file or an asset
  that is not UTF-8 is unsupported, aipr's code for valid AIP it does not run
  yet, on the line of the clause that names the file, at validate and before
  any step of a run. A reference is named to the agent by its path and a
  script is launched: aipr reads neither, and they may hold any bytes
  (features/references_run.feature). aipr.toml is TOML, which is UTF-8: one
  that is not is the syntax_error of an aipr.toml that is not valid TOML.

  @TXT-001
  Scenario: A prompt file that is not UTF-8 is unsupported at the line of its Prompt
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello." {
        Read name
        Prompt assets/hello.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/assets/hello.md" encoded in Latin-1 with:
      """
      Greet {name} at the café.
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error unsupported: assets/hello.md is the Prompt of hello but it is not UTF-8 text: aipr reads a prompt file and an asset as text"

  @TXT-002
  Scenario: A run refuses an asset that is not UTF-8 before any step: the script is not launched
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Shout a name."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step shout
      }

      Execute shout "Upper-case the name." {
        Read name
        Run_Script scripts/shout.py
        Use assets/names.txt
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }
      """
    And the procedure "shout" has a script "scripts/shout.py" that prints {"loud": "ADA"}
    And a file "shout/assets/names.txt" encoded in Latin-1 with:
      """
      José
      """
    When I run the procedure "shout" with inputs:
      """
      {"name": "ada"}
      """
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error unsupported: assets/names.txt is used in shout but it is not UTF-8 text: aipr reads a prompt file and an asset as text"

  @TXT-003
  Scenario: A procedure.aip that is not UTF-8 is a syntax_error at the line of the first byte that is not
    Given a file "greet/procedure.aip" encoded in Latin-1 with:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name, such as José."
        Next_Step end
      }

      End "The name." {
        Read name
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:4: error syntax_error: expected UTF-8 text, got the byte 0xe9"

  @TXT-004
  Scenario: An aipr.toml that is not UTF-8 is a syntax_error of aipr.toml
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/aipr.toml" encoded in Latin-1 with:
      """
      # The gates of the café.
      [steps.hello]
      max_attempts = 2
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "aipr.toml: error syntax_error: expected UTF-8 text, got the byte 0xe9"

  @TXT-005
  Scenario: A reference that is not UTF-8 is still named to the agent: aipr does not read it
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Use references/names.txt "How each name is spelled."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/references/names.txt" encoded in Latin-1 with:
      """
      José
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"greeting": "Hello, Ada."}
      """
    And the prompt the test agent received for step "hello" contains "- greet/references/names.txt: How each name is spelled."
