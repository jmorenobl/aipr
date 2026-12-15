Feature: Run Aggregate steps
  An Aggregate tests each answer in a source on its own against its condition,
  then applies All, Any or None, and writes one key with one answer per
  aggregation, {"value": true} or {"value": false}, with no confidence (runtime.md,
  Aggregate). A probability bar holds only strictly above
  it, and an answer that does not clear it, or has no probability, counts as
  whatever makes the aggregation fail.

  Background:
    Given a procedure folder "measured" with procedure.aip:
      """
      Procedure measured "Measure a draft and say what the measurements add up to."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step measure
      }

      Execute measure "Measure the draft." {
        Read draft
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm, neutral] "The tone of the draft."
        Produce passed: true_or_false "Whether the draft passes."
        Next_Step summarize
      }

      Aggregate summarize "What the measurements add up to." {
        Read tone, passed
        Aggregations {
          calm:       All tone == calm
          calm_sure:  All tone == calm With Probability_Above 0.7
          not_angry:  All tone != angry With Probability_Above 0.7
          none_angry: None tone == angry With Probability_Above 0.2
          passed:     All passed
          failed:     Any passed == false With Probability_Above 0.8
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Check each claim of a draft, then ship it or send it back."
        Requires python 3.10

      Start "Input." {
        claims: list "The claims in the draft."
        Next_Step each
      }

      For each Over claims As claim, At_Most 3, Collect holds Into verdicts {
        Task_Agent verify "Does this claim hold? {claim}" {
          Read claim
          Produce holds: true_or_false "Whether the claim holds."
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "How many claims hold." {
        Read verdicts
        Aggregations {
          all_hold:   All verdicts
          any_holds:  Any verdicts
          none_holds: None verdicts
        }
        Produce summary
        Next_Step by_summary
      }

      Route by_summary "Ship the draft when every claim holds." {
        Read summary.all_hold
        true  -> ship
        false -> send_back
      }

      Execute ship "Ship the draft." {
        Read summary
        Run_Script scripts/ship.py
        Produce status: string "What happened."
        Next_Step end
      }

      Execute send_back "Send the draft back." {
        Read summary.any_holds
        Run_Script scripts/send_back.py
        Produce status: string "What happened."
        Next_Step end
      }

      End "The verdicts, the summary and what happened." {
        Read verdicts, summary, status
      }
      """
    And the procedure "claims" has a script "scripts/ship.py" that prints {"status": "shipped"}
    And the procedure "claims" has a script "scripts/send_back.py" that prints {"status": "sent back"}
    And a procedure folder "revise" with procedure.aip:
      """
      Procedure revise "Write a draft, then check and fix it until every check passes."

      Start "Input." {
        request: string "What to write."
        Next_Step write
      }

      Task_Agent write "Write this: {request}" {
        Read request
        Produce work: string "The draft."
        Next_Step fixing
      }

      Loop fixing Until summary.all_pass, At_Most 3, Else_Fail {
        Task_Agent check "Check this draft: {work}" {
          Read work
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step summarize
        }

        Aggregate summarize "Whether the draft passes." {
          Read passed
          Aggregations {
            all_pass: All passed
          }
          Produce summary
          Next_Step fix
        }

        Task_Agent fix "Fix this draft: {work}" {
          Read work, summary
          Produce work: string "The fixed draft."
          Continue
        }

        Next_Step end
      }

      End "The draft and the check that passed it." {
        Read work, summary
      }
      """

  @AGR-001
  Scenario: Answers whose probabilities are above the bars clear them
    Given the procedure "measured" has a script "scripts/measure.py" that prints {"tone": {"value": "calm", "confidence": 0.5, "probabilities": {"calm": 0.71, "angry": 0.25, "neutral": 0.04}}, "passed": {"value": false, "confidence": 0.8, "noul": 0.1}}
    When I run the procedure "measured" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"calm": {"value": true}, "calm_sure": {"value": true}, "not_angry": {"value": true}, "none_angry": {"value": true}, "passed": {"value": false}, "failed": {"value": true}}}
      """

  @AGR-002
  Scenario: A probability equal to the bar does not clear it, and the answer counts against the aggregation
    Given the procedure "measured" has a script "scripts/measure.py" that prints {"tone": {"value": "calm", "probabilities": {"calm": 0.7, "angry": 0.3, "neutral": 0.0}}, "passed": {"value": false, "noul": 0.2}}
    When I run the procedure "measured" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"calm": {"value": true}, "calm_sure": {"value": false}, "not_angry": {"value": false}, "none_angry": {"value": true}, "passed": {"value": false}, "failed": {"value": false}}}
      """

  @AGR-003
  Scenario: An answer without probabilities clears no bar, so every barred aggregation fails
    Given the procedure "measured" has a script "scripts/measure.py" that prints {"tone": "calm", "passed": false}
    When I run the procedure "measured" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"calm": {"value": true}, "calm_sure": {"value": false}, "not_angry": {"value": false}, "none_angry": {"value": false}, "passed": {"value": false}, "failed": {"value": false}}}
      """

  @AGR-004
  Scenario: A != condition reads one minus the probability of the label it names
    Given the procedure "measured" has a script "scripts/measure.py" that prints {"tone": {"value": "calm", "probabilities": {"calm": 0.6, "angry": 0.25, "neutral": 0.15}}, "passed": {"value": true, "noul": 0.9}}
    When I run the procedure "measured" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"calm": {"value": true}, "calm_sure": {"value": false}, "not_angry": {"value": true}, "none_angry": {"value": true}, "passed": {"value": true}, "failed": {"value": false}}}
      """

  @AGR-005
  Scenario: All, Any and None over a collected list of mixed answers, and the Route follows the aggregation
    Given a test agent that answers step "verify" first with:
      """
      {"holds": true}
      """
    And then with:
      """
      {"holds": false}
      """
    And then with:
      """
      {"holds": true}
      """
    When I run the procedure "claims" with inputs:
      """
      {"claims": ["one", "two", "three"]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"verdicts": [{"value": true}, {"value": false}, {"value": true}], "summary": {"all_hold": {"value": false}, "any_holds": {"value": true}, "none_holds": {"value": false}}, "status": "sent back"}
      """

  @AGR-006
  Scenario: When every answer holds, All and Any are true and None is false
    Given a test agent that always answers step "verify" with:
      """
      {"holds": true}
      """
    When I run the procedure "claims" with inputs:
      """
      {"claims": ["one", "two"]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"verdicts": [{"value": true}, {"value": true}], "summary": {"all_hold": {"value": true}, "any_holds": {"value": true}, "none_holds": {"value": false}}, "status": "shipped"}
      """
    And the script "scripts/ship.py" received a JSON object whose "state" is:
      """
      {"summary": {"all_hold": {"value": true}, "any_holds": {"value": true}, "none_holds": {"value": false}}}
      """

  @AGR-007
  Scenario: A step that reads one aggregation receives it under the aggregation's name
    Given a test agent that always answers step "verify" with:
      """
      {"holds": false}
      """
    When I run the procedure "claims" with inputs:
      """
      {"claims": ["one", "two"]}
      """
    Then the exit code is 0
    And the script "scripts/send_back.py" received a JSON object whose "state" is:
      """
      {"any_holds": {"value": false}}
      """
    And its "result" is:
      """
      {"verdicts": [{"value": false}, {"value": false}], "summary": {"all_hold": {"value": false}, "any_holds": {"value": false}, "none_holds": {"value": true}}, "status": "sent back"}
      """

  @AGR-008
  Scenario: Over an empty list, All and None are true and Any is false
    When I run the procedure "claims" with inputs:
      """
      {"claims": []}
      """
    Then the exit code is 0
    And the test agent was never called
    And its "result" is:
      """
      {"verdicts": [], "summary": {"all_hold": {"value": true}, "any_holds": {"value": false}, "none_holds": {"value": true}}, "status": "shipped"}
      """

  @AGR-009
  Scenario: A Loop Until watches an aggregation and ends right after the Aggregate that makes it true
    Given a test agent that always answers step "write" with:
      """
      {"work": "first draft"}
      """
    And a test agent that answers step "check" first with:
      """
      {"passed": false}
      """
    And then with:
      """
      {"passed": true}
      """
    And a test agent that always answers step "fix" with:
      """
      {"work": "fixed draft"}
      """
    When I run the procedure "revise" with inputs:
      """
      {"request": "A short note."}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "check"
    And the test agent was called 1 times for step "fix"
    And its "result" is:
      """
      {"work": "fixed draft", "summary": {"all_pass": {"value": true}}}
      """

  @AGR-010
  Scenario: A Loop Until on an aggregation that never holds fails at the cap and names it
    Given a test agent that always answers step "write" with:
      """
      {"work": "first draft"}
      """
    And a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    And a test agent that always answers step "fix" with:
      """
      {"work": "fixed draft"}
      """
    When I run the procedure "revise" with inputs:
      """
      {"request": "A short note."}
      """
    Then the exit code is 2
    And its "failed_step" is "fixing"
    And the output contains "loop_cap: fixing ran 3 passes, At_Most 3, and summary.all_pass never held"

  @AGR-011
  Scenario: The trace shows an Aggregate as a step of kind aggregate
    Given a test agent that always answers step "verify" with:
      """
      {"holds": true}
      """
    And I have run the procedure "claims" with inputs:
      """
      {"claims": ["one"]}
      """
    When I trace that run
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      each loop ok iterations=1 reason=items
      summarize aggregate ok attempts=1
      by_summary route ok attempts=1
      """

  @AGR-012
  Scenario: The run file keeps how each answer resolved, per aggregation
    Given the procedure "measured" has a script "scripts/measure.py" that prints {"tone": {"value": "calm", "probabilities": {"calm": 0.7, "angry": 0.3, "neutral": 0.0}}, "passed": false}
    And I have run the procedure "measured" with inputs:
      """
      {"draft": "Hello"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "summarize" has "resolutions":
      """
      {
        "calm": [{"source": "tone", "value": "calm", "holds": true, "probability": 0.7, "barred": false}],
        "calm_sure": [{"source": "tone", "value": "calm", "holds": false, "probability": 0.7, "barred": true}],
        "not_angry": [{"source": "tone", "value": "calm", "holds": false, "probability": 0.7, "barred": true}],
        "none_angry": [{"source": "tone", "value": "calm", "holds": false, "probability": 0.3, "barred": false}],
        "passed": [{"source": "passed", "value": false, "holds": false, "probability": null, "barred": false}],
        "failed": [{"source": "passed", "value": false, "holds": false, "probability": null, "barred": true}]
      }
      """

  @AGR-013
  Scenario: A barred answer is recorded as what it counts for, and its probability is rounded
    Given the procedure "measured" has a script "scripts/measure.py" that prints {"tone": "calm", "passed": {"value": true, "noul": 0.7}}
    And I have run the procedure "measured" with inputs:
      """
      {"draft": "Hello"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "summarize" has "resolutions":
      """
      {
        "calm": [{"source": "tone", "value": "calm", "holds": true, "probability": null, "barred": false}],
        "calm_sure": [{"source": "tone", "value": "calm", "holds": false, "probability": null, "barred": true}],
        "not_angry": [{"source": "tone", "value": "calm", "holds": false, "probability": null, "barred": true}],
        "none_angry": [{"source": "tone", "value": "calm", "holds": true, "probability": null, "barred": true}],
        "passed": [{"source": "passed", "value": true, "holds": true, "probability": 0.7, "barred": false}],
        "failed": [{"source": "passed", "value": true, "holds": false, "probability": 0.3, "barred": true}]
      }
      """

  @AGR-014
  Scenario: The resolutions of a collected list name each element by its position
    Given a test agent that answers step "verify" first with:
      """
      {"holds": true}
      """
    And then with:
      """
      {"holds": false}
      """
    And I have run the procedure "claims" with inputs:
      """
      {"claims": ["one", "two"]}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "summarize" has "resolutions":
      """
      {
        "all_hold": [{"source": "verdicts[0]", "value": true, "holds": true, "probability": null, "barred": false}, {"source": "verdicts[1]", "value": false, "holds": false, "probability": null, "barred": false}],
        "any_holds": [{"source": "verdicts[0]", "value": true, "holds": true, "probability": null, "barred": false}, {"source": "verdicts[1]", "value": false, "holds": false, "probability": null, "barred": false}],
        "none_holds": [{"source": "verdicts[0]", "value": true, "holds": true, "probability": null, "barred": false}, {"source": "verdicts[1]", "value": false, "holds": false, "probability": null, "barred": false}]
      }
      """

  @AGR-015
  Scenario: A condition the answer does not meet counts against All and None even when it clears the bar
    Given the procedure "measured" has a script "scripts/measure.py" that prints {"tone": {"value": "angry", "probabilities": {"calm": 0.6, "angry": 0.25, "neutral": 0.15}}, "passed": true}
    When I run the procedure "measured" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"calm": {"value": false}, "calm_sure": {"value": false}, "not_angry": {"value": false}, "none_angry": {"value": false}, "passed": {"value": true}, "failed": {"value": false}}}
      """
