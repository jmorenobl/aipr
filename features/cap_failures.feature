Feature: A run that fails at the cap of a loop says which loop, its cap and the count
  A loop's cap is enforced before the first pass for a For and for a fold: the
  list may not be longer than the cap, and loop_cap fails the run before any
  pass. For a Loop Until it is enforced at the head of each pass: Else_Fail, the
  default, fails the run at the cap with loop_cap, naming the loop, the cap and
  the count, and no step or pass, since none was under way; Else_Exit leaves the
  loop (AIP 0.9 runtime.md, "Loops", first paragraph; spec section 2.6, "The
  forms"). The loop's exit entry is in the trace with cap as its reason.
  aipr run exits with code 2 and prints the failure's code beside the reason;
  the run file keeps the failure whole, and aipr trace --json shows it under
  "failure": the code, a null step, the message, the loop, cap (the most passes
  or items the loop allows) and count (the passes that ran, or the items the
  list had). A run that did not fail has no "failure" and prints no "code".

  Background:
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket of a queue."

      Start "The queue." {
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
        Read replies
      }
      """
    And a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Check a draft and fix it until it passes."

      Start "The draft." {
        draft: string "The draft."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 2 {
        Task_Agent check "Check this draft: {draft}" {
          Read draft
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step fix
        }

        Task_Agent fix "Fix this draft: {draft}" {
          Read draft
          Produce draft: string "The fixed draft."
          Continue
        }

        Next_Step end
      }

      End "The draft and whether it passed." {
        Read draft, passed
      }
      """

  @CAP-001
  Scenario: A For over a list longer than its cap fails with loop_cap, and the failure names the loop, the cap and the count
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["one", "two", "three", "four"]}
      """
    Then the exit code is 2
    And the output is a JSON object whose "done" is false
    And its "failed_step" is "each"
    And its "code" is "loop_cap"
    And the test agent was never called
    When I get the JSON trace of that run
    Then the output is a JSON object whose "status" is "failed"
    And its "failure" is:
      """
      {"code": "loop_cap", "step": null, "message": "loop_cap: each has 4 items, At_Most 3", "loop": "each", "cap": 3, "count": 4}
      """

  @CAP-002
  Scenario: A fold over a list longer than its cap fails the same way
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Apply every note to a draft, one after another."

      Start "The draft and the notes." {
        draft: string "The draft."
        notes: list "The notes."
        Next_Step apply
      }

      Loop apply Over notes As note, At_Most 2 {
        Task_Agent edit "Apply this note to the draft: {note}" {
          Read draft, note
          Produce draft: string "The edited draft."
          Continue
        }

        Next_Step end
      }

      End "The edited draft." {
        Read draft
      }
      """
    When I run the procedure "notes" with inputs:
      """
      {"draft": "A draft.", "notes": ["shorter", "warmer", "kinder", "plainer"]}
      """
    Then the exit code is 2
    And its "code" is "loop_cap"
    And the test agent was never called
    When I get the JSON trace of that run
    Then its "failure" is:
      """
      {"code": "loop_cap", "step": null, "message": "loop_cap: apply has 4 items, At_Most 2", "loop": "apply", "cap": 2, "count": 4}
      """
    And its "state" is:
      """
      {"draft": "A draft.", "notes": ["shorter", "warmer", "kinder", "plainer"]}
      """

  @CAP-003
  Scenario: A list too long for a loop inside a pass fails the run at that loop, after the passes that finished
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "The queues." {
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
    And a test agent that always answers step "draft" with:
      """
      {"reply": "On it."}
      """
    When I run the procedure "queues" with inputs:
      """
      {"queues": [["one"], ["two", "three", "four"]]}
      """
    Then the exit code is 2
    And its "failed_step" is "each"
    And its "code" is "loop_cap"
    And the test agent was called 1 times for step "draft"
    When I trace that run
    Then the output contains these lines, one after another:
      """
      draft agent ok attempts=1 pass=1.1
      each loop ok iterations=1 reason=items pass=1
      each loop failed iterations=0 reason=cap pass=2
      """
    And the output does not contain "every loop"
    When I get the JSON trace of that run
    Then its "failure" is:
      """
      {"code": "loop_cap", "step": null, "message": "loop_cap: each has 3 items, At_Most 2", "loop": "each", "cap": 2, "count": 3}
      """

  @CAP-004
  Scenario: A Loop Until that reaches its cap fails with loop_cap, and the count is the passes that ran
    Given a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    And a test agent that always answers step "fix" with:
      """
      {"draft": "A fixed draft."}
      """
    When I run the procedure "polish" with inputs:
      """
      {"draft": "A draft."}
      """
    Then the exit code is 2
    And its "failed_step" is "revise"
    And its "code" is "loop_cap"
    And the test agent was called 2 times for step "fix"
    When I get the JSON trace of that run
    Then its "failure" is:
      """
      {"code": "loop_cap", "step": null, "message": "loop_cap: revise ran 2 passes, At_Most 2, and passed never held", "loop": "revise", "cap": 2, "count": 2}
      """

  @CAP-005
  Scenario: With Else_Exit the run goes on at the cap: no failure and no code
    Given a procedure folder "lenient" with procedure.aip:
      """
      Procedure lenient "Check a draft and fix it until it passes."

      Start "The draft." {
        draft: string "The draft."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 2, Else_Exit {
        Task_Agent check "Check this draft: {draft}" {
          Read draft
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step fix
        }

        Task_Agent fix "Fix this draft: {draft}" {
          Read draft
          Produce draft: string "The fixed draft."
          Continue
        }

        Next_Step end
      }

      End "The draft and whether it passed." {
        Read draft, passed
      }
      """
    And a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    And a test agent that always answers step "fix" with:
      """
      {"draft": "A fixed draft."}
      """
    When I run the procedure "lenient" with inputs:
      """
      {"draft": "A draft."}
      """
    Then the exit code is 0
    And the output is a JSON object without the key "code"
    And its "result" is:
      """
      {"draft": "A fixed draft.", "passed": {"value": false}}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object without the key "failure"
    And its "status" is "done"
