Feature: Validate Aggregate steps
  An Aggregate combines answers into one key whose fields are its aggregations:
  All, Any or None over the answers in a source, each answer tested on its own
  against a condition. A Route or an Until reads one aggregation through the
  key, <key>.<aggregation>. aipr checks Aggregate steps with the reference
  compiler's diagnostic codes.

  @AGG-001
  Scenario: An Aggregate over an agent's answer, read by a Route through one aggregation, is valid
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Ship a draft the agent passes, hold one it does not."

      Start "Input." {
        draft: string "A draft."
        Next_Step judge
      }

      Task_Agent judge "Does the draft pass? {draft}" {
        Read draft
        Produce passed: true_or_false "Whether the draft passes."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft passes." {
        Read passed
        Aggregations {
          all_pass: All passed
        }
        Produce summary
        Next_Step by_summary
      }

      Route by_summary "Ship or hold." {
        Read summary.all_pass
        true  -> end
        false -> end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 0
    And the output contains "ok review: 5 steps"

  @AGG-002
  Scenario: Aggregate keywords are case-insensitive and accept the documented aliases
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Ship a draft the script is sure of."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step measure
      }

      Execute measure "Measure the draft." {
        Read draft
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm] "The tone of the draft."
        Next_Step summarize
      }

      aggregate summarize "Whether the draft is calm." {
        Read tone
        AGGREGATIONS {
          calm: all tone == calm w/ Prob 0.7
          not_angry: NONE tone == angry With Probability 0.5
        }
        Return summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    And the procedure "review" has a script "scripts/measure.py" that prints {"tone": "calm"}
    When I run "aipr validate review"
    Then the exit code is 0
    And the output contains "ok review: 4 steps"

  @AGG-003
  Scenario: A probability bar on an agent's answer is confidence_on_agent_answer
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Bar an agent's answer."

      Start "Input." {
        draft: string "A draft."
        Next_Step judge
      }

      Task_Agent judge "Does the draft pass? {draft}" {
        Read draft
        Produce passed: true_or_false "Whether the draft passes."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft passes." {
        Read passed
        Aggregations {
          all_pass: All passed With Probability_Above 0.7
        }
        Produce summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:17: error confidence_on_agent_answer: passed"

  @AGG-004
  Scenario: A probability bar on a list collected from an agent's answer is confidence_on_agent_answer
    Given a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Bar the agent's verdicts."

      Start "Input." {
        claims: list "The claims."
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

      Aggregate summarize "Whether the claims hold." {
        Read verdicts
        Aggregations {
          all_hold: All verdicts With Probability_Above 0.7
        }
        Produce summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate claims"
    Then the exit code is 1
    And the output contains "procedure.aip:21: error confidence_on_agent_answer: verdicts"

  @AGG-005
  Scenario: A probability bar on an input is confidence_on_input
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Bar an input."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Aggregations {
          signed: All approved With Probability_Above 0.5
        }
        Produce summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error confidence_on_input: approved"

  @AGG-006
  Scenario: A probability bar on an aggregation's answer is confidence_on_aggregate
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Bar an aggregation."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Aggregations {
          approved: All approved
        }
        Produce summary
        Next_Step recheck
      }

      Aggregate recheck "Whether the summary holds." {
        Read summary
        Aggregations {
          sure: All summary.approved With Probability_Above 0.5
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
    And the output contains "procedure.aip:20: error confidence_on_aggregate: summary.approved"

  @AGG-007
  Scenario: A choice answer in an aggregation without a comparison is comparison_required
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Aggregate a choice without saying which label."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step measure
      }

      Execute measure "Measure the draft." {
        Read draft
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm] "The tone of the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is calm." {
        Read tone
        Aggregations {
          calm: All tone
        }
        Produce summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    And the procedure "review" has a script "scripts/measure.py" that prints {"tone": "calm"}
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:19: error comparison_required: tone"

  @AGG-008
  Scenario: A comparison with a label the choice does not have is unknown_label
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Compare a choice with a label it does not have."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step measure
      }

      Execute measure "Measure the draft." {
        Read draft
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm] "The tone of the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is happy." {
        Read tone
        Aggregations {
          cheerful: Any tone == happy
        }
        Produce summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    And the procedure "review" has a script "scripts/measure.py" that prints {"tone": "calm"}
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:19: error unknown_label: happy"

  @AGG-009
  Scenario: A true_or_false answer compared with anything but true or false is unknown_label
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Compare a true_or_false with a word."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Aggregations {
          maybe: Any approved == maybe
        }
        Produce summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error unknown_label: approved"

  @AGG-010
  Scenario: An aggregation whose source is not in Read is source_not_read
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Aggregate a key the step does not read."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        note: string "A note."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read note
        Aggregations {
          signed: All approved
        }
        Produce summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:12: error source_not_read: the source approved"

  @AGG-011
  Scenario: An aggregation over a plain value is condition_on_plain_value
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Aggregate what is not an answer."

      Start "Input." {
        note: string "A note."
        Next_Step summarize
      }

      Aggregate summarize "Whether the note holds." {
        Read note
        Aggregations {
          noted: All note
        }
        Produce summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error condition_on_plain_value: note"

  @AGG-012
  Scenario: A Route that reads a whole aggregation key is condition_on_plain_value
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Route on the whole summary."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Aggregations {
          approved: All approved
        }
        Produce summary
        Next_Step by_summary
      }

      Route by_summary "Ship or hold." {
        Read summary
        true  -> end
        false -> end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:18: error condition_on_plain_value: summary"

  @AGG-013
  Scenario: A read of an aggregation the key does not have is unknown_field
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Read an aggregation that does not exist."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Aggregations {
          approved: All approved
        }
        Produce summary
        Next_Step by_summary
      }

      Route by_summary "Ship or hold." {
        Read summary.shipped
        true  -> end
        false -> end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:18: error unknown_field: summary has no aggregation shipped"

  @AGG-014
  Scenario: A Route on an aggregation needs a branch for true and for false
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Route on an aggregation with one branch."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Aggregations {
          approved: All approved
        }
        Produce summary
        Next_Step by_summary
      }

      Route by_summary "Ship or hold." {
        Read summary.approved
        true -> end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "error missing_branch: by_summary has no branch for false"

  @AGG-015
  Scenario: Two aggregations with the same name in one step are duplicate_aggregation
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Name an aggregation twice."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Aggregations {
          signed: All approved
          signed: Any approved
        }
        Produce summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:12: error duplicate_aggregation: the aggregation signed"

  @AGG-016
  Scenario: An Aggregate without an Aggregations block is missing_clause
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Aggregate nothing."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Produce summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error missing_clause: Aggregate summarize has no aggregations"

  @AGG-017
  Scenario: An Aggregate without Produce is missing_clause, and its readers are not reported again
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Aggregate into no key."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Aggregations {
          approved: All approved
        }
        Next_Step by_summary
      }

      Route by_summary "Ship or hold." {
        Read summary.approved
        true  -> end
        false -> end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error missing_clause: Aggregate summarize names no key"
    And the output does not contain "unknown_key"

  @AGG-018
  Scenario: An Aggregate's Produce with a type is a syntax_error
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Give the aggregation key a type."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Aggregations {
          approved: All approved
        }
        Produce summary: aggregation
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:13: error syntax_error"

  @AGG-019
  Scenario: The graph draws an Aggregate as a step of kind aggregate
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Ship a draft the agent passes, hold one it does not."

      Start "Input." {
        draft: string "A draft."
        Next_Step judge
      }

      Task_Agent judge "Does the draft pass? {draft}" {
        Read draft
        Produce passed: true_or_false "Whether the draft passes."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft passes." {
        Read passed
        Aggregations {
          all_pass: All passed
        }
        Produce summary
        Next_Step by_summary
      }

      Route by_summary "Ship or hold." {
        Read summary.all_pass
        true  -> end
        false -> end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr graph review"
    Then the exit code is 0
    And the output contains the line "judge [agent] -> summarize"
    And the output contains the line "summarize [aggregate] -> by_summary"
    And the output contains the line "by_summary [route] true -> end, false -> end"

  @AGG-020
  Scenario: The Mermaid graph draws an Aggregate as a plain node
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Ship a draft the agent passes, hold one it does not."

      Start "Input." {
        draft: string "A draft."
        Next_Step judge
      }

      Task_Agent judge "Does the draft pass? {draft}" {
        Read draft
        Produce passed: true_or_false "Whether the draft passes."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft passes." {
        Read passed
        Aggregations {
          all_pass: All passed
        }
        Produce summary
        Next_Step by_summary
      }

      Route by_summary "Ship or hold." {
        Read summary.all_pass
        true  -> end
        false -> end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr graph review --format mermaid"
    Then the exit code is 0
    And the output contains the line "judge --> summarize"
    And the output contains the line "summarize --> by_summary"
    And the output contains the line "by_summary -->|true| End"

  @AGG-021
  Scenario: An aggregation over a list that was not collected from answers is condition_on_plain_value
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Aggregate a list that holds no answers."

      Start "Input." {
        flags: list "Some flags."
        Next_Step summarize
      }

      Aggregate summarize "Whether any flag is set." {
        Read flags
        Aggregations {
          flagged: Any flags
        }
        Produce summary
        Next_Step end
      }

      End "The verdict." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error condition_on_plain_value: flags"

  @AGG-022
  Scenario: A read of a field an aggregation does not have is unknown_field: its fields are value and confidence
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Read a field of an aggregation."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Aggregations {
          all_approved: All approved
        }
        Produce summary
        Next_Step by_summary
      }

      Route by_summary "Ship or hold." {
        Read summary.all_approved
        true  -> end
        false -> end
      }

      End "The verdict." {
        Read summary.all_approved.checked
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:24: error unknown_field: summary.all_approved is a true_or_false answer; its fields are value and confidence"

  @AGG-023
  Scenario: A read of the value of an aggregation the key does not have is unknown_field on the aggregation
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Read a field of an aggregation."

      Start "Input." {
        approved: true_or_false "Whether a person approved the draft."
        Next_Step summarize
      }

      Aggregate summarize "Whether the draft is approved." {
        Read approved
        Aggregations {
          all_approved: All approved
        }
        Produce summary
        Next_Step by_summary
      }

      Route by_summary "Ship or hold." {
        Read summary.all_approved
        true  -> end
        false -> end
      }

      End "The verdict." {
        Read summary.shipped.value
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:24: error unknown_field: summary has no aggregation shipped"
