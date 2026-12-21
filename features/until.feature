Feature: Validate conditions in Loop Until
  A Loop Until watches a condition on one answer: the answer, an optional
  comparison (== or != with a label, true or false) and an optional probability
  bar. aipr checks the condition with the rules of an aggregation line and the
  reference compiler's diagnostic codes, on the line of the loop header.

  @UNT-001
  Scenario: An Until with a comparison and a bar on a script's answer is valid
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until a measure says it is calm."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until tone == calm With Probability_Above 0.8, At_Most 3, Else_Fail {
        Execute measure "Measure the draft." {
          Read draft
          Run_Script scripts/measure.py
          Produce tone: choice [angry, calm] "The tone of the draft."
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    And the procedure "polish" has a script "scripts/measure.py" that prints {"tone": "calm", "passed": true}
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 4 steps"

  @UNT-002
  Scenario: An Until condition accepts != and the documented aliases of the bar
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until a measure says it is not angry."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until tone != angry w/ Prob 0.8, At_Most 3, Else_Fail {
        Execute measure "Measure the draft." {
          Read draft
          Run_Script scripts/measure.py
          Produce tone: choice [angry, calm] "The tone of the draft."
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    And the procedure "polish" has a script "scripts/measure.py" that prints {"tone": "calm", "passed": true}
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 4 steps"

  @UNT-003
  Scenario: An Until on a choice answer without a comparison is comparison_required
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until its tone, whatever that means."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until tone, At_Most 3, Else_Fail {
        Execute measure "Measure the draft." {
          Read draft
          Run_Script scripts/measure.py
          Produce tone: choice [angry, calm] "The tone of the draft."
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    And the procedure "polish" has a script "scripts/measure.py" that prints {"tone": "calm", "passed": true}
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error comparison_required: tone"

  @UNT-004
  Scenario: An Until that compares a choice with a label it does not have is unknown_label
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until it is happy."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until tone == happy, At_Most 3, Else_Fail {
        Execute measure "Measure the draft." {
          Read draft
          Run_Script scripts/measure.py
          Produce tone: choice [angry, calm] "The tone of the draft."
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    And the procedure "polish" has a script "scripts/measure.py" that prints {"tone": "calm", "passed": true}
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error unknown_label: happy"

  @UNT-005
  Scenario: An Until that compares a true_or_false answer with anything but true or false is unknown_label
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until it maybe passes."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until passed == maybe, At_Most 3, Else_Fail {
        Execute measure "Measure the draft." {
          Read draft
          Run_Script scripts/measure.py
          Produce tone: choice [angry, calm] "The tone of the draft."
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    And the procedure "polish" has a script "scripts/measure.py" that prints {"tone": "calm", "passed": true}
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error unknown_label: passed"

  @UNT-006
  Scenario: An Until with a comparison on a plain value is condition_on_plain_value
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until it reads done."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until draft == done, At_Most 3, Else_Fail {
        Task_Agent fix "Fix the draft: {draft}" {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error condition_on_plain_value: draft"

  @UNT-007
  Scenario: A probability bar in an Until on an agent's answer is confidence_on_agent_answer
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until the reviewer is sure it is approved."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until verdict == approved With Probability_Above 0.5, At_Most 3, Else_Fail {
        Task_Agent review "Review the draft: {draft}" {
          Read draft
          Produce verdict: choice [approved, rejected] "The reviewer's verdict."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error confidence_on_agent_answer: verdict"

  @UNT-008
  Scenario: An Until with a comparison on an agent's answer and no bar is valid
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until the reviewer approves it."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until verdict == approved, At_Most 3, Else_Fail {
        Task_Agent review "Review the draft: {draft}" {
          Read draft
          Produce verdict: choice [approved, rejected] "The reviewer's verdict."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 4 steps"

  @UNT-009
  Scenario: A probability bar in an Until on an input is confidence_on_input
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until an input says so."

      Start "Input." {
        draft: string "A draft."
        approved: true_or_false "Whether a person approved the draft."
        Next_Step revise
      }

      Loop revise Until approved With Probability_Above 0.5, At_Most 3, Else_Exit {
        Task_Agent fix "Fix the draft: {draft}" {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error confidence_on_input: approved"

  @UNT-010
  Scenario: A probability bar in an Until on an aggregation is confidence_on_aggregate
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until the summary is sure."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until summary.all_pass With Probability_Above 0.5, At_Most 3, Else_Fail {
        Task_Agent check "Check the draft: {draft}" {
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
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error confidence_on_aggregate: summary.all_pass"

  @UNT-011
  Scenario: An Until on an aggregation the key does not have is unknown_field
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until an aggregation nobody wrote holds."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until summary.all_good, At_Most 3, Else_Fail {
        Task_Agent check "Check the draft: {draft}" {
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
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error unknown_field: summary has no aggregation all_good"

  @UNT-012
  Scenario: An Until on the whole key of an Aggregate is condition_on_plain_value
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until the whole summary holds."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until summary, At_Most 3, Else_Fail {
        Task_Agent check "Check the draft: {draft}" {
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
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error condition_on_plain_value: summary"

  @UNT-013
  Scenario: An Until with a comparison and a bar on a decision's answer is valid
    Given a procedure folder "screen" with procedure.aip:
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
    When I run "aipr validate screen"
    Then the exit code is 0
    And the output contains "ok screen: 4 steps"

  @UNT-014
  Scenario: An Until on a decision's choice answer without a comparison is comparison_required
    Given a procedure folder "screen" with procedure.aip:
      """
      Procedure screen "Rewrite a reply until its tone, whatever that means."

      Start "Input." {
        reply: string "A reply."
        Next_Step calming
      }

      Loop calming Until classification.tone, At_Most 3, Else_Exit {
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
    When I run "aipr validate screen"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error comparison_required: classification.tone"

  @UNT-015
  Scenario: An Until on a question the decision does not have is unknown_field
    Given a procedure folder "screen" with procedure.aip:
      """
      Procedure screen "Rewrite a reply until it is polite."

      Start "Input." {
        reply: string "A reply."
        Next_Step calming
      }

      Loop calming Until classification.polite, At_Most 3, Else_Exit {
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
    When I run "aipr validate screen"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error unknown_field: classification has no question polite"

  @UNT-016
  Scenario: An Until on a whole decision is condition_on_plain_value
    Given a procedure folder "screen" with procedure.aip:
      """
      Procedure screen "Rewrite a reply until the whole decision holds."

      Start "Input." {
        reply: string "A reply."
        Next_Step calming
      }

      Loop calming Until classification, At_Most 3, Else_Exit {
        Decide classify "How does the reply sound?" {
          Read reply
          Answer_Questions {
            calm: true_or_false "Does the reply sound calm?"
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
    When I run "aipr validate screen"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error condition_on_plain_value: classification"

  @UNT-017
  Scenario: The text graph writes the Until condition in its canonical form
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until a measure says it is calm."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until tone == calm w/ Prob 0.80, At_Most 3, Else_Exit {
        Execute measure "Measure the draft." {
          Read draft
          Run_Script scripts/measure.py
          Produce tone: choice [angry, calm] "The tone of the draft."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    And the procedure "polish" has a script "scripts/measure.py" that prints {"tone": "calm"}
    When I run "aipr graph polish"
    Then the exit code is 0
    And the output contains the line "revise [loop] Until tone == calm With Probability_Above 0.80, At_Most 3, Else_Exit -> measure, exit -> end"

  @UNT-018
  Scenario: The Mermaid graph writes the Until condition in the loop's head
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until a measure says it is not angry."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until tone != angry, At_Most 3 {
        Execute measure "Measure the draft." {
          Read draft
          Run_Script scripts/measure.py
          Produce tone: choice [angry, calm] "The tone of the draft."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    And the procedure "polish" has a script "scripts/measure.py" that prints {"tone": "calm"}
    When I run "aipr graph polish --format mermaid"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      subgraph Loop_revise ["Loop revise"]
      revise{{"Until tone != angry, At_Most 3"}}
      """

  @UNT-019
  Scenario: An Until on the value of a question of a decision is condition_on_plain_value
    Given a procedure folder "queue" with procedure.aip:
      """
      Procedure queue "Work on a ticket until the model says it is ready."

      Start "Input." {
        ticket: string "The ticket."
        Next_Step work
      }

      Loop work Until verdict.ready.value, At_Most 2, Else_Exit {
        Decide check "Check the ticket." {
          Read ticket
          Answer_Questions {
            ready: true_or_false "Is the ticket ready?"
          }
          Produce verdict
          Continue
        }

        Next_Step end
      }

      End "The ticket." {
        Read ticket
      }
      """
    When I run "aipr validate queue"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error condition_on_plain_value: verdict.ready.value is the Until of Loop work but it is a plain value"

  @UNT-020
  Scenario: An Until on the confidence of a question of a decision is condition_on_plain_value
    Given a procedure folder "queue" with procedure.aip:
      """
      Procedure queue "Work on a ticket until the model is sure it is ready."

      Start "Input." {
        ticket: string "The ticket."
        Next_Step work
      }

      Loop work Until verdict.ready.confidence, At_Most 2, Else_Exit {
        Decide check "Check the ticket." {
          Read ticket
          Answer_Questions {
            ready: true_or_false "Is the ticket ready?"
          }
          Produce verdict
          Continue
        }

        Next_Step end
      }

      End "The ticket." {
        Read ticket
      }
      """
    When I run "aipr validate queue"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error condition_on_plain_value: verdict.ready.confidence is the Until of Loop work but it is a plain value"

  @UNT-021
  Scenario: An Until on the value of a question the decision does not have is unknown_field on the question
    Given a procedure folder "queue" with procedure.aip:
      """
      Procedure queue "Work on a ticket until the model says it is done."

      Start "Input." {
        ticket: string "The ticket."
        Next_Step work
      }

      Loop work Until verdict.done.value, At_Most 2, Else_Exit {
        Decide check "Check the ticket." {
          Read ticket
          Answer_Questions {
            ready: true_or_false "Is the ticket ready?"
          }
          Produce verdict
          Continue
        }

        Next_Step end
      }

      End "The ticket." {
        Read ticket
      }
      """
    When I run "aipr validate queue"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unknown_field: verdict has no question done"

@UNT-022
  Scenario: An Until on a field a question of a decision does not have is unknown_field: its fields are value and confidence
    Given a procedure folder "queue" with procedure.aip:
      """
      Procedure queue "Work on a ticket until the model says it is ready."

      Start "Input." {
        ticket: string "The ticket."
        Next_Step work
      }

      Loop work Until verdict.ready.checked, At_Most 2, Else_Exit {
        Decide check "Check the ticket." {
          Read ticket
          Answer_Questions {
            ready: true_or_false "Is the ticket ready?"
          }
          Produce verdict
          Continue
        }

        Next_Step end
      }

      End "The ticket." {
        Read ticket
      }
      """
    When I run "aipr validate queue"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unknown_field: verdict.ready is a true_or_false answer; its fields are value and confidence"

  @UNT-023
  Scenario: An Until on the value of an aggregation is condition_on_plain_value
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until every check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until summary.all_pass.value, At_Most 3, Else_Fail {
        Task_Agent check "Check the draft: {draft}" {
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
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error condition_on_plain_value: summary.all_pass.value is the Until of Loop revise but it is a plain value"

  @UNT-024
  Scenario: An Until on the confidence of an aggregation is condition_on_plain_value
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until every check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until summary.all_pass.confidence, At_Most 3, Else_Fail {
        Task_Agent check "Check the draft: {draft}" {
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
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error condition_on_plain_value: summary.all_pass.confidence is the Until of Loop revise but it is a plain value"

  @UNT-025
  Scenario: An Until on the value of an aggregation the key does not have is unknown_field on the aggregation
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until every check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until summary.all_good.value, At_Most 3, Else_Fail {
        Task_Agent check "Check the draft: {draft}" {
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
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unknown_field: summary has no aggregation all_good"

  @UNT-026
  Scenario: An Until on a field an aggregation does not have is unknown_field: its fields are value and confidence
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until every check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until summary.all_pass.checked, At_Most 3, Else_Fail {
        Task_Agent check "Check the draft: {draft}" {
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
          Next_Step fix
        }

        Task_Agent fix "Fix the draft: {draft}" {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unknown_field: summary.all_pass is a true_or_false answer; its fields are value and confidence"
