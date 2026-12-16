Feature: A loop header that is none of the spec's forms is a syntax_error, and a cap of 0 says so
  A loop header has four forms and no other (AIP 0.9 spec, section 2.6, "The
  forms"; section 6, "Loops"): `For <name> Over <list> As <item>, At_Most <n>
  [, Collect <key> Into <list>]`, `Loop <name> Until <condition>, At_Most <n>
  [, Else_Fail | Else_Exit]`, `Loop <name> <n> Times` and `Loop <name> Over <list>
  As <item>, At_Most <n>`. "The header's clauses come before the brace, separated
  by commas." Anything else is text that does not parse: a syntax_error whose
  message names what was expected (section 2.2, the table of codes), on the line
  of the loop word. aipr supports every form, so no loop header is unsupported.
  Every loop has a cap: a loop "without At_Most (or a cap below 1)" is
  missing_cap (section 2.2), and the message tells a cap of 0 from no cap at all.

  @LHD-001
  Scenario: A Loop header that is none of the three forms is a syntax_error on the loop's line, not unsupported
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish While ready {
        Task_Agent improve "Improve the draft and say whether it is ready." {
          Read draft
          Produce draft: string "The improved draft."
          Produce ready: true_or_false "Whether it is ready."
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
    And the output contains the line "procedure.aip:8: error syntax_error: expected 'Until', 'Over' or '<n> Times' after 'Loop polish', got 'While'"
    And the output does not contain "unsupported"

  @LHD-002
  Scenario: A Loop with nothing between its name and the brace is a syntax_error
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish {
        Task_Agent improve "Improve the draft and say whether it is ready." {
          Read draft
          Produce draft: string "The improved draft."
          Produce ready: true_or_false "Whether it is ready."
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
    And the output contains the line "procedure.aip:8: error syntax_error: expected 'Until', 'Over' or '<n> Times' after 'Loop polish', got '{'"
    And the output does not contain "unsupported"

  @LHD-003
  Scenario: Times before the count is a syntax_error: the count comes first
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish Times 3 {
        Task_Agent improve "Improve the draft and say whether it is ready." {
          Read draft
          Produce draft: string "The improved draft."
          Produce ready: true_or_false "Whether it is ready."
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
    And the output contains the line "procedure.aip:8: error syntax_error: expected 'Until', 'Over' or '<n> Times' after 'Loop polish', got 'Times'"
    And the output does not contain "unsupported"

  @LHD-004
  Scenario: A For that counts its passes is a syntax_error: a For goes Over a list
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each 3 Times {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error syntax_error: expected 'Over' after 'For each', got '3'"
    And the output does not contain "unsupported"

  @LHD-005
  Scenario: A For with an Until is a syntax_error, and the message writes For_Each as For
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For_Each each Until done, At_Most 3 {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error syntax_error: expected 'Over' after 'For each', got 'Until'"
    And the output does not contain "unsupported"

  @LHD-006
  Scenario: A word that is no option of a For is a syntax_error that names the options of a For
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Shuffle yes {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error syntax_error: expected 'At_Most' or 'Collect' after ',', got 'Shuffle'"
    And the output does not contain "unsupported"

  @LHD-007
  Scenario: A word that is no option of a Loop Until is a syntax_error that names the options of a Loop Until
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3, Quickly {
        Task_Agent improve "Improve the draft and say whether it is ready." {
          Read draft
          Produce draft: string "The improved draft."
          Produce ready: true_or_false "Whether it is ready."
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
    And the output contains the line "procedure.aip:8: error syntax_error: expected 'At_Most', 'Else_Fail' or 'Else_Exit' after ',', got 'Quickly'"
    And the output does not contain "unsupported"

  @LHD-008
  Scenario: Collect on a Loop Over is a syntax_error: only a For collects
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      Loop each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error syntax_error: expected 'At_Most' after ',', got 'Collect'"
    And the output does not contain "unsupported"

  @LHD-009
  Scenario: An Until after a count is a syntax_error: a counted loop has no Until
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 3 Times, Until ready {
        Task_Agent improve "Improve the draft and say whether it is ready." {
          Read draft
          Produce draft: string "The improved draft."
          Produce ready: true_or_false "Whether it is ready."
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
    And the output contains the line "procedure.aip:8: error syntax_error: expected 'At_Most' after ',', got 'Until'"
    And the output does not contain "unsupported"

  @LHD-010
  Scenario: Two header clauses with no comma between them are a syntax_error, not a missing cap
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket At_Most 3 {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error syntax_error: expected ',' or '{' after 'ticket', got 'At_Most'"
    And the output does not contain "missing_cap"
    And the output does not contain "unsupported"

  @LHD-011
  Scenario: A comma with no clause after it is a syntax_error
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3, {
        Task_Agent improve "Improve the draft and say whether it is ready." {
          Read draft
          Produce draft: string "The improved draft."
          Produce ready: true_or_false "Whether it is ready."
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
    And the output contains the line "procedure.aip:8: error syntax_error: expected 'At_Most', 'Else_Fail' or 'Else_Exit' after ',', got '{'"
    And the output does not contain "unsupported"

  @LHD-012
  Scenario: A header that wraps and is written in lower case is reported on the line of its loop word, which the message writes as Loop
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      loop polish
        while ready {
        Task_Agent improve "Improve the draft and say whether it is ready." {
          Read draft
          Produce draft: string "The improved draft."
          Produce ready: true_or_false "Whether it is ready."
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
    And the output contains the line "procedure.aip:8: error syntax_error: expected 'Until', 'Over' or '<n> Times' after 'Loop polish', got 'while'"
    And the output does not contain "unsupported"

  @LHD-013
  Scenario: At_Most 0 on a For is missing_cap, and the message says the cap is at least 1
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 0 {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error missing_cap: For each has At_Most 0, and a cap is at least 1"
    And the output does not contain "needs At_Most"

  @LHD-014
  Scenario: At_Most 0 on a Loop Until is missing_cap, and the message says the cap is at least 1
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 0, Else_Exit {
        Task_Agent improve "Improve the draft and say whether it is ready." {
          Read draft
          Produce draft: string "The improved draft."
          Produce ready: true_or_false "Whether it is ready."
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
    And the output contains the line "procedure.aip:8: error missing_cap: Loop polish has At_Most 0, and a cap is at least 1"
    And the output does not contain "needs At_Most"

  @LHD-015
  Scenario: A Loop of 0 Times keeps its own missing_cap message
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 0 Times {
        Task_Agent improve "Improve the draft and say whether it is ready." {
          Read draft
          Produce draft: string "The improved draft."
          Produce ready: true_or_false "Whether it is ready."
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
    And the output contains the line "procedure.aip:8: error missing_cap: a Loop needs at least one pass"
    And the output does not contain "At_Most"
