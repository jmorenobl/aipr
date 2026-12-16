Feature: Command says how an Execute launches its script
  An Execute names its script with Run_Script, "launched with the interpreter
  from Requires", and Command "<...>" "overrides how the script is launched"
  (AIP 0.9 spec, section 6, "Clauses inside a step", the Run_Script and Command
  rows). The spec says no more, so docs/interpretations.md records what aipr
  takes it to mean. Command is a clause of Execute and takes one string, or the
  name of one (section 2.1, "Names for long strings"). It does not replace
  Run_Script: an Execute without one is missing_clause (section 2.2, table of
  codes). aipr runs python scripts only (features/requires.feature), so the one
  launch it supports is python, the step's own script, and then the arguments
  the Command adds; any other command is unsupported, aipr's code for what it
  does not run yet. The string is split into words as a shell would split it and
  no shell ever reads it; a string that cannot be split, or holds no word, does
  not parse (syntax_error).

  @CMD-001
  Scenario: A Command after a Use is read as a clause, not as the description of the Use item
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
        Command "python scripts/shout.py --times 2"
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }
      """
    And the procedure "shout" has a script "scripts/shout.py" that prints {"loud": "ADA"}
    And a file "shout/assets/config.json" with:
      """
      {"shout": true}
      """
    When I run "aipr validate shout"
    Then the exit code is 0
    And the output contains "ok shout: 3 steps"

  @CMD-002
  Scenario: The command may be a named string, and the keyword is read in any case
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
        COMMAND launch
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }

      launch = "python scripts/shout.py --times 2"
      """
    And the procedure "shout" has a script "scripts/shout.py" that prints {"loud": "ADA"}
    When I run "aipr validate shout"
    Then the exit code is 0
    And the output contains "ok shout: 3 steps"

  @CMD-003
  Scenario: Command may come before Run_Script, and may add no argument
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
        command "python scripts/shout.py"
        Run_Script scripts/shout.py
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }
      """
    And the procedure "shout" has a script "scripts/shout.py" that prints {"loud": "ADA"}
    When I run "aipr validate shout"
    Then the exit code is 0
    And the output contains "ok shout: 3 steps"

  @CMD-004
  Scenario: An Execute with a Command and no Run_Script is missing_clause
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
        Command "python scripts/shout.py --times 2"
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
    And the output contains the line "procedure.aip:9: error missing_clause: Execute shout has no Run_Script"

  @CMD-005
  Scenario: A Command that starts another program is unsupported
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
        Command "node scripts/shout.py"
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
    And the output contains the line "procedure.aip:12: error unsupported: the Command of shout starts with 'node scripts/shout.py': aipr launches a script only as 'python scripts/shout.py', followed by its arguments"

  @CMD-006
  Scenario: A Command that starts python3 is unsupported: the word is python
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
        Command "python3 scripts/shout.py --times 2"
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
    And the output contains the line "procedure.aip:12: error unsupported: the Command of shout starts with 'python3 scripts/shout.py': aipr launches a script only as 'python scripts/shout.py', followed by its arguments"

  @CMD-007
  Scenario: A Command that launches a file other than the Run_Script is unsupported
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
        Command "python scripts/other.py scripts/shout.py"
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }
      """
    And the procedure "shout" has a script "scripts/shout.py" that prints {"loud": "ADA"}
    And a file "shout/scripts/other.py" with:
      """
      print('{"loud": "OTHER"}')
      """
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error unsupported: the Command of shout starts with 'python scripts/other.py': aipr launches a script only as 'python scripts/shout.py', followed by its arguments"

  @CMD-008
  Scenario: An option of the interpreter before the script is unsupported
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
        Command "python -u scripts/shout.py"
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
    And the output contains the line "procedure.aip:12: error unsupported: the Command of shout starts with 'python -u': aipr launches a script only as 'python scripts/shout.py', followed by its arguments"

  @CMD-009
  Scenario: A Command of python alone is unsupported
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
        Command "python"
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
    And the output contains the line "procedure.aip:12: error unsupported: the Command of shout starts with 'python': aipr launches a script only as 'python scripts/shout.py', followed by its arguments"

  @CMD-010
  Scenario: A Command whose quotes do not close is a syntax_error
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
        Command "python scripts/shout.py 'two words"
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
    And the output contains the line "procedure.aip:12: error syntax_error: the Command of shout does not split into words; check its quotes"

  @CMD-011
  Scenario: A Command with no word in it is a syntax_error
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
        Command "  "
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
    And the output contains the line "procedure.aip:12: error syntax_error: the Command of shout is empty; write the command line"

  @CMD-012
  Scenario: Command with no string after it is a syntax_error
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
        Command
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
    And the output contains the line "procedure.aip:12: error syntax_error: expected a string after 'Command', got 'Produce'"

  @CMD-013
  Scenario: A Command given by a name no named string has is unknown_name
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
        Command launch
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
    And the output contains the line "procedure.aip:12: error unknown_name: launch is used where a string goes, but no named string has that name"

  @CMD-014
  Scenario: Command is not a clause of a Task_Agent
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Command "python scripts/hello.py"
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: 'Command' is not a clause of Task_Agent, which takes Read, Prompt, Use, Produce, Next_Step and Continue"

  @CMD-015
  Scenario: A key and a step may be called command
    Given a procedure folder "relay" with procedure.aip:
      """
      Procedure relay "Pass a command on."
        Requires python 3.10

      Start "Input." {
        command: string "What to pass on."
        Next_Step command
      }

      Execute command "Pass it on." {
        Read command
        Run_Script scripts/relay.py
        Command "python scripts/relay.py command"
        Produce relayed: string "What was passed on."
        Next_Step end
      }

      End "Result." {
        Read command, relayed
      }
      """
    And the procedure "relay" has a script "scripts/relay.py" that prints {"relayed": "go"}
    When I run "aipr validate relay"
    Then the exit code is 0
    And the output contains "ok relay: 3 steps"
