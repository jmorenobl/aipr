Feature: Validate For loops
  For <name> Over <list> As <item>, At_Most <n> [, Collect <key> Into <list>]
  runs independent passes over a list, one per item. A pass reads the item and
  what existed before the loop; what it writes is gone when the loop exits,
  except the key Collect gathers, one value per pass, into a new list. For_Each
  is an alias of For.

  @FOR-001
  Scenario: A For loop that collects one key from every pass is valid
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, then summarize the replies."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step summarize
      }

      Task_Agent summarize "Summarize the replies." {
        Read replies
        Produce summary: string "The summary."
        Next_Step end
      }

      End "The replies and their summary." {
        Read summary, replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 4 steps"

  @FOR-002
  Scenario: A For loop without Collect is valid
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3 {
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
    Then the exit code is 0
    And the output contains "ok batch: 3 steps"

  @FOR-003
  Scenario: For_Each is an alias of For, and Collect may come before At_Most
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For_Each each Over tickets As ticket, Collect reply Into replies, At_Most 3 {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 3 steps"

  @FOR-004
  Scenario: A For loop without At_Most has no cap
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error missing_cap"

  @FOR-005
  Scenario: A For loop with At_Most 0 has no cap
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 0, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error missing_cap"

  @FOR-006
  Scenario: A For loop takes no Else_Exit
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Else_Exit {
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
    And the output contains "procedure.aip:8: error syntax_error"

  @FOR-007
  Scenario: A key a For pass writes is not available after the loop
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, then use the last reply."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step close
      }

      Task_Agent close "Close with the last reply." {
        Read reply
        Produce summary: string "The summary."
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "procedure.aip:19: error unavailable_key: reply"

  @FOR-008
  Scenario: End cannot read a key a For pass writes either
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read reply, replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "procedure.aip:19: error unavailable_key: reply"
    And the output does not contain "unavailable_key: replies"

  @FOR-009
  Scenario: Collect names a key that no step of the body produces
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect answer Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error unknown_key: answer"

  @FOR-010
  Scenario: Every pass must produce the key Collect gathers
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket that is not spam."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent classify "Is this ticket spam? {ticket}" {
          Read ticket
          Produce kind: choice [spam, real] "The kind of ticket."
          Next_Step by_kind
        }

        Route On by_kind "Skip spam." {
          Read kind
          spam -> Continue
          real -> draft
        }

        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error unavailable_key: reply"

  @FOR-011
  Scenario: Collect cannot gather into a key that already has a producer
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        replies: list "Earlier replies."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error duplicate_producer"

  @FOR-012
  Scenario: Collect cannot gather into the name of the item
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into ticket {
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
    And the output contains "procedure.aip:8: error duplicate_producer"

  @FOR-013
  Scenario: The collected list has one producer, so no step after the loop may write it
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, then reply again."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step again
      }

      Task_Agent again "Reply to every ticket again." {
        Read tickets
        Produce replies: list "The new replies."
        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "procedure.aip:20: error duplicate_producer"

  @FOR-014
  Scenario: A pass cannot read the list its loop is collecting
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, looking at the replies so far."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket, replies
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "procedure.aip:10: error unavailable_key: replies"

  @FOR-015
  Scenario: The item of a For loop is not a key after the loop
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, then close the last one."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step close
      }

      Task_Agent close "Close the last ticket." {
        Read ticket, replies
        Produce summary: string "The summary."
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "procedure.aip:19: error unknown_key: ticket"

  @FOR-016
  Scenario: A loop inside a For loop is reported as unsupported
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Polish a reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Loop polish 2 Times {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "error unsupported"

  @FOR-017
  Scenario: A For loop inside another loop is reported as unsupported
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, twice."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step twice
      }

      Loop twice 2 Times {
        For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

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
    And the output contains "error unsupported"

  @FOR-018
  Scenario: A key that existed before a For loop is still available after it, even if the passes rewrite it
    Given a procedure folder "annotate" with procedure.aip:
      """
      Procedure annotate "Extend the same starting note for each ticket, then file it."

      Start "Input." {
        tickets: list "The tickets."
        note: string "The starting note."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect note Into notes {
        Task_Agent extend "Extend this note for {ticket}: {note}" {
          Read ticket, note
          Produce note: string "The extended note."
          Continue
        }

        Next_Step file
      }

      Task_Agent file "File the starting note with the extended ones." {
        Read note, notes
        Produce filed: string "Where they were filed."
        Next_Step end
      }

      End "Where the notes were filed." {
        Read filed
      }
      """
    When I run "aipr validate annotate"
    Then the exit code is 0
    And the output contains "ok annotate: 4 steps"
