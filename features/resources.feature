Feature: Every file a procedure names exists under assets/, references/ or scripts/
  A program is a folder: procedure.aip beside assets/, references/ and scripts/,
  the three directories the bundle carries (AIP 0.9 spec, section 2, "The
  program"). Every script, asset and reference a step names exists on disk under
  one of them (section 2.2, "Resources"), and a Run_Script, Prompt or Use path
  that is outside the three directories or does not exist is missing_file
  (section 2.2, table of codes), reported against its source line like every
  diagnostic (section 2.2, first paragraph). The directory is not tied to the
  clause: the spec asks only that the file is under one of the three.

  @RES-001
  Scenario: A script that does not exist is missing_file at the line of its Run_Script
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
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }
      """
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error missing_file: scripts/shout.py is the Run_Script of shout but the file does not exist"

  @RES-002
  Scenario: A prompt file that does not exist is missing_file at the line of its Prompt, with the path as written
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
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_file: assets/hello.md is the Prompt of hello but the file does not exist"

  @RES-003
  Scenario: A missing asset on the second line of a wrapped Use is missing_file at the line of the Use
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Use assets/policy.md,
          assets/tone.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/assets/policy.md" with:
      """
      Be brief.
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_file: assets/tone.md is used in hello but the file does not exist"

  @RES-004
  Scenario: A reference that does not exist is missing_file
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Use references/help.md "Only for names you cannot pronounce."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_file: references/help.md is used in hello but the file does not exist"

  @RES-005
  Scenario: A missing asset of an Execute is missing_file at the line of its Use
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
        Use assets/config.json
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }
      """
    And the procedure "shout" has a script "scripts/shout.py" that prints {"loud": "ADA"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error missing_file: assets/config.json is used in shout but the file does not exist"

  @RES-006
  Scenario: A script that exists outside the three directories is missing_file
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
        Run_Script tools/shout.py
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }
      """
    And the procedure "shout" has a script "tools/shout.py" that prints {"loud": "ADA"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error missing_file: tools/shout.py is the Run_Script of shout but it is outside assets/, references/ and scripts/"

  @RES-007
  Scenario: A prompt file at the root of the folder is missing_file
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet someone." {
        Read name
        Prompt hello.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/hello.md" with:
      """
      Greet {name}.
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_file: hello.md is the Prompt of hello but it is outside assets/, references/ and scripts/"

  @RES-008
  Scenario: A Use of a file in another directory of the folder is missing_file
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Use assets/policy.md, notes/tone.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/assets/policy.md" with:
      """
      Be brief.
      """
    And a file "greet/notes/tone.md" with:
      """
      Be warm.
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_file: notes/tone.md is used in hello but it is outside assets/, references/ and scripts/"

  @RES-009
  Scenario: A path that climbs out of a resource directory is outside the three directories
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Use assets/../procedure.aip
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_file: assets/../procedure.aip is used in hello but it is outside assets/, references/ and scripts/"
    And the output does not contain "unsafe_path"

  @RES-010
  Scenario: An absolute prompt path is outside the three directories
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet someone." {
        Read name
        Prompt /no/such/hello.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_file: /no/such/hello.md is the Prompt of hello but it is outside assets/, references/ and scripts/"
    And the output does not contain "unsafe_path"

  @RES-011
  Scenario: With two files missing, only the first in the file is reported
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
        Use assets/policy.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_file: assets/hello.md is the Prompt of hello but the file does not exist"
    And the output does not contain "assets/policy.md"

  @RES-012
  Scenario: A file under any of the three directories is accepted, whatever clause names it
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Shout a name and greet it."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step shout
      }

      Execute shout "Upper-case the name." {
        Read name
        Run_Script assets/shout.py
        Use references/config.json
        Produce loud: string "The name in capitals."
        Next_Step hello
      }

      Task_Agent hello "Greet someone." {
        Read loud
        Prompt references/hello.md
        Use scripts/notes.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And the procedure "shout" has a script "assets/shout.py" that prints {"loud": "ADA"}
    And a file "shout/references/config.json" with:
      """
      {"shout": true}
      """
    And a file "shout/references/hello.md" with:
      """
      Greet {loud}.
      """
    And a file "shout/scripts/notes.md" with:
      """
      Notes.
      """
    When I run "aipr validate shout"
    Then the exit code is 0
    And the output contains "ok shout: 4 steps"

  @RES-013
  Scenario: With a Use above the Prompt, the Use is the first
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet someone." {
        Read name
        Use assets/policy.md
        Prompt assets/hello.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_file: assets/policy.md is used in hello but the file does not exist"
    And the output does not contain "assets/hello.md"
