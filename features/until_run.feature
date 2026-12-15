Feature: Run conditions in Loop Until
  An Until condition is resolved like one answer of an aggregation line: its value
  against == or != (== true for a bare true_or_false), and a probability bar that
  only a probability strictly above it clears. The condition is tested at the head
  of every pass and right after the step that produces the answer. The loop's
  entry in the run file keeps the resolution of the last test.

  Background:
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Rewrite a draft until it no longer sounds angry."

      Start "Input." {
        draft: string "A draft."
        Next_Step calming
      }

      Loop calming Until tone != angry, At_Most 3, Else_Fail {
        Task_Agent judge "How does this draft sound? {draft}" {
          Read draft
          Produce tone: choice [angry, calm, neutral] "The tone of the draft."
          Next_Step soften
        }

        Task_Agent soften "Soften this draft: {draft}" {
          Read draft
          Produce draft: string "The softened draft."
          Continue
        }

        Next_Step end
      }

      End "The draft and its tone." {
        Read draft, tone
      }
      """
    And a procedure folder "screen" with procedure.aip:
      """
      Procedure screen "Rewrite a reply until the model is sure it sounds calm."

      Start "Input." {
        reply: string "A reply."
        Next_Step calming
      }

      Loop calming Until classification.tone == calm With Probability_Above 0.8, At_Most 3, Else_Exit {
        Decide classify "How does the reply sound?" {
          Read reply
          Answer_Questions {
            tone: choice [angry, calm] "How does the reply sound?"
          }
          Produce classification
          Next_Step soften
        }

        Task_Agent soften "Soften this reply: {reply}" {
          Read reply
          Produce reply: string "The softened reply."
          Continue
        }

        Next_Step end
      }

      End "The reply." {
        Read reply
      }
      """
    And the procedure "screen" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a procedure folder "checked" with procedure.aip:
      """
      Procedure checked "Fix a draft until the check is sure it passes."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step checking
      }

      Loop checking Until passed w/ Prob 0.6, At_Most 2, Else_Fail {
        Execute check "Check the draft." {
          Read draft
          Run_Script scripts/check.py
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

      End "The draft." {
        Read draft
      }
      """

  @UNR-001
  Scenario: The loop ends right after the step whose answer meets a != condition
    Given a test agent that answers step "judge" first with:
      """
      {"tone": "angry"}
      """
    And then with:
      """
      {"tone": "neutral"}
      """
    And a test agent that always answers step "soften" with:
      """
      {"draft": "A softer draft."}
      """
    When I run the procedure "tidy" with inputs:
      """
      {"draft": "Fix this now!"}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "judge"
    And the test agent was called 1 times for step "soften"
    And its "result" is:
      """
      {"draft": "A softer draft.", "tone": {"value": "neutral"}}
      """

  @UNR-002
  Scenario: A condition that never holds fails the run at the cap, and the reason writes the condition
    Given a test agent that always answers step "judge" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers step "soften" with:
      """
      {"draft": "A softer draft."}
      """
    When I run the procedure "tidy" with inputs:
      """
      {"draft": "Fix this now!"}
      """
    Then the exit code is 2
    And its "failed_step" is "calming"
    And the output contains "loop_cap: calming ran 3 passes, At_Most 3, and tone != angry never held"

  @UNR-003
  Scenario: The loop's entry in the run file keeps the resolution of the test that ended it
    Given a test agent that answers step "judge" first with:
      """
      {"tone": "angry"}
      """
    And then with:
      """
      {"tone": "neutral"}
      """
    And a test agent that always answers step "soften" with:
      """
      {"draft": "A softer draft."}
      """
    And I have run the procedure "tidy" with inputs:
      """
      {"draft": "Fix this now!"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "calming" has "resolution":
      """
      {"answer": "tone", "value": "neutral", "holds": true, "probability": null, "barred": false}
      """

  @UNR-004
  Scenario: A decision's answer that meets the condition but not the bar does not end the loop
    Given a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"tone": {"type": "choice", "choice": "calm", "probabilities": {"angry": 0.3, "calm": 0.7}, "confidence": 0.4}}},
        {"model": "d3", "answers": {"tone": {"type": "choice", "choice": "calm", "probabilities": {"angry": 0.1, "calm": 0.9}, "confidence": 0.8}}}
      ]
      """
    And a test agent that always answers step "soften" with:
      """
      {"reply": "A softer reply."}
      """
    When I run the procedure "screen" with inputs:
      """
      {"reply": "Fix this now!"}
      """
    Then the exit code is 0
    And the test decision model received 2 requests
    And the test agent was called 1 times for step "soften"
    And its "result" is:
      """
      {"reply": "A softer reply."}
      """

  @UNR-005
  Scenario: The resolution of a decision's answer records the probability of the label the condition names
    Given a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"tone": {"type": "choice", "choice": "calm", "probabilities": {"angry": 0.3, "calm": 0.7}, "confidence": 0.4}}},
        {"model": "d3", "answers": {"tone": {"type": "choice", "choice": "calm", "probabilities": {"angry": 0.1, "calm": 0.9}, "confidence": 0.8}}}
      ]
      """
    And a test agent that always answers step "soften" with:
      """
      {"reply": "A softer reply."}
      """
    And I have run the procedure "screen" with inputs:
      """
      {"reply": "Fix this now!"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "calming" has "resolution":
      """
      {"answer": "classification.tone", "value": "calm", "holds": true, "probability": 0.9, "barred": false}
      """

  @UNR-006
  Scenario: A probability equal to the bar never clears it, and Else_Exit leaves at the cap with the last resolution
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"tone": {"type": "choice", "choice": "calm", "probabilities": {"angry": 0.2, "calm": 0.8}, "confidence": 0.6}}}
      """
    And a test agent that always answers step "soften" with:
      """
      {"reply": "A softer reply."}
      """
    And I have run the procedure "screen" with inputs:
      """
      {"reply": "Fix this now!"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the output is a JSON object whose "status" is "done"
    And the trace entry of step "calming" has "reason":
      """
      "cap"
      """
    And the trace entry of step "calming" has "resolution":
      """
      {"answer": "classification.tone", "value": "calm", "holds": false, "probability": 0.8, "barred": true}
      """

  @UNR-007
  Scenario: A script's answer without a probability never clears a bar, so the loop fails at the cap
    Given the procedure "checked" has a script "scripts/check.py" that prints {"passed": true}
    And a test agent that always answers step "fix" with:
      """
      {"draft": "A fixed draft."}
      """
    When I run the procedure "checked" with inputs:
      """
      {"draft": "A draft."}
      """
    Then the exit code is 2
    And its "failed_step" is "checking"
    And the output contains "loop_cap: checking ran 2 passes, At_Most 2, and passed With Probability_Above 0.6 never held"

  @UNR-008
  Scenario: A script's answer whose probability is above the bar ends the loop at the first check
    Given the procedure "checked" has a script "scripts/check.py" that prints {"passed": {"value": true, "noul": 0.7}}
    And I have run the procedure "checked" with inputs:
      """
      {"draft": "A draft."}
      """
    When I trace that run
    Then the exit code is 0
    And the test agent was never called
    And the output contains these lines, one after another:
      """
      check script ok attempts=1 pass=1
      checking loop ok iterations=1 reason=until
      end end ok attempts=1
      """

  @UNR-009
  Scenario: A condition that already holds at the head lets no pass run
    Given a procedure folder "follow_up" with procedure.aip:
      """
      Procedure follow_up "Nudge a ticket until it is closed."

      Start "Input." {
        ticket: string "The ticket."
        status: choice [open, closed] "The ticket's status."
        Next_Step nudging
      }

      Loop nudging Until status == closed, At_Most 3, Else_Exit {
        Task_Agent nudge "Nudge the owner of {ticket}." {
          Read ticket
          Produce status: choice [open, closed] "The ticket's status now."
          Continue
        }

        Next_Step end
      }

      End "The ticket's status." {
        Read status
      }
      """
    And I have run the procedure "follow_up" with inputs:
      """
      {"ticket": "T-7", "status": "closed"}
      """
    When I trace that run
    Then the exit code is 0
    And the test agent was never called
    And the output contains these lines, one after another:
      """
      start start ok attempts=1
      nudging loop ok iterations=0 reason=until
      end end ok attempts=1
      """

  @UNR-010
  Scenario: An Until may compare an aggregation with false
    Given a procedure folder "unblock" with procedure.aip:
      """
      Procedure unblock "Fix a draft until nothing blocks it."

      Start "Input." {
        draft: string "A draft."
        Next_Step fixing
      }

      Loop fixing Until summary.any_blocked == false, At_Most 3, Else_Fail {
        Task_Agent check "What blocks this draft? {draft}" {
          Read draft
          Produce blocked: true_or_false "Whether something blocks the draft."
          Next_Step summarize
        }

        Aggregate summarize "Whether anything blocks the draft." {
          Read blocked
          Aggregations {
            any_blocked: Any blocked
          }
          Produce summary
          Next_Step fix
        }

        Task_Agent fix "Unblock this draft: {draft}" {
          Read draft
          Produce draft: string "The unblocked draft."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft, summary
      }
      """
    And a test agent that answers step "check" first with:
      """
      {"blocked": true}
      """
    And then with:
      """
      {"blocked": false}
      """
    And a test agent that always answers step "fix" with:
      """
      {"draft": "An unblocked draft."}
      """
    When I run the procedure "unblock" with inputs:
      """
      {"draft": "A draft."}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "check"
    And the test agent was called 1 times for step "fix"
    And its "result" is:
      """
      {"draft": "An unblocked draft.", "summary": {"any_blocked": {"value": false}}}
      """

  @UNR-011
  Scenario: A loop that fails at the cap keeps the resolution of its last test
    Given the procedure "checked" has a script "scripts/check.py" that prints {"passed": true}
    And a test agent that always answers step "fix" with:
      """
      {"draft": "A fixed draft."}
      """
    And I have run the procedure "checked" with inputs:
      """
      {"draft": "A draft."}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the output is a JSON object whose "status" is "failed"
    And the trace entry of step "checking" has "resolution":
      """
      {"answer": "passed", "value": true, "holds": false, "probability": null, "barred": true}
      """
