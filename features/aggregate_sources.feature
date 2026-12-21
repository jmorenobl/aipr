Feature: Validate the sources of an Aggregate beyond a single answer
  A source may name more than one answer: a whole decision (one answer per
  question), one question through a list of decisions a For collected, or the
  whole key of another Aggregate (one answer per aggregation). Each answer it
  names is checked on its own, with the reference compiler's diagnostic codes.

  @AGS-001
  Scenario: Aggregations over one answer of a decision, with a comparison and a bar, are valid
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
          refund: true_or_false "Does the customer ask for money back?"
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
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 4 steps"

  @AGS-002
  Scenario: The fixed-policy example from the AIP repository is valid
    Given the fixture procedure "fixed-policy" from the AIP repository
    When I run "aipr validate fixed-policy"
    Then the exit code is 0
    And the output contains "ok fixed_policy: 6 steps"

  @AGS-003
  Scenario: A whole decision with a choice question, aggregated without a comparison, is comparison_required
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
          refund: true_or_false "Does the customer ask for money back?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read classification
        Aggregations {
          all_yes: All classification
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:22: error comparison_required: classification.tone"

  @AGS-004
  Scenario: A whole decision compared with a label its true_or_false answers cannot take is unknown_label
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
          refund: true_or_false "Does the customer ask for money back?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read classification
        Aggregations {
          angry: Any classification == angry
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:22: error unknown_label: classification.billing"

  @AGS-005
  Scenario: One choice answer of a decision, aggregated without a comparison, is comparison_required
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
          refund: true_or_false "Does the customer ask for money back?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read classification
        Aggregations {
          angry: Any classification.tone
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:22: error comparison_required: classification.tone"

  @AGS-006
  Scenario: An aggregation over a question the decision does not have is unknown_field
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
          refund: true_or_false "Does the customer ask for money back?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read classification
        Aggregations {
          urgent: Any classification.urgent
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:22: error unknown_field: classification has no question urgent"

  @AGS-007
  Scenario: Aggregations over a question through a list of decisions, with a comparison and a bar, are valid
    Given a procedure folder "policies" with procedure.aip:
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
    When I run "aipr validate policies"
    Then the exit code is 0
    And the output contains "ok policies: 4 steps"

  @AGS-008
  Scenario: A choice question through a list of decisions, aggregated without a comparison, is comparison_required
    Given a procedure folder "policies" with procedure.aip:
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

      Aggregate summarize "Whether any policy fits poorly." {
        Read verdicts
        Aggregations {
          any_poor: Any verdicts.fit
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains "procedure.aip:26: error comparison_required: verdicts.fit"

  @AGS-009
  Scenario: A question the decisions of a list do not have is unknown_field
    Given a procedure folder "policies" with procedure.aip:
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

      Aggregate summarize "Whether every policy is met." {
        Read verdicts
        Aggregations {
          all_met: All verdicts.met
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains "procedure.aip:26: error unknown_field: verdicts has no question met"

  @AGS-010
  Scenario: The whole key of an Aggregate is a source of every aggregation in it
    Given a procedure folder "review" with procedure.aip:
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
    When I run "aipr validate review"
    Then the exit code is 0
    And the output contains "ok review: 4 steps"

  @AGS-011
  Scenario: A probability bar on the whole key of an Aggregate is confidence_on_aggregate
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Sum up two inputs, then bar the summary."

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

      Aggregate recheck "Whether the whole summary holds, surely." {
        Read summary
        Aggregations {
          every: All summary With Probability_Above 0.5
        }
        Produce again
        Next_Step end
      }

      End "The verdict." {
        Read again
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:22: error confidence_on_aggregate: summary.ok"

  @AGS-012
  Scenario: An aggregation compared with anything but true or false is unknown_label
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Sum up two inputs, then compare one aggregation badly."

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

      Aggregate recheck "Whether the summary is maybe ok." {
        Read summary
        Aggregations {
          maybe_ok: All summary.ok == maybe
        }
        Produce again
        Next_Step end
      }

      End "The verdict." {
        Read again
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:22: error unknown_label: summary.ok"

  @AGS-013
  Scenario: A list collected from a choice, aggregated without a comparison, is comparison_required
    Given a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Rate each claim of a draft, then sum up."

      Start "Input." {
        claims: list "The claims in the draft."
        Next_Step each
      }

      For each Over claims As claim, At_Most 3, Collect rating Into ratings {
        Task_Agent rate "How well supported is this claim? {claim}" {
          Read claim
          Produce rating: choice [strong, weak] "How well supported the claim is."
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether any claim is weak." {
        Read ratings
        Aggregations {
          any_weak: Any ratings
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate claims"
    Then the exit code is 1
    And the output contains "procedure.aip:21: error comparison_required: ratings"

  @AGS-014
  Scenario: A list collected from a key that is not an answer is condition_on_plain_value
    Given a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Note each claim of a draft, then sum up the notes."

      Start "Input." {
        claims: list "The claims in the draft."
        Next_Step each
      }

      For each Over claims As claim, At_Most 3, Collect note Into notes {
        Task_Agent annotate "Write a note about this claim: {claim}" {
          Read claim
          Produce note: string "A note about the claim."
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether any note holds." {
        Read notes
        Aggregations {
          any_note: Any notes
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate claims"
    Then the exit code is 1
    And the output contains "procedure.aip:21: error condition_on_plain_value: notes"

  @AGS-015
  Scenario: An aggregation whose source is written exactly as the Read is valid
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and sum up one answer."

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
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 4 steps"

  @AGS-016
  Scenario: A Read of one answer does not cover an aggregation over the whole decision
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and sum up the whole decision."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge?"
          refund: true_or_false "Does the customer ask for money back?"
        }
        Produce classification
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read classification.billing
        Aggregations {
          every: All classification
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error source_not_read: the source classification is not in Read"

@AGS-017
  Scenario: A Read of one answer does not cover an aggregation over another answer of the decision
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and sum up one answer."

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
          tone: All classification.tone With Probability_Above 0.7
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error source_not_read: the source classification.tone is not in Read"

  @AGS-018
  Scenario: An aggregation over an aggregation the Aggregate's key does not have is unknown_field
    Given a procedure folder "review" with procedure.aip:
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
          every: All summary.nope
          some_failed: Any summary == false
        }
        Produce again
        Next_Step end
      }

      End "The verdict." {
        Read again
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error unknown_field: summary has no aggregation nope"

  @AGS-019
  Scenario: An aggregation over the value of an aggregation the Aggregate's key does not have is unknown_field on the aggregation
    Given a procedure folder "review" with procedure.aip:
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
          every: All summary.nope.value
          some_failed: Any summary == false
        }
        Produce again
        Next_Step end
      }

      End "The verdict." {
        Read again
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error unknown_field: summary has no aggregation nope"

  @AGS-020
  Scenario: An aggregation over the value of an aggregation is condition_on_plain_value
    Given a procedure folder "review" with procedure.aip:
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
          every: All summary.ok.value
          some_failed: Any summary == false
        }
        Produce again
        Next_Step end
      }

      End "The verdict." {
        Read again
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error condition_on_plain_value: summary.ok.value is not an answer and cannot be aggregated"

  @AGS-021
  Scenario: An aggregation over the confidence of an aggregation is condition_on_plain_value
    Given a procedure folder "review" with procedure.aip:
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
          every: All summary.ok.confidence
          some_failed: Any summary == false
        }
        Produce again
        Next_Step end
      }

      End "The verdict." {
        Read again
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error condition_on_plain_value: summary.ok.confidence is not an answer and cannot be aggregated"

  @AGS-022
  Scenario: An aggregation over a field an aggregation does not have is unknown_field: its fields are value and confidence
    Given a procedure folder "review" with procedure.aip:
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
          every: All summary.ok.checked
          some_failed: Any summary == false
        }
        Produce again
        Next_Step end
      }

      End "The verdict." {
        Read again
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error unknown_field: summary.ok is a true_or_false answer; its fields are value and confidence"

  @AGS-023
  Scenario: An aggregation over the value of an answer is condition_on_plain_value
    Given a procedure folder "review" with procedure.aip:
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
          ok:    All approved.value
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
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error condition_on_plain_value: approved.value is not an answer and cannot be aggregated"

  @AGS-024
  Scenario: An aggregation over a field an answer does not have is unknown_field: its fields are value and confidence
    Given a procedure folder "review" with procedure.aip:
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
          ok:    All approved.checked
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
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error unknown_field: approved is a true_or_false answer; its fields are value and confidence"

  @AGS-025
  Scenario: An aggregation over the value of a question of a decision is condition_on_plain_value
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
          refund: true_or_false "Does the customer ask for money back?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read classification
        Aggregations {
          angry_sure: Any classification.tone == angry With Probability_Above 0.6
          billing:    All classification.billing.value
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:23: error condition_on_plain_value: classification.billing.value is not an answer and cannot be aggregated"

  @AGS-026
  Scenario: An aggregation over the value of a question the decision does not have is unknown_field on the question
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
          refund: true_or_false "Does the customer ask for money back?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read classification
        Aggregations {
          angry_sure: Any classification.tone == angry With Probability_Above 0.6
          billing:    All classification.nope.value
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:23: error unknown_field: classification has no question nope"

  @AGS-027
  Scenario: An aggregation over a field a choice question of a decision does not have is unknown_field: its fields are value and confidence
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
          refund: true_or_false "Does the customer ask for money back?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read classification
        Aggregations {
          angry_sure: Any classification.tone.checked == angry
          billing:    All classification.billing With Probability_Above 0.7
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error unknown_field: classification.tone is a choice answer; its fields are value and confidence"

  @AGS-028
  Scenario: An aggregation over the value of a question through a list of decisions is condition_on_plain_value
    Given a procedure folder "policies" with procedure.aip:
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
          all_follow: All verdicts.follows.value
          any_poor:   Any verdicts.fit == poor
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:26: error condition_on_plain_value: verdicts.follows.value is not an answer and cannot be aggregated"

  @AGS-029
  Scenario: An aggregation over the value of a question the decisions of a list do not have is unknown_field on the question
    Given a procedure folder "policies" with procedure.aip:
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
          all_follow: All verdicts.nope.value
          any_poor:   Any verdicts.fit == poor
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:26: error unknown_field: verdicts has no question nope"

  @AGS-030
  Scenario: An aggregation over a field of a string is unknown_field: a string has no fields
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
          refund: true_or_false "Does the customer ask for money back?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read classification, message
        Aggregations {
          angry_sure: Any classification.tone == angry With Probability_Above 0.6
          billing:    All message.value
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:23: error unknown_field: message is a string and has no field value"

  @AGS-031
  Scenario: An aggregation over a field through a list is condition_on_plain_value
    Given a procedure folder "policies" with procedure.aip:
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
        Read verdicts, policies
        Aggregations {
          all_follow: All policies.ready
          any_poor:   Any verdicts.fit == poor
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:26: error condition_on_plain_value: policies.ready is not an answer and cannot be aggregated"

  @AGS-032
  Scenario: An aggregation over a field through a list of collected plain values is condition_on_plain_value
    Given a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Note each claim of a draft, then sum up the notes."

      Start "Input." {
        claims: list "The claims in the draft."
        Next_Step each
      }

      For each Over claims As claim, At_Most 3, Collect note Into notes {
        Task_Agent annotate "Write a note about this claim: {claim}" {
          Read claim
          Produce note: string "A note about the claim."
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether any note holds." {
        Read notes
        Aggregations {
          any_note: Any notes.ready
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate claims"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error condition_on_plain_value: notes.ready is not an answer and cannot be aggregated"

  @AGS-033
  Scenario: An aggregation over the value through a list of collected answers is condition_on_plain_value
    Given a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Rate each claim of a draft, then sum up."

      Start "Input." {
        claims: list "The claims in the draft."
        Next_Step each
      }

      For each Over claims As claim, At_Most 3, Collect rating Into ratings {
        Task_Agent rate "How well supported is this claim? {claim}" {
          Read claim
          Produce rating: choice [strong, weak] "How well supported the claim is."
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether any claim is weak." {
        Read ratings
        Aggregations {
          any_weak: Any ratings.value == weak
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate claims"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error condition_on_plain_value: ratings.value is not an answer and cannot be aggregated"

  @AGS-034
  Scenario: An aggregation over another field through a list of collected answers is unknown_field: its fields are value and confidence
    Given a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Rate each claim of a draft, then sum up."

      Start "Input." {
        claims: list "The claims in the draft."
        Next_Step each
      }

      For each Over claims As claim, At_Most 3, Collect rating Into ratings {
        Task_Agent rate "How well supported is this claim? {claim}" {
          Read claim
          Produce rating: choice [strong, weak] "How well supported the claim is."
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether any claim is weak." {
        Read ratings
        Aggregations {
          any_weak: Any ratings.nope == weak
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate claims"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error unknown_field: ratings is a choice answer; its fields are value and confidence"

  @AGS-035
  Scenario: An aggregation over the value of the whole key of an Aggregate is unknown_field on the aggregation
    Given a procedure folder "review" with procedure.aip:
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
          every: All summary.value
          some_failed: Any summary == false
        }
        Produce again
        Next_Step end
      }

      End "The verdict." {
        Read again
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error unknown_field: summary has no aggregation value"

  @AGS-036
  Scenario: A choice question of the item of a list of collected decisions, aggregated without a comparison, is comparison_required
    Given a procedure folder "policies" with procedure.aip:
      """
      Procedure policies "Check the work against each policy, then sum up each verdict."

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

      For again Over verdicts As one, At_Most 5, Collect summary Into summaries {
        Aggregate summarize "What this one verdict says." {
          Read one
          Aggregations {
            holds: All one.follows With Probability_Above 0.7
            poor:  Any one.fit
          }
          Produce summary
          Continue
        }

        Next_Step end
      }

      End "The summaries." {
        Read summaries
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:28: error comparison_required: one.fit is a choice and needs == or != with a label"

  @AGS-037
  Scenario: A question the item of a list of collected decisions does not have is unknown_field, named as it is written
    Given a procedure folder "policies" with procedure.aip:
      """
      Procedure policies "Check the work against each policy, then sum up each verdict."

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

      For again Over verdicts As one, At_Most 5, Collect summary Into summaries {
        Aggregate summarize "What this one verdict says." {
          Read one
          Aggregations {
            holds: All one.follows With Probability_Above 0.7
            poor:  All one.nope
          }
          Produce summary
          Continue
        }

        Next_Step end
      }

      End "The summaries." {
        Read summaries
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:28: error unknown_field: one has no question nope"

  @AGS-038
  Scenario: An aggregation over the value of a question of the item of a list of collected decisions is condition_on_plain_value
    Given a procedure folder "policies" with procedure.aip:
      """
      Procedure policies "Check the work against each policy, then sum up each verdict."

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

      For again Over verdicts As one, At_Most 5, Collect summary Into summaries {
        Aggregate summarize "What this one verdict says." {
          Read one
          Aggregations {
            holds: All one.follows With Probability_Above 0.7
            poor:  All one.follows.value
          }
          Produce summary
          Continue
        }

        Next_Step end
      }

      End "The summaries." {
        Read summaries
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:28: error condition_on_plain_value: one.follows.value is not an answer and cannot be aggregated"

  @AGS-039
  Scenario: A question of the item of a list of collected decisions compared with a label it does not have is unknown_label
    Given a procedure folder "policies" with procedure.aip:
      """
      Procedure policies "Check the work against each policy, then sum up each verdict."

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

      For again Over verdicts As one, At_Most 5, Collect summary Into summaries {
        Aggregate summarize "What this one verdict says." {
          Read one
          Aggregations {
            holds: All one.follows With Probability_Above 0.7
            poor:  Any one.fit == maybe
          }
          Produce summary
          Continue
        }

        Next_Step end
      }

      End "The summaries." {
        Read summaries
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:28: error unknown_label: maybe is not a label of one.fit (good, poor)"

  @AGS-040
  Scenario: An aggregation over a field a question of the item does not have is unknown_field: its fields are value and confidence
    Given a procedure folder "policies" with procedure.aip:
      """
      Procedure policies "Check the work against each policy, then sum up each verdict."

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

      For again Over verdicts As one, At_Most 5, Collect summary Into summaries {
        Aggregate summarize "What this one verdict says." {
          Read one
          Aggregations {
            holds: All one.follows With Probability_Above 0.7
            poor:  All one.follows.bogus
          }
          Produce summary
          Continue
        }

        Next_Step end
      }

      End "The summaries." {
        Read summaries
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:28: error unknown_field: one.follows is a true_or_false answer; its fields are value and confidence"

  @AGS-041
  Scenario: The item of a list collected from a choice, aggregated without a comparison, is comparison_required
    Given a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Rate each claim of a draft, then sum up each rating."

      Start "Input." {
        claims: list "The claims in the draft."
        Next_Step each
      }

      For each Over claims As claim, At_Most 3, Collect rating Into ratings {
        Task_Agent rate "How well supported is this claim? {claim}" {
          Read claim
          Produce rating: choice [strong, weak] "How well supported the claim is."
          Continue
        }

        Next_Step again
      }

      For again Over ratings As one, At_Most 3, Collect summary Into summaries {
        Aggregate summarize "Whether this one claim is weak." {
          Read one
          Aggregations {
            weak: Any one
          }
          Produce summary
          Continue
        }

        Next_Step end
      }

      End "The summaries." {
        Read summaries
      }
      """
    When I run "aipr validate claims"
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error comparison_required: one is a choice and needs == or != with a label"

  @AGS-042
  Scenario: A probability bar on the item of a list collected from an agent's answer is confidence_on_agent_answer
    Given a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Rate each claim of a draft, then sum up each rating."

      Start "Input." {
        claims: list "The claims in the draft."
        Next_Step each
      }

      For each Over claims As claim, At_Most 3, Collect rating Into ratings {
        Task_Agent rate "How well supported is this claim? {claim}" {
          Read claim
          Produce rating: choice [strong, weak] "How well supported the claim is."
          Continue
        }

        Next_Step again
      }

      For again Over ratings As one, At_Most 3, Collect summary Into summaries {
        Aggregate summarize "Whether this one claim is weak." {
          Read one
          Aggregations {
            weak: Any one == weak With Probability_Above 0.5
          }
          Produce summary
          Continue
        }

        Next_Step end
      }

      End "The summaries." {
        Read summaries
      }
      """
    When I run "aipr validate claims"
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error confidence_on_agent_answer: one is an agent's answer and has no probability to bar"

  @AGS-043
  Scenario: The item of a list nothing collected is condition_on_plain_value: an item with no type is no answer
    Given a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Check each claim of a draft, then sum up each check."

      Start "Input." {
        claims: list "The claims in the draft."
        Next_Step each
      }

      For each Over claims As claim, At_Most 3, Collect summary Into summaries {
        Task_Agent check "Is this claim supported? {claim}" {
          Read claim
          Produce supported: true_or_false "Whether the claim is supported."
          Next_Step summarize
        }

        Aggregate summarize "Whether this one claim holds." {
          Read claim, supported
          Aggregations {
            holds: All claim
          }
          Produce summary
          Continue
        }

        Next_Step end
      }

      End "The summaries." {
        Read summaries
      }
      """
    When I run "aipr validate claims"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error condition_on_plain_value: claim is not an answer and cannot be aggregated"

  @AGS-044
  Scenario: A question through a list of decisions compared with a label it does not have is unknown_label
    Given a procedure folder "policies" with procedure.aip:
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
          any_poor:   Any verdicts.fit == maybe
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:27: error unknown_label: maybe is not a label of verdicts.fit (good, poor)"

  @AGS-045
  Scenario: A list collected from a choice compared with a label it does not have is unknown_label
    Given a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Rate each claim of a draft, then sum up."

      Start "Input." {
        claims: list "The claims in the draft."
        Next_Step each
      }

      For each Over claims As claim, At_Most 3, Collect rating Into ratings {
        Task_Agent rate "How well supported is this claim? {claim}" {
          Read claim
          Produce rating: choice [strong, weak] "How well supported the claim is."
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether any claim is weak." {
        Read ratings
        Aggregations {
          any_weak: Any ratings == maybe
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate claims"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error unknown_label: maybe is not a label of ratings (strong, weak)"

  @AGS-046
  Scenario: The item of a list of collected decisions, aggregated whole without a comparison, is comparison_required on its choice question
    Given a procedure folder "policies" with procedure.aip:
      """
      Procedure policies "Check the work against each policy, then sum up each verdict."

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

      For again Over verdicts As one, At_Most 5, Collect summary Into summaries {
        Aggregate summarize "What this one verdict says." {
          Read one
          Aggregations {
            holds: All one.follows With Probability_Above 0.7
            poor:  Any one
          }
          Produce summary
          Continue
        }

        Next_Step end
      }

      End "The summaries." {
        Read summaries
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:28: error comparison_required: one.fit is a choice and needs == or != with a label"

  @AGS-047
  Scenario: A true_or_false question through a list of decisions compared with anything but true or false is unknown_label
    Given a procedure folder "policies" with procedure.aip:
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
          any_poor:   Any verdicts.follows == maybe
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:27: error unknown_label: verdicts.follows is true_or_false and compares with true or false, not maybe"

  @AGS-048
  Scenario: A whole list of decisions compared with a label is unknown_label on its true_or_false question
    Given a procedure folder "policies" with procedure.aip:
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
          any_good:   Any verdicts == good
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:27: error unknown_label: verdicts.follows is true_or_false and compares with true or false, not good"

  @AGS-049
  Scenario: A whole list of decisions compared with true is unknown_label on its choice question
    Given a procedure folder "policies" with procedure.aip:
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
          any_true:   Any verdicts == true
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:27: error unknown_label: true is not a label of verdicts.fit (good, poor)"

  @AGS-050
  Scenario: A whole list of decisions with a choice question, aggregated without a comparison, is comparison_required
    Given a procedure folder "policies" with procedure.aip:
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
          all_hold:   All verdicts
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:27: error comparison_required: verdicts.fit is a choice and needs == or != with a label"

  @AGS-051
  Scenario: A choice question through a list of lists of decisions, aggregated without a comparison, is comparison_required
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
          any_poor:   Any rounds.fit
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 1
    And the output contains the line "procedure.aip:31: error comparison_required: rounds.fit is a choice and needs == or != with a label"

  @AGS-052
  Scenario: A whole list of lists of decisions compared with a label is unknown_label on its true_or_false question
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
          any_good:   Any rounds == good
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 1
    And the output contains the line "procedure.aip:31: error unknown_label: rounds.follows is true_or_false and compares with true or false, not good"

  @AGS-053
  Scenario: An aggregation over the value of a question through a list of lists of decisions is condition_on_plain_value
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
          any_poor:   Any rounds.fit.value
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 1
    And the output contains the line "procedure.aip:31: error condition_on_plain_value: rounds.fit.value is not an answer and cannot be aggregated"

  @AGS-054
  Scenario: A whole list of decisions three lists deep compared with a label is unknown_label on its true_or_false question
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
                fit: choice [good, poor] "How well does the work fit this policy? {policy}"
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
          any_good:   Any games == good
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate seasons"
    Then the exit code is 1
    And the output contains the line "procedure.aip:35: error unknown_label: games.follows is true_or_false and compares with true or false, not good"

  @AGS-055
  Scenario: A list of lists of choice answers aggregated without a comparison is comparison_required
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
            Produce ok: choice [good, poor] "How well the work fits the policy."
            Continue
          }

          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether every policy holds." {
        Read rounds
        Aggregations {
          all_good: All rounds
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate answers"
    Then the exit code is 1
    And the output contains the line "procedure.aip:26: error comparison_required: rounds is a choice and needs == or != with a label"

  @AGS-056
  Scenario: An aggregation over a list of lists of plain values is condition_on_plain_value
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
            Produce ok: string "What the policy says of the work."
            Continue
          }

          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "Whether every policy holds." {
        Read rounds
        Aggregations {
          all_hold: All rounds
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate answers"
    Then the exit code is 1
    And the output contains the line "procedure.aip:26: error condition_on_plain_value: rounds is not an answer and cannot be aggregated"
