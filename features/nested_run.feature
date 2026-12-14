Feature: Run nested loops
  A pass of the outer loop runs the inner loop from its head, as the run reaches
  it. Each line of the trace inside loops carries the pass of every loop around
  it, outermost first (pass=2.1), and the prompt of an agent names every loop it
  runs in. An outer Until is checked when a step of its own body produces the
  answer, or when an inner loop exits having produced it: never in the middle of
  an inner loop.

  Background:
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Improve a draft twice per round, for two rounds."

      Start "Input." {
        draft: string "The draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner 2 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """

  @NSR-001
  Scenario: Each trace line inside nested loops carries the pass of every loop around it
    Given a test agent that always answers step "improve" with:
      """
      {"draft": "better"}
      """
    And I have run the procedure "rounds" with inputs:
      """
      {"draft": "v0"}
      """
    When I trace that run
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      start start ok attempts=1
      improve agent ok attempts=1 pass=1.1
      improve agent ok attempts=1 pass=1.2
      inner loop ok iterations=2 reason=times pass=1
      improve agent ok attempts=1 pass=2.1
      improve agent ok attempts=1 pass=2.2
      inner loop ok iterations=2 reason=times pass=2
      outer loop ok iterations=2 reason=times
      end end ok attempts=1
      """

  @NSR-002
  Scenario: A run file entry inside nested loops lists the pass of every loop, outermost first
    Given a test agent that always answers step "improve" with:
      """
      {"draft": "better"}
      """
    And I have run the procedure "rounds" with inputs:
      """
      {"draft": "v0"}
      """
    When I get the JSON trace of that run
    Then the value at "trace.2.step" is "improve"
    And the value at "trace.2.pass" is 2
    And the value at "trace.2.passes" is:
      """
      [{"loop": "outer", "pass": 1}, {"loop": "inner", "pass": 2}]
      """
    And the value at "trace.3.step" is "inner"
    And the value at "trace.3.pass" is 1
    And the value at "trace.3.passes" is:
      """
      [{"loop": "outer", "pass": 1}]
      """
    And the value at "trace.7.step" is "outer"
    And the value at "trace.7" has no key "pass"
    And the value at "trace.7" has no key "passes"

  @NSR-003
  Scenario: A run file entry inside one loop lists that loop's pass too
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And a test agent that always answers step "improve" with:
      """
      {"draft": "better"}
      """
    And I have run the procedure "tidy" with inputs:
      """
      {"draft": "v0"}
      """
    When I get the JSON trace of that run
    Then the value at "trace.2.passes" is:
      """
      [{"loop": "polish", "pass": 2}]
      """
    And the value at "trace.3" has no key "passes"

  @NSR-004
  Scenario: The prompt names every loop the step runs in, each followed by its last-pass line when it applies
    Given a test agent that always answers step "improve" with:
      """
      {"draft": "better"}
      """
    When I run the procedure "rounds" with inputs:
      """
      {"draft": "v0"}
      """
    Then the exit code is 0
    And prompt 2 the test agent received for step "improve" contains:
      """
      Step: improve
      Loop outer: pass 1 of 2
      Loop inner: pass 2 of 2
      This is the last pass: no pass follows it.
      Improve the draft.
      """
    And prompt 3 the test agent received for step "improve" contains:
      """
      Step: improve
      Loop outer: pass 2 of 2
      This is the last pass: no pass follows it.
      Loop inner: pass 1 of 2
      Improve the draft.
      """
    And prompt 4 the test agent received for step "improve" contains:
      """
      Step: improve
      Loop outer: pass 2 of 2
      This is the last pass: no pass follows it.
      Loop inner: pass 2 of 2
      This is the last pass: no pass follows it.
      Improve the draft.
      """

  @NSR-005
  Scenario: Each For pass inside a loop starts from the state of the outer pass, and its list is kept
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, then sharpen the tone, twice."

      Start "Input." {
        tickets: list "The tickets."
        tone: string "The tone to use."
        Next_Step twice
      }

      Loop twice 2 Times {
        For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
          Task_Agent draft "Reply to this ticket: {ticket}, in a {tone} tone." {
            Read ticket, tone
            Produce reply: string "The reply."
            Continue
          }

          Next_Step sharpen
        }

        Task_Agent sharpen "Sharpen the tone." {
          Read tone, replies
          Produce tone: string "The sharper tone."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies, tone
      }
      """
    And a test agent that answers step "draft" first with:
      """
      {"reply": "r1"}
      """
    And then with:
      """
      {"reply": "r2"}
      """
    And then with:
      """
      {"reply": "r3"}
      """
    And then with:
      """
      {"reply": "r4"}
      """
    And a test agent that answers step "sharpen" first with:
      """
      {"tone": "firm"}
      """
    And then with:
      """
      {"tone": "firmer"}
      """
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["late", "broken"], "tone": "kind"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"replies": ["r3", "r4"], "tone": "firmer"}
      """
    And prompt 3 the test agent received for step "draft" contains:
      """
      Step: draft
      Loop twice: pass 2 of 2
      This is the last pass: no pass follows it.
      For each: pass 1 of 2
      Reply to this ticket: late, in a firm tone.
      """
    And prompt 2 the test agent received for step "sharpen" contains:
      """
      State: {"replies": ["r3", "r4"], "tone": "firm"}
      """

  @NSR-006
  Scenario: An outer Until is checked when the inner loop exits, not in the middle of it
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "The inner loop decides when the outer one is done."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer Until done, At_Most 3 {
        Loop inner 3 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
                    done: true_or_false "Whether the draft is done."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And a test agent that answers step "improve" first with:
      """
      {"draft": "a", "done": false}
      """
    And then with:
      """
      {"draft": "b", "done": true}
      """
    And then with:
      """
      {"draft": "c", "done": true}
      """
    And I have run the procedure "polish" with inputs:
      """
      {"draft": "v0"}
      """
    When I trace that run
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      improve agent ok attempts=1 pass=1.3
      inner loop ok iterations=3 reason=times pass=1
      outer loop ok iterations=1 reason=until
      """
    And the test agent was called 3 times for step "improve"

  @NSR-007
  Scenario: An inner Until whose answer already holds from an earlier outer pass runs no pass
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Check the draft once per round."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop revise Until passed, At_Most 3 {
          Task_Agent check "Check the draft." {
            Read draft
            Produce passed: true_or_false "Whether the draft passes."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And a test agent that always answers step "check" with:
      """
      {"passed": true}
      """
    And I have run the procedure "polish" with inputs:
      """
      {"draft": "v0"}
      """
    When I trace that run
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      check agent ok attempts=1 pass=1.1
      revise loop ok iterations=1 reason=until pass=1
      revise loop ok iterations=0 reason=until pass=2
      outer loop ok iterations=2 reason=times
      """
    And the test agent was called 1 times for step "check"

  @NSR-008
  Scenario: Each For pass runs its inner Until from scratch, and reads that pass's own iterations
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Check each item until it passes, and note how many checks it took."

      Start "Input." {
        items: list "The items."
        Next_Step each
      }

      For each Over items As item, At_Most 5, Collect remark Into remarks {
        Loop fix Until ok, At_Most 2, Else_Exit {
          Task_Agent check "Check {item}." {
            Read item
            Produce ok: true_or_false "Whether the item passes."
            Continue
          }

          Next_Step note
        }

        Task_Agent note "Note how many checks it took." {
          Read fix.iterations
          Produce remark: string "The remark."
          Continue
        }

        Next_Step end
      }

      End "The remarks." {
        Read remarks
      }
      """
    And a test agent that answers step "check" first with:
      """
      {"ok": false}
      """
    And then with:
      """
      {"ok": false}
      """
    And then with:
      """
      {"ok": true}
      """
    And then with:
      """
      {"ok": false}
      """
    And a test agent that always answers step "note" with:
      """
      {"remark": "noted"}
      """
    And I have run the procedure "batch" with inputs:
      """
      {"items": ["a", "b", "c"]}
      """
    When I trace that run
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      fix loop ok iterations=2 reason=cap pass=1
      note agent ok attempts=1 pass=1
      """
    And the output contains these lines, one after another:
      """
      fix loop ok iterations=1 reason=until pass=2
      note agent ok attempts=1 pass=2
      """
    And the output contains these lines, one after another:
      """
      fix loop ok iterations=2 reason=cap pass=3
      note agent ok attempts=1 pass=3
      """
    And the test agent was called 5 times for step "check"
    And prompt 2 the test agent received for step "note" contains:
      """
      State: {"iterations": 1}
      """
    And prompt 3 the test agent received for step "check" contains:
      """
      Step: check
      For each: pass 2 of 3
      Loop fix: pass 1 of 2
      Check b.
      """

  @NSR-009
  Scenario: An inner loop that reaches its cap fails the run with the inner loop's reason
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Check the draft once per round."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop revise Until passed, At_Most 2 {
          Task_Agent check "Check the draft." {
            Read draft
            Produce passed: true_or_false "Whether the draft passes."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    When I run the procedure "polish" with inputs:
      """
      {"draft": "v0"}
      """
    Then the exit code is 2
    And the output is a JSON object whose "failed_step" is "revise"
    And its "reason" is "loop_cap: revise ran 2 passes, At_Most 2, and passed never held"

  @NSR-010
  Scenario: The trace of a run an inner loop failed has the inner loop's failed line and no outer loop line
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Check the draft once per round."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop revise Until passed, At_Most 2 {
          Task_Agent check "Check the draft." {
            Read draft
            Produce passed: true_or_false "Whether the draft passes."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    And I have run the procedure "polish" with inputs:
      """
      {"draft": "v0"}
      """
    When I trace that run
    Then the output contains the line "revise loop failed iterations=2 reason=cap pass=1"
    And the output does not contain "outer loop"

  @NSR-011
  Scenario: The ticket-triage example runs, with a review loop inside the batch
    Given the fixture procedure "ticket-triage" from the AIP repository
    And the procedure "ticket-triage" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "calm", "probabilities": {"calm": 0.9, "angry": 0.1}, "confidence": 0.8}}},
        {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.2}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"calm": 0.1, "angry": 0.9}, "confidence": 0.8}}}
      ]
      """
    And a test agent that answers step "draft" with:
      """
      {"reply": "Hi."}
      """
    And a test agent that answers step "fix" with:
      """
      {"reply": "Hi. Refunds take 5 days."}
      """
    And a test agent that answers step "summarize" with:
      """
      {"summary": "One reply, one escalation."}
      """
    When I run the procedure "ticket-triage" with inputs:
      """
      {"tickets": ["Charged twice, please refund.", "This is outrageous!"], "policy": "Refunds take 5 days. Be polite."}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": "One reply, one escalation.", "replies": ["Hi. Refunds take 5 days.", "Your request has been escalated to our tier-2 team: This is outrageous!"]}
      """
    And the test decision model received 2 requests
    And the test agent was called 1 times for step "fix"

  @NSR-012
  Scenario: The trace of ticket-triage shows the review loop inside the first pass of the batch
    Given the fixture procedure "ticket-triage" from the AIP repository
    And the procedure "ticket-triage" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "calm", "probabilities": {"calm": 0.9, "angry": 0.1}, "confidence": 0.8}}},
        {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.2}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"calm": 0.1, "angry": 0.9}, "confidence": 0.8}}}
      ]
      """
    And a test agent that answers step "draft" with:
      """
      {"reply": "Hi."}
      """
    And a test agent that answers step "fix" with:
      """
      {"reply": "Hi. Refunds take 5 days."}
      """
    And a test agent that answers step "summarize" with:
      """
      {"summary": "One reply, one escalation."}
      """
    And I have run the procedure "ticket-triage" with inputs:
      """
      {"tickets": ["Charged twice, please refund.", "This is outrageous!"], "policy": "Refunds take 5 days. Be polite."}
      """
    When I trace that run
    Then the output contains these lines, one after another:
      """
      start start ok attempts=1
      classify decide ok attempts=1 pass=1
      by_tone route ok attempts=1 pass=1
      draft agent ok attempts=1 pass=1
      check script ok attempts=1 pass=1.1
      fix agent ok attempts=1 pass=1.1
      check script ok attempts=1 pass=1.2
      revise loop ok iterations=2 reason=until pass=1
      classify decide ok attempts=1 pass=2
      by_tone route ok attempts=1 pass=2
      escalate script ok attempts=1 pass=2
      each_ticket loop ok iterations=2 reason=items
      summarize agent ok attempts=1
      end end ok attempts=1
      """

  @NSR-013
  Scenario: The dynamic-policy example runs, with a For inside the revise loop
    Given the fixture procedure "dynamic-policy" from the AIP repository
    And the procedure "dynamic-policy" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.2}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}}}
      ]
      """
    And a test agent that answers step "draft" with:
      """
      {"work": "v1"}
      """
    And a test agent that answers step "fix" with:
      """
      {"work": "v2"}
      """
    And I have run the procedure "dynamic-policy" with inputs:
      """
      {"task": "Answer the customer.", "policies": ["Be polite.", "Mention the refund."]}
      """
    When I trace that run
    Then the output contains these lines, one after another:
      """
      check decide ok attempts=1 pass=1.1
      check decide ok attempts=1 pass=1.2
      review loop ok iterations=2 reason=items pass=1
      summarize_check aggregate ok attempts=1 pass=1
      fix agent ok attempts=1 pass=1
      check decide ok attempts=1 pass=2.1
      check decide ok attempts=1 pass=2.2
      review loop ok iterations=2 reason=items pass=2
      summarize_check aggregate ok attempts=1 pass=2
      revise loop ok iterations=2 reason=until
      end end ok attempts=1
      """
    And the test agent was called 1 times for step "fix"
    And the test decision model received 4 requests

  @NSR-014
  Scenario: An outer Until that holds when the inner loop exits skips the rest of the outer pass
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "The inner loop decides when the outer one is done."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer Until done, At_Most 3 {
        Loop inner 3 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
                    done: true_or_false "Whether the draft is done."
            Continue
          }

          Next_Step note
        }

        Task_Agent note "Note the draft." {
          Read draft
          Produce remark: string "The remark."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And a test agent that answers step "improve" first with:
      """
      {"draft": "a", "done": false}
      """
    And then with:
      """
      {"draft": "b", "done": true}
      """
    And then with:
      """
      {"draft": "c", "done": true}
      """
    And a test agent that always answers step "note" with:
      """
      {"remark": "noted"}
      """
    And I have run the procedure "polish" with inputs:
      """
      {"draft": "v0"}
      """
    When I trace that run
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      improve agent ok attempts=1 pass=1.3
      inner loop ok iterations=3 reason=times pass=1
      outer loop ok iterations=1 reason=until
      end end ok attempts=1
      """
    And the test agent was called 0 times for step "note"

  @NSR-015
  Scenario: The item of a For is read in every pass of a loop inside it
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
    And a test agent that answers step "draft" first with:
      """
      {"reply": "r1"}
      """
    And then with:
      """
      {"reply": "r2"}
      """
    And then with:
      """
      {"reply": "r3"}
      """
    And then with:
      """
      {"reply": "r4"}
      """
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["late", "broken"]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"replies": ["r2", "r4"]}
      """
    And prompt 2 the test agent received for step "draft" contains:
      """
      Step: draft
      For each: pass 1 of 2
      Loop polish: pass 2 of 2
      This is the last pass: no pass follows it.
      Reply to this ticket: late
      State: {"ticket": "late"}
      """
    And prompt 3 the test agent received for step "draft" contains:
      """
      Step: draft
      For each: pass 2 of 2
      Loop polish: pass 1 of 2
      Reply to this ticket: broken
      State: {"ticket": "broken"}
      """

  @NSR-016
  Scenario: Three loops deep, each trace line carries three passes
    Given a procedure folder "deep" with procedure.aip:
      """
      Procedure deep "Three levels."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop middle 2 Times {
          Loop inner 2 Times {
            Task_Agent improve "Improve the draft." {
              Read draft
              Produce draft: string "The improved draft."
              Continue
            }

            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And a test agent that always answers step "improve" with:
      """
      {"draft": "better"}
      """
    And I have run the procedure "deep" with inputs:
      """
      {"draft": "v0"}
      """
    When I trace that run
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      improve agent ok attempts=1 pass=1.1.1
      improve agent ok attempts=1 pass=1.1.2
      inner loop ok iterations=2 reason=times pass=1.1
      improve agent ok attempts=1 pass=1.2.1
      improve agent ok attempts=1 pass=1.2.2
      inner loop ok iterations=2 reason=times pass=1.2
      middle loop ok iterations=2 reason=times pass=1
      improve agent ok attempts=1 pass=2.1.1
      """
    And the test agent was called 8 times for step "improve"
