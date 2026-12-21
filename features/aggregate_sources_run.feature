Feature: Run Aggregate steps over decisions and over other aggregations
  A source that names more than one answer is resolved answer by answer, as a
  single answer is: a whole decision gives one answer per question, a question
  through a list of decisions one per element, a whole list of decisions one
  per element and question, and the whole key of an Aggregate
  one per aggregation. The run file names each answer by its path.

  Background:
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and sum up what the model said."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read classification
        Aggregations {
          angry_sure: Any classification.tone == angry With Probability_Above 0.6
          billing:    All classification.billing With Probability_Above 0.7
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "triage" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a procedure folder "policy" with procedure.aip:
      """
      Procedure policy "Check the work against three policies at once, then sum up."

      Start "Input." {
        work: string "The work to check."
        Next_Step check
      }

      Decide check "Does the work follow each policy?" {
        Read work
        Answer_Questions {
          pii: true_or_false "Does the work contain no personal data?"
          claims: true_or_false "Does the work stay within the approved claims?"
          tone: true_or_false "Is the tone plain and courteous?"
        }
        Produce policy_check
        Next_Step summarize
      }

      Aggregate summarize "Whether every policy holds." {
        Read policy_check
        Aggregations {
          all_hold:  All policy_check With Probability_Above 0.7
          any_fails: Any policy_check == false
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "policy" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a procedure folder "policies" with procedure.aip:
      """
      Procedure policies "Check the work against each policy, then sum up."

      Start "Input." {
        work: string "The work to check."
        policies: list "The policies, one string each."
        Next_Step review
      }

      For review Over policies As policy, At_Most 5, Collect verdict Into verdicts {
        Decide check "Does the work follow this one policy?" {
          Read work
          Answer_Questions {
            follows: true_or_false "Does the work follow this policy? {policy}"
            fit: choice [good, poor] "How well does the work fit this policy? {policy}"
          }
          Produce verdict
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether every policy holds." {
        Read verdicts
        Aggregations {
          all_follow: All verdicts.follows With Probability_Above 0.7
          any_poor:   Any verdicts.fit == poor
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "policies" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a procedure folder "review" with procedure.aip:
      """
      Procedure review "Sum up two inputs, then sum up the summary."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        flagged: true_or_false "Whether someone flagged the draft."
        Next_Step summarize
      }

      Aggregate summarize "What the inputs say." {
        Read approved, flagged
        Aggregations {
          ok:    All approved
          clean: None flagged
        }
        Produce summary
        Next_Step recheck
      }

      Aggregate recheck "Whether the whole summary holds." {
        Read summary
        Aggregations {
          every: All summary
          some_failed: Any summary == false
        }
        Produce again
        Next_Step end
      }

      End "The verdict." {
        Read again
      }
      """

  @ASR-001
  Scenario: One answer of a decision is resolved with its comparison and its bar
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.7}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.65, "calm": 0.35}, "confidence": 0.3}}}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"angry_sure": {"value": true}, "billing": {"value": false}}}
      """

  @ASR-002
  Scenario: The run file names one answer of a decision by its question
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.7}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.65, "calm": 0.35}, "confidence": 0.3}}}
      """
    And I have run the procedure "triage" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "summarize" has "resolutions":
      """
      {
        "angry_sure": [{"source": "classification.tone", "value": "angry", "holds": true, "probability": 0.65, "barred": false}],
        "billing": [{"source": "classification.billing", "value": true, "holds": false, "probability": 0.7, "barred": true}]
      }
      """

  @ASR-003
  Scenario: A whole decision is resolved one answer per question
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"pii": {"type": "noul", "noul": 0.9}, "claims": {"type": "noul", "noul": 0.4}, "tone": {"type": "noul", "noul": 0.95}}}
      """
    When I run the procedure "policy" with inputs:
      """
      {"work": "Refunds take 5 days."}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"all_hold": {"value": false}, "any_fails": {"value": true}}}
      """

  @ASR-004
  Scenario: The run file names each answer of a whole decision by its question, in the order of the questions
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"tone": {"type": "noul", "noul": 0.95}, "claims": {"type": "noul", "noul": 0.4}, "pii": {"type": "noul", "noul": 0.9}}}
      """
    And I have run the procedure "policy" with inputs:
      """
      {"work": "Refunds take 5 days."}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "summarize" has "resolutions":
      """
      {
        "all_hold": [
          {"source": "policy_check.pii", "value": true, "holds": true, "probability": 0.9, "barred": false},
          {"source": "policy_check.claims", "value": false, "holds": false, "probability": 0.4, "barred": true},
          {"source": "policy_check.tone", "value": true, "holds": true, "probability": 0.95, "barred": false}
        ],
        "any_fails": [
          {"source": "policy_check.pii", "value": true, "holds": false, "probability": 0.1, "barred": false},
          {"source": "policy_check.claims", "value": false, "holds": true, "probability": 0.6, "barred": false},
          {"source": "policy_check.tone", "value": true, "holds": false, "probability": 0.05, "barred": false}
        ]
      }
      """

  @ASR-005
  Scenario: A question through a list of decisions is resolved once per element
    Given a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}, "fit": {"type": "choice", "choice": "good", "probabilities": {"good": 0.8, "poor": 0.2}, "confidence": 0.6}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.65}, "fit": {"type": "choice", "choice": "poor", "probabilities": {"good": 0.3, "poor": 0.7}, "confidence": 0.4}}}
      ]
      """
    When I run the procedure "policies" with inputs:
      """
      {"work": "Refunds take 5 days.", "policies": ["No superlatives.", "No pressure."]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"all_follow": {"value": false}, "any_poor": {"value": true}}}
      """

  @ASR-006
  Scenario: The run file names each element of a list of decisions by its position and its question
    Given a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}, "fit": {"type": "choice", "choice": "good", "probabilities": {"good": 0.8, "poor": 0.2}, "confidence": 0.6}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.65}, "fit": {"type": "choice", "choice": "poor", "probabilities": {"good": 0.3, "poor": 0.7}, "confidence": 0.4}}}
      ]
      """
    And I have run the procedure "policies" with inputs:
      """
      {"work": "Refunds take 5 days.", "policies": ["No superlatives.", "No pressure."]}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "summarize" has "resolutions":
      """
      {
        "all_follow": [
          {"source": "verdicts[0].follows", "value": true, "holds": true, "probability": 0.9, "barred": false},
          {"source": "verdicts[1].follows", "value": true, "holds": false, "probability": 0.65, "barred": true}
        ],
        "any_poor": [
          {"source": "verdicts[0].fit", "value": "good", "holds": false, "probability": 0.2, "barred": false},
          {"source": "verdicts[1].fit", "value": "poor", "holds": true, "probability": 0.7, "barred": false}
        ]
      }
      """

  @ASR-007
  Scenario: The whole key of an Aggregate is resolved one aggregation at a time
    When I run the procedure "review" with inputs:
      """
      {"approved": true, "flagged": true}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"again": {"every": {"value": false}, "some_failed": {"value": true}}}
      """

  @ASR-008
  Scenario: The run file names each aggregation of a whole Aggregate key, with no probability
    Given I have run the procedure "review" with inputs:
      """
      {"approved": true, "flagged": true}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "recheck" has "resolutions":
      """
      {
        "every": [
          {"source": "summary.ok", "value": true, "holds": true, "probability": null, "barred": false},
          {"source": "summary.clean", "value": false, "holds": false, "probability": null, "barred": false}
        ],
        "some_failed": [
          {"source": "summary.ok", "value": true, "holds": false, "probability": null, "barred": false},
          {"source": "summary.clean", "value": false, "holds": true, "probability": null, "barred": false}
        ]
      }
      """

  @ASR-009
  Scenario: fixed-policy fixes the work once and stops right after the check that passes
    Given the fixture procedure "fixed-policy" from the AIP repository
    And the procedure "fixed-policy" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"pii": {"type": "noul", "noul": 0.95}, "claims": {"type": "noul", "noul": 0.6}, "tone": {"type": "noul", "noul": 0.9}, "length": {"type": "noul", "noul": 0.99}}},
        {"model": "d3", "answers": {"pii": {"type": "noul", "noul": 0.95}, "claims": {"type": "noul", "noul": 0.85}, "tone": {"type": "noul", "noul": 0.9}, "length": {"type": "noul", "noul": 0.99}}}
      ]
      """
    And a test agent that answers step "draft" with:
      """
      {"work": "Refunds always arrive the same day."}
      """
    And a test agent that answers step "fix" with:
      """
      {"work": "A duplicate charge is refunded within 5 business days."}
      """
    When I run the procedure "fixed-policy" with inputs:
      """
      {"request": "Tell a customer when a duplicate charge is refunded."}
      """
    Then the exit code is 0
    And the test decision model received 2 requests
    And the test agent was called 1 times for step "fix"
    And its "result" is:
      """
      {
        "work": "A duplicate charge is refunded within 5 business days.",
        "policy_check": {
          "pii": {"value": true, "confidence": 0.9, "noul": 0.95},
          "claims": {"value": true, "confidence": 0.7, "noul": 0.85},
          "tone": {"value": true, "confidence": 0.8, "noul": 0.9},
          "length": {"value": true, "confidence": 0.98, "noul": 0.99}
        }
      }
      """

  @ASR-010
  Scenario: fixed-policy fails at the cap when a policy never clears the bar
    Given the fixture procedure "fixed-policy" from the AIP repository
    And the procedure "fixed-policy" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"pii": {"type": "noul", "noul": 0.95}, "claims": {"type": "noul", "noul": 0.7}, "tone": {"type": "noul", "noul": 0.9}, "length": {"type": "noul", "noul": 0.99}}}
      """
    And a test agent that always answers step "draft" with:
      """
      {"work": "Refunds always arrive the same day."}
      """
    And a test agent that always answers step "fix" with:
      """
      {"work": "Refunds usually arrive the same day."}
      """
    When I run the procedure "fixed-policy" with inputs:
      """
      {"request": "Tell a customer when a duplicate charge is refunded."}
      """
    Then the exit code is 2
    And its "failed_step" is "revise"
    And the test decision model received 3 requests
    And the output contains "loop_cap: revise ran 3 passes, At_Most 3, and check_summary.all_hold never held"

  @ASR-011
  Scenario: An aggregation over the one answer a step reads is resolved from that answer
    Given a procedure folder "charge" with procedure.aip:
      """
      Procedure charge "Classify a message and sum up the answer about the charge."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step summarize
      }

      Aggregate summarize "What the model said about the charge." {
        Read classification.billing
        Aggregations {
          billing: All classification.billing With Probability_Above 0.7
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "charge" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.65, "calm": 0.35}, "confidence": 0.3}}}
      """
    When I run the procedure "charge" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"billing": {"value": true}}}
      """

  @ASR-012
  Scenario: A whole list of decisions is resolved once per element and question
    Given a procedure folder "rules" with procedure.aip:
      """
      Procedure rules "Check the work against each policy, then sum up."

      Start "Input." {
        work: string "The work to check."
        policies: list "The policies, one string each."
        Next_Step review
      }

      For review Over policies As policy, At_Most 5, Collect verdict Into verdicts {
        Decide check "Does the work follow this one policy?" {
          Read work
          Answer_Questions {
            follows: true_or_false "Does the work follow this policy? {policy}"
            clear: true_or_false "Is the policy clear? {policy}"
          }
          Produce verdict
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether every policy holds." {
        Read verdicts
        Aggregations {
          all_hold: All verdicts With Probability_Above 0.7
          any_false: Any verdicts == false
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "rules" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}, "clear": {"type": "noul", "noul": 0.8}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.95}, "clear": {"type": "noul", "noul": 0.3}}}
      ]
      """
    When I run the procedure "rules" with inputs:
      """
      {"work": "Refunds take 5 days.", "policies": ["No superlatives.", "No pressure."]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"all_hold": {"value": false}, "any_false": {"value": true}}}
      """

  @ASR-013
  Scenario: The run file names each answer of a whole list of decisions by its position and its question
    Given a procedure folder "rules" with procedure.aip:
      """
      Procedure rules "Check the work against each policy, then sum up."

      Start "Input." {
        work: string "The work to check."
        policies: list "The policies, one string each."
        Next_Step review
      }

      For review Over policies As policy, At_Most 5, Collect verdict Into verdicts {
        Decide check "Does the work follow this one policy?" {
          Read work
          Answer_Questions {
            follows: true_or_false "Does the work follow this policy? {policy}"
            clear: true_or_false "Is the policy clear? {policy}"
          }
          Produce verdict
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether every policy holds." {
        Read verdicts
        Aggregations {
          all_hold: All verdicts With Probability_Above 0.7
          any_false: Any verdicts == false
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "rules" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}, "clear": {"type": "noul", "noul": 0.8}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.95}, "clear": {"type": "noul", "noul": 0.3}}}
      ]
      """
    And I have run the procedure "rules" with inputs:
      """
      {"work": "Refunds take 5 days.", "policies": ["No superlatives.", "No pressure."]}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "summarize" has "resolutions":
      """
      {
        "all_hold": [
          {"source": "verdicts[0].follows", "value": true, "holds": true, "probability": 0.9, "barred": false},
          {"source": "verdicts[0].clear", "value": true, "holds": true, "probability": 0.8, "barred": false},
          {"source": "verdicts[1].follows", "value": true, "holds": true, "probability": 0.95, "barred": false},
          {"source": "verdicts[1].clear", "value": false, "holds": false, "probability": 0.3, "barred": true}
        ],
        "any_false": [
          {"source": "verdicts[0].follows", "value": true, "holds": false, "probability": 0.1, "barred": false},
          {"source": "verdicts[0].clear", "value": true, "holds": false, "probability": 0.2, "barred": false},
          {"source": "verdicts[1].follows", "value": true, "holds": false, "probability": 0.05, "barred": false},
          {"source": "verdicts[1].clear", "value": false, "holds": true, "probability": 0.7, "barred": false}
        ]
      }
      """

  @ASR-014
  Scenario: An Aggregate in a loop over a list of decisions resolves the questions of each item
    Given a procedure folder "weighing" with procedure.aip:
      """
      Procedure weighing "Check the work against each policy, then sum up."

      Start "Input." {
        work: string "The work to check."
        policies: list "The policies, one string each."
        Next_Step review
      }

      For review Over policies As policy, At_Most 5, Collect verdict Into verdicts {
        Decide check "Does the work follow this one policy?" {
          Read work
          Answer_Questions {
            follows: true_or_false "Does the work follow this policy? {policy}"
            fit: choice [good, poor] "How well does the work fit this policy? {policy}"
          }
          Produce verdict
          Continue
        }

        Next_Step again
      }

      For again Over verdicts As one, At_Most 5, Collect weighed Into weighs {
        Aggregate weigh "Whether the work follows this policy and fits it well." {
          Read one
          Aggregations {
            followed: All one.follows With Probability_Above 0.7
            good:     Any one.fit == good
          }
          Produce weighed
          Continue
        }

        Next_Step end
      }

      End "The summary." {
        Read weighs
      }
      """
    And the procedure "weighing" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}, "fit": {"type": "choice", "choice": "good", "probabilities": {"good": 0.8, "poor": 0.2}, "confidence": 0.6}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.65}, "fit": {"type": "choice", "choice": "poor", "probabilities": {"good": 0.3, "poor": 0.7}, "confidence": 0.4}}}
      ]
      """
    When I run the procedure "weighing" with inputs:
      """
      {"work": "Refunds take 5 days.", "policies": ["No superlatives.", "No pressure."]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"weighs": [{"followed": {"value": true}, "good": {"value": true}}, {"followed": {"value": false}, "good": {"value": false}}]}
      """

  @ASR-015
  Scenario: A question through a list of lists of decisions is resolved once per inner element
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Check the work against every batch of policies, then sum up."

      Start "Input." {
        work: string "The work to check."
        batches: list "The batches, each a list of policies."
        Next_Step every
      }

      For every Over batches As batch, At_Most 3, Collect verdicts Into rounds {
        For review Over batch As policy, At_Most 5, Collect verdict Into verdicts {
          Decide check "Does the work follow this one policy?" {
            Read work
            Answer_Questions {
              follows: true_or_false "Does the work follow this policy? {policy}"
              fit: choice [good, poor] "How well does the work fit this policy? {policy}"
            }
            Produce verdict
            Continue
          }

          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether every policy holds." {
        Read rounds
        Aggregations {
          all_follow: All rounds.follows With Probability_Above 0.7
          any_poor:   Any rounds.fit == poor
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "rounds" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}, "fit": {"type": "choice", "choice": "good", "probabilities": {"good": 0.8, "poor": 0.2}, "confidence": 0.6}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.8}, "fit": {"type": "choice", "choice": "good", "probabilities": {"good": 0.7, "poor": 0.3}, "confidence": 0.4}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.95}, "fit": {"type": "choice", "choice": "poor", "probabilities": {"good": 0.1, "poor": 0.9}, "confidence": 0.8}}}
      ]
      """
    When I run the procedure "rounds" with inputs:
      """
      {"work": "Refunds take 5 days.", "batches": [["No superlatives.", "No pressure."], ["No jargon."]]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"all_follow": {"value": true}, "any_poor": {"value": true}}}
      """

  @ASR-016
  Scenario: The run file names each element of a list of lists of decisions by both its positions and its question
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Check the work against every batch of policies, then sum up."

      Start "Input." {
        work: string "The work to check."
        batches: list "The batches, each a list of policies."
        Next_Step every
      }

      For every Over batches As batch, At_Most 3, Collect verdicts Into rounds {
        For review Over batch As policy, At_Most 5, Collect verdict Into verdicts {
          Decide check "Does the work follow this one policy?" {
            Read work
            Answer_Questions {
              follows: true_or_false "Does the work follow this policy? {policy}"
              fit: choice [good, poor] "How well does the work fit this policy? {policy}"
            }
            Produce verdict
            Continue
          }

          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether every policy holds." {
        Read rounds
        Aggregations {
          all_follow: All rounds.follows With Probability_Above 0.7
          any_poor:   Any rounds.fit == poor
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "rounds" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}, "fit": {"type": "choice", "choice": "good", "probabilities": {"good": 0.8, "poor": 0.2}, "confidence": 0.6}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.8}, "fit": {"type": "choice", "choice": "good", "probabilities": {"good": 0.7, "poor": 0.3}, "confidence": 0.4}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.95}, "fit": {"type": "choice", "choice": "poor", "probabilities": {"good": 0.1, "poor": 0.9}, "confidence": 0.8}}}
      ]
      """
    And I have run the procedure "rounds" with inputs:
      """
      {"work": "Refunds take 5 days.", "batches": [["No superlatives.", "No pressure."], ["No jargon."]]}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "summarize" has "resolutions":
      """
      {
        "all_follow": [
          {"source": "rounds[0][0].follows", "value": true, "holds": true, "probability": 0.9, "barred": false},
          {"source": "rounds[0][1].follows", "value": true, "holds": true, "probability": 0.8, "barred": false},
          {"source": "rounds[1][0].follows", "value": true, "holds": true, "probability": 0.95, "barred": false}
        ],
        "any_poor": [
          {"source": "rounds[0][0].fit", "value": "good", "holds": false, "probability": 0.2, "barred": false},
          {"source": "rounds[0][1].fit", "value": "good", "holds": false, "probability": 0.3, "barred": false},
          {"source": "rounds[1][0].fit", "value": "poor", "holds": true, "probability": 0.9, "barred": false}
        ]
      }
      """

  @ASR-017
  Scenario: A whole list of lists of decisions is resolved once per inner element and question
    Given a procedure folder "clear_rounds" with procedure.aip:
      """
      Procedure clear_rounds "Check the work against every batch of policies, then sum up."

      Start "Input." {
        work: string "The work to check."
        batches: list "The batches, each a list of policies."
        Next_Step every
      }

      For every Over batches As batch, At_Most 3, Collect verdicts Into rounds {
        For review Over batch As policy, At_Most 5, Collect verdict Into verdicts {
          Decide check "Does the work follow this one policy?" {
            Read work
            Answer_Questions {
              follows: true_or_false "Does the work follow this policy? {policy}"
              clear: true_or_false "Is the policy clear? {policy}"
            }
            Produce verdict
            Continue
          }

          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether every policy holds." {
        Read rounds
        Aggregations {
          any_holds: Any rounds With Probability_Above 0.7
          any_false: Any rounds == false
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "clear_rounds" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}, "clear": {"type": "noul", "noul": 0.8}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.95}, "clear": {"type": "noul", "noul": 0.85}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}, "clear": {"type": "noul", "noul": 0.3}}}
      ]
      """
    When I run the procedure "clear_rounds" with inputs:
      """
      {"work": "Refunds take 5 days.", "batches": [["No superlatives.", "No pressure."], ["No jargon."]]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"any_holds": {"value": true}, "any_false": {"value": true}}}
      """


  @ASR-018
  Scenario: A list of decisions three lists deep is resolved once per innermost element, through a question and whole
    Given a procedure folder "seasons" with procedure.aip:
      """
      Procedure seasons "Check the work against every batch of policies of every season, then sum up."

      Start "Input." {
        work: string "The work to check."
        seasons: list "The seasons, each a list of batches of policies."
        Next_Step all
      }

      For all Over seasons As batches, At_Most 2, Collect rounds Into games {
        For every Over batches As batch, At_Most 3, Collect verdicts Into rounds {
          For review Over batch As policy, At_Most 5, Collect verdict Into verdicts {
            Decide check "Does the work follow this one policy?" {
              Read work
              Answer_Questions {
                follows: true_or_false "Does the work follow this policy? {policy}"
                clear: true_or_false "Is the policy clear? {policy}"
              }
              Produce verdict
              Continue
            }

            Continue
          }

          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether every policy holds." {
        Read games
        Aggregations {
          all_follow: All games.follows With Probability_Above 0.7
          any_false:  Any games == false
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "seasons" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}, "clear": {"type": "noul", "noul": 0.8}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.8}, "clear": {"type": "noul", "noul": 0.85}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.95}, "clear": {"type": "noul", "noul": 0.9}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}, "clear": {"type": "noul", "noul": 0.3}}}
      ]
      """
    When I run the procedure "seasons" with inputs:
      """
      {"work": "Refunds take 5 days.", "seasons": [[["No superlatives.", "No pressure."], ["No jargon."]], [["No promises."]]]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"all_follow": {"value": true}, "any_false": {"value": true}}}
      """

  @ASR-019
  Scenario: A list of lists of plain answers is resolved once per inner element, named by both its positions
    Given a procedure folder "answers" with procedure.aip:
      """
      Procedure answers "Check the work against every batch of policies, then sum up."

      Start "Input." {
        work: string "The work to check."
        batches: list "The batches, each a list of policies."
        Next_Step every
      }

      For every Over batches As batch, At_Most 3, Collect oks Into rounds {
        For review Over batch As policy, At_Most 5, Collect ok Into oks {
          Task_Agent check "Does this work follow this policy? {work} {policy}" {
            Read work
            Produce ok: true_or_false "Whether the work follows the policy."
            Continue
          }

          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether every policy holds." {
        Read rounds
        Aggregations {
          all_hold:  All rounds
          any_fails: Any rounds == false
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And a test agent that answers step "check" first with:
      """
      {"ok": true}
      """
    And then with:
      """
      {"ok": false}
      """
    And then with:
      """
      {"ok": true}
      """
    And I have run the procedure "answers" with inputs:
      """
      {"work": "Refunds take 5 days.", "batches": [["No superlatives.", "No pressure."], ["No jargon."]]}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "summarize" has "resolutions":
      """
      {
        "all_hold": [
          {"source": "rounds[0][0]", "value": true, "holds": true, "probability": null, "barred": false},
          {"source": "rounds[0][1]", "value": false, "holds": false, "probability": null, "barred": false},
          {"source": "rounds[1][0]", "value": true, "holds": true, "probability": null, "barred": false}
        ],
        "any_fails": [
          {"source": "rounds[0][0]", "value": true, "holds": false, "probability": null, "barred": false},
          {"source": "rounds[0][1]", "value": false, "holds": true, "probability": null, "barred": false},
          {"source": "rounds[1][0]", "value": true, "holds": false, "probability": null, "barred": false}
        ]
      }
      """
