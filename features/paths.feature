Feature: A keyword where the path of Run_Script or Prompt goes is a syntax_error that expects the path
  Run_Script <path> names the script of an Execute and Prompt <path> the prompt
  file of a Task_Agent (AIP 0.9 spec, section 6, "Clauses inside a step"): each
  takes one path. A file of a program lives under assets/, references/ or
  scripts/ (section 2, "The program"), so no path is a bare keyword, and
  keywords are read in any case and by their aliases (section 2.1). When the
  word after Run_Script or Prompt spells a keyword or an alias, in any case,
  the path is missing: a syntax_error (section 2.2: the file does not parse) on
  the line of the clause, "expected a path after '<clause>', got '<word>'",
  the clause by its canonical name. Before, the keyword was taken as the path
  and the error fell on the next line, about something else. A word that is
  no keyword is still a path, and missing_file judges it
  (features/resources.feature).

  @PTH-001
  Scenario: Run_Script followed by Produce expects a path, on the line of the Run_Script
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
        Run_Script
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }
      """
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error syntax_error: expected a path after 'Run_Script', got 'Produce'"

  @PTH-002
  Scenario: Run_Script followed by Next_Step expects a path, and the step is not reported as unclosed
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
        Run_Script
        Next_Step end
      }

      End "Result." {
        Read name
      }
      """
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error syntax_error: expected a path after 'Run_Script', got 'Next_Step'"
    And the output does not contain "unclosed_step"

  @PTH-003
  Scenario: The alias Run followed by a keyword in lower case expects a path too, and names Run_Script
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
        run
        produce loud: string "The name in capitals."
        next_step end
      }

      End "Result." {
        Read loud
      }
      """
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error syntax_error: expected a path after 'Run_Script', got 'produce'"

  @PTH-004
  Scenario: Prompt followed by Produce expects a path, on the line of the Prompt
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello." {
        Read name
        Prompt
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: expected a path after 'Prompt', got 'Produce'"
