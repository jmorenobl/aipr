Feature: Run a loop over a collected list or over the item of the loop around it
  The list of an Over is read when the run reaches the loop (AIP 0.9 spec,
  section 2.6, "The forms": "the run fails before the first pass if the list is
  longer than n"). It may be the list an earlier For collected, which is in the
  state once that For has exited, or the item of a loop around it, which the pass
  holds (section 2.6: a pass "may read the item"; loops nest). An item has no
  declared type, so the run is what finds out whether it is a list: when it is
  not, or when it is longer than the cap, the run fails at the loop that goes
  over it, before that loop's first pass (runtime.md, "Loops": "the list may not
  be longer than the cap; loop_cap fails the run before any pass").

  @LLR-001
  Scenario: A For over the item of the For around it runs one pass per element, and the outer For collects each inner list
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3, Collect replies Into answered {
        For each Over queue As ticket, At_Most 2, Collect reply Into replies {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The replies, queue by queue." {
        Read answered
      }
      """
    And a test agent that answers step "draft" first with:
      """
      {"reply": "reply one"}
      """
    And then with:
      """
      {"reply": "reply two"}
      """
    And then with:
      """
      {"reply": "reply three"}
      """
    When I run the procedure "queues" with inputs:
      """
      {"queues": [["ticket one", "ticket two"], ["ticket three"]]}
      """
    Then the exit code is 0
    And the test agent was called 3 times for step "draft"
    And prompt 1 the test agent received for step "draft" contains:
      """
      Reply to this ticket: ticket one
      """
    And prompt 3 the test agent received for step "draft" contains:
      """
      Reply to this ticket: ticket three
      """
    And its "result" is:
      """
      {"answered": [["reply one", "reply two"], ["reply three"]]}
      """

  @LLR-002
  Scenario: An item that is not a list fails the run at the loop that goes over it
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3, Collect replies Into answered {
        For each Over queue As ticket, At_Most 2, Collect reply Into replies {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The replies, queue by queue." {
        Read answered
      }
      """
    And a test agent that answers step "draft" first with:
      """
      {"reply": "reply one"}
      """
    When I run the procedure "queues" with inputs:
      """
      {"queues": [["ticket one"], "ticket two"]}
      """
    Then the exit code is 2
    And the test agent was called 1 times for step "draft"
    And the output is a JSON object whose "done" is false
    And its "failed_step" is "each"
    And its "reason" is "queue is not a list"

  @LLR-003
  Scenario: An item longer than the cap of the loop that goes over it fails the run before that loop's first pass
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3, Collect replies Into answered {
        For each Over queue As ticket, At_Most 2, Collect reply Into replies {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The replies, queue by queue." {
        Read answered
      }
      """
    And a test agent that answers step "draft" first with:
      """
      {"reply": "reply one"}
      """
    When I run the procedure "queues" with inputs:
      """
      {"queues": [["ticket one"], ["ticket two", "ticket three", "ticket four"]]}
      """
    Then the exit code is 2
    And the test agent was called 1 times for step "draft"
    And its "failed_step" is "each"
    And the output contains "loop_cap: each has 3 items, At_Most 2"

  @LLR-004
  Scenario: A Loop over the Into list of an earlier For takes one collected value per pass, in order
    Given a procedure folder "digest" with procedure.aip:
      """
      Procedure digest "Reply to every ticket, then fold the replies into one summary."

      Start "Input." {
        tickets: list "The tickets."
        summary: string "The summary to start from."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step fold
      }

      Loop fold Over replies As sent, At_Most 5 {
        Task_Agent add "Add this reply to the summary: {sent}" {
          Read summary, sent
          Produce summary: string "The summary so far."
          Continue
        }

        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And a test agent that answers step "draft" first with:
      """
      {"reply": "reply one"}
      """
    And then with:
      """
      {"reply": "reply two"}
      """
    And a test agent that answers step "add" first with:
      """
      {"summary": "one"}
      """
    And then with:
      """
      {"summary": "one and two"}
      """
    When I run the procedure "digest" with inputs:
      """
      {"tickets": ["ticket one", "ticket two"], "summary": ""}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "add"
    And prompt 1 the test agent received for step "add" contains:
      """
      Add this reply to the summary: reply one
      """
    And prompt 2 the test agent received for step "add" contains:
      """
      Add this reply to the summary: reply two
      """
    And its "result" is:
      """
      {"summary": "one and two"}
      """
