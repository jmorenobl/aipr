Feature: Validate score answers
  A score is an answer whose labels are the levels of a rubric, in order (AIP 0.9
  spec, 2.4, "Three answer types" and "A score speaks labels"). A Decide asks a score
  question as `<name>: score [<level>, …] "<instruction>"`, with criteria for some
  levels (2.1, "Steps"), and an Execute, a Task_Agent or Start declares a score key the
  same way (2.1, "Produce"). Everything that holds for a choice holds for a score: a
  Route on it needs a branch per level, a condition on it compares it with == or !=
  and a level (2.1, "Conditions"), and its readable fields are value and confidence
  (2.4, "What reads them"). aipr checks it with the codes of the spec's table (2.2):
  question_labels, unknown_label, missing_branch, comparison_required, unknown_field,
  confidence_on_agent_answer and confidence_on_input. The rule on the labels of a
  declared key is new for choice too.

  @SCO-001
  Scenario: A Decide with a score question, criteria and a Route with a branch per level is valid
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate how urgent a message is and branch on it."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Rate the message." {
        Read message
        Answer_Questions {
          urgency: score [low, medium, high] "How urgent is the message?"
            low:  "It can wait."
            high: "It needs an answer now."
        }
        Produce rating
        Next_Step pick
      }

      Route pick "Branch on the urgency." {
        Read rating.urgency
        Confidence_Below 0.5 -> end
        low    -> end
        medium -> end
        high   -> end
      }

      End "The rating." {
        Read rating
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 4 steps"

  @SCO-002
  Scenario: A score question with fewer than two levels is refused on its line
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate how urgent a message is."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Rate the message." {
        Read message
        Answer_Questions {
          urgency: score [high] "How urgent is the message?"
        }
        Produce rating
        Next_Step end
      }

      End "The rating." {
        Read rating
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error question_labels: urgency: a score question needs at least two labels"

  @SCO-003
  Scenario: A score question that lists a level twice is refused on its line
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate how urgent a message is."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Rate the message." {
        Read message
        Answer_Questions {
          urgency: score [low, high, low] "How urgent is the message?"
        }
        Produce rating
        Next_Step end
      }

      End "The rating." {
        Read rating
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error question_labels: urgency: a label is repeated"

  @SCO-004
  Scenario: A criterion for a level the score question does not have is refused on the criterion's line
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate how urgent a message is."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Rate the message." {
        Read message
        Answer_Questions {
          urgency: score [low, medium, high] "How urgent is the message?"
            low:    "It can wait."
            urgent: "It needs an answer now."
        }
        Produce rating
        Next_Step end
      }

      End "The rating." {
        Read rating
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:13: error unknown_label: urgent"

  @SCO-005
  Scenario: A Route on a decision's score answer needs a branch for every level
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate how urgent a message is and branch on it."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Rate the message." {
        Read message
        Answer_Questions {
          urgency: score [low, medium, high] "How urgent is the message?"
        }
        Produce rating
        Next_Step pick
      }

      Route pick "Branch on the urgency." {
        Read rating.urgency
        low  -> end
        high -> end
      }

      End "The rating." {
        Read rating
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:18: error missing_branch: pick has no branch for medium of rating.urgency"

  @SCO-006
  Scenario: A Route branch that names a level by its number is refused, because a score speaks labels
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate how urgent a message is and branch on it."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Rate the message." {
        Read message
        Answer_Questions {
          urgency: score [low, medium, high] "How urgent is the message?"
        }
        Produce rating
        Next_Step pick
      }

      Route pick "Branch on the urgency." {
        Read rating.urgency
        low    -> end
        medium -> end
        high   -> end
        2      -> end
      }

      End "The rating." {
        Read rating
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:22: error unknown_label: 2 is not a label of rating.urgency (low, medium, high)"

  @SCO-007
  Scenario: Reading the score field of a score answer is refused, because its fields are value and confidence
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate how urgent a message is and reply."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Rate the message." {
        Read message
        Answer_Questions {
          urgency: score [low, medium, high] "How urgent is the message?"
        }
        Produce rating
        Next_Step reply
      }

      Task_Agent reply "Reply to the customer. {message}" {
        Read message, rating.urgency.score
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:18: error unknown_field: rating.urgency is a score answer; its fields are value and confidence"

  @SCO-008
  Scenario: Reading the value and the confidence of a score answer is valid
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate how urgent a message is and reply."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Rate the message." {
        Read message
        Answer_Questions {
          urgency: score [low, medium, high] "How urgent is the message?"
        }
        Produce rating
        Next_Step reply
      }

      Task_Agent reply "Reply to the customer. {message}" {
        Read message, rating.urgency.value, rating.urgency.confidence
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 4 steps"

  @SCO-009
  Scenario: An Until on a decision's score answer without a comparison is comparison_required
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a reply until the model rates it, whatever that means."

      Start "Input." {
        reply: string "A reply."
        Next_Step calming
      }

      Loop calming Until rating.urgency, At_Most 3, Else_Fail {
        Decide rate "How urgent does the reply sound?" {
          Read reply
          Answer_Questions {
            urgency: score [low, medium, high] "How urgent does the reply sound?"
          }
          Produce rating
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error comparison_required: rating.urgency is a score, so the Until of Loop calming must compare it with == or !="

  @SCO-010
  Scenario: An Until that compares a decision's score answer with something that is not a level is unknown_label
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a reply until the model rates it urgent."

      Start "Input." {
        reply: string "A reply."
        Next_Step calming
      }

      Loop calming Until rating.urgency != urgent, At_Most 3, Else_Fail {
        Decide rate "How urgent does the reply sound?" {
          Read reply
          Answer_Questions {
            urgency: score [low, medium, high] "How urgent does the reply sound?"
          }
          Produce rating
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error unknown_label: urgent is not a label of rating.urgency (low, medium, high)"

  @SCO-011
  Scenario: An Until that compares a decision's score answer with a level and a bar is valid
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a reply until the model is sure it no longer sounds urgent."

      Start "Input." {
        reply: string "A reply."
        Next_Step calming
      }

      Loop calming Until rating.urgency != high With Probability_Above 0.6, At_Most 3, Else_Fail {
        Decide rate "How urgent does the reply sound?" {
          Read reply
          Answer_Questions {
            urgency: score [low, medium, high] "How urgent does the reply sound?"
          }
          Produce rating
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
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 4 steps"

  @SCO-012
  Scenario: A whole decision with a score question, aggregated without a comparison, is comparison_required
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate a message and sum up what the model said."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Rate the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge?"
          urgency: score [low, medium, high] "How urgent is the message?"
        }
        Produce rating
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read rating
        Aggregations {
          all_hold: All rating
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
    And the output contains "procedure.aip:21: error comparison_required: rating.urgency is a score and needs == or != with a label"

  @SCO-013
  Scenario: Aggregations over one score answer and over a score question through a list of decisions are valid
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate a message and each of its follow-ups, then sum up."

      Start "Input." {
        message: string "The customer's message."
        follow_ups: list "The follow-up messages, one string each."
        Next_Step rate
      }

      Decide rate "Rate the message." {
        Read message
        Answer_Questions {
          urgency: score [low, medium, high] "How urgent is the message?"
        }
        Produce rating
        Next_Step each
      }

      For each Over follow_ups As follow_up, At_Most 5, Collect verdict Into ratings {
        Decide rate_follow_up "Rate one follow-up." {
          Read follow_up
          Answer_Questions {
            urgency: score [low, medium, high] "How urgent is the follow-up?"
          }
          Produce verdict
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "How urgent the conversation is." {
        Read rating, ratings
        Aggregations {
          urgent:   All rating.urgency == high With Probability_Above 0.6
          any_high: Any ratings.urgency == high With Probability_Above 0.5
          calm:     None ratings.urgency != low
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
    And the output contains "ok triage: 5 steps"

  @SCO-014
  Scenario: An aggregation that compares a score answer with something that is not a level is unknown_label
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate a message and sum up what the model said."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Rate the message." {
        Read message
        Answer_Questions {
          urgency: score [low, medium, high] "How urgent is the message?"
        }
        Produce rating
        Next_Step summarize
      }

      Aggregate summarize "What the model said." {
        Read rating
        Aggregations {
          urgent: All rating.urgency == urgent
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
    And the output contains "procedure.aip:20: error unknown_label: urgent is not a label of rating.urgency (low, medium, high)"

  @SCO-015
  Scenario: A script's score key in an Until with a comparison and a bar, and in a Route with a branch per level, is valid
    Given a procedure folder "sharpen" with procedure.aip:
      """
      Procedure sharpen "Rewrite a message until a measure rates it urgent, then branch on it."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step sharpening
      }

      Loop sharpening Until urgency == high With Probability_Above 0.6, At_Most 3, Else_Exit {
        Execute measure "Measure how urgent the message is." {
          Read message
          Run_Script scripts/measure.py
          Produce urgency: score [low, medium, high] "How urgent the message is."
          Next_Step rewrite
        }

        Task_Agent rewrite "Make this message more urgent: {message}" {
          Read message
          Produce message: string "The rewritten message."
          Continue
        }

        Next_Step pick
      }

      Route pick "Branch on the urgency." {
        Read urgency
        Confidence_Below 0.5 -> end
        low    -> end
        medium -> end
        high   -> end
      }

      End "The message." {
        Read message
      }
      """
    And the procedure "sharpen" has a script "scripts/measure.py" that prints {"urgency": "high"}
    When I run "aipr validate sharpen"
    Then the exit code is 0
    And the output contains "ok sharpen: 5 steps"

  @SCO-016
  Scenario: An Until on a script's score key without a comparison is comparison_required
    Given a procedure folder "sharpen" with procedure.aip:
      """
      Procedure sharpen "Rewrite a message until a measure rates it, whatever that means."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step sharpening
      }

      Loop sharpening Until urgency, At_Most 3, Else_Exit {
        Execute measure "Measure how urgent the message is." {
          Read message
          Run_Script scripts/measure.py
          Produce urgency: score [low, medium, high] "How urgent the message is."
          Next_Step rewrite
        }

        Task_Agent rewrite "Make this message more urgent: {message}" {
          Read message
          Produce message: string "The rewritten message."
          Continue
        }

        Next_Step end
      }

      End "The message." {
        Read message
      }
      """
    And the procedure "sharpen" has a script "scripts/measure.py" that prints {"urgency": "high"}
    When I run "aipr validate sharpen"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error comparison_required: urgency is a score, so the Until of Loop sharpening must compare it with == or !="

  @SCO-017
  Scenario: A Route on a script's score key needs a branch for every level
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Measure how urgent a message is and branch on it."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure how urgent the message is." {
        Read message
        Run_Script scripts/measure.py
        Produce urgency: score [low, medium, high] "How urgent the message is."
        Next_Step pick
      }

      Route pick "Branch on the urgency." {
        Read urgency
        low  -> end
        high -> end
      }

      End "The urgency." {
        Read urgency
      }
      """
    And the procedure "triage" has a script "scripts/measure.py" that prints {"urgency": "high"}
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:17: error missing_branch: pick has no branch for medium of urgency"

  @SCO-018
  Scenario: A confidence check on an agent's score answer is refused
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Have an agent rate how urgent a message is and branch on it."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Task_Agent rate "How urgent is this message? {message}" {
        Read message
        Produce urgency: score [low, medium, high] "How urgent the message is."
        Next_Step pick
      }

      Route pick "Branch on the urgency." {
        Read urgency
        Confidence_Below 0.5 -> end
        low    -> end
        medium -> end
        high   -> end
      }

      End "The urgency." {
        Read urgency
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:16: error confidence_on_agent_answer: urgency"

  @SCO-019
  Scenario: A probability bar on a score input of Start is refused
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Sum up how urgent a person said the message is."

      Start "Input." {
        message: string "The customer's message."
        urgency: score [low, medium, high] "How urgent a person said the message is."
        Next_Step summarize
      }

      Aggregate summarize "Whether the message is surely urgent." {
        Read urgency
        Aggregations {
          urgent: All urgency == high With Probability_Above 0.5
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
    And the output contains "procedure.aip:12: error confidence_on_input: urgency"

  @SCO-020
  Scenario: A score key declared without levels is refused on its Produce line
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Measure how urgent a message is."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure how urgent the message is." {
        Read message
        Run_Script scripts/measure.py
        Produce urgency: score "How urgent the message is."
        Next_Step end
      }

      End "The urgency." {
        Read urgency
      }
      """
    And the procedure "triage" has a script "scripts/measure.py" that prints {"urgency": "high"}
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:12: error question_labels: urgency: a score key needs at least two labels"

  @SCO-021
  Scenario: A choice input of Start with one label is refused on its line
    Given a procedure folder "reply" with procedure.aip:
      """
      Procedure reply "Reply to a message in the tone a person asked for."

      Start "Input." {
        message: string "The customer's message."
        tone: choice [calm] "The tone to reply in."
        Next_Step reply
      }

      Task_Agent reply "Reply to the customer in a {tone} tone. {message}" {
        Read message, tone
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply." {
        Read reply
      }
      """
    When I run "aipr validate reply"
    Then the exit code is 1
    And the output contains "procedure.aip:5: error question_labels: tone: a choice key needs at least two labels"

  @SCO-022
  Scenario: Labels on a key of a type that takes none are refused on its line
    Given a procedure folder "reply" with procedure.aip:
      """
      Procedure reply "Reply to a message and name who wrote it."

      Start "Input." {
        message: string "The customer's message."
        Next_Step reply
      }

      Task_Agent reply "Reply to the customer. {message}" {
        Read message
        Produce reply: string "The reply."
        Produce name: string [support, sales] "Who wrote the reply."
        Next_Step end
      }

      End "The reply." {
        Read reply, name
      }
      """
    When I run "aipr validate reply"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error question_labels: name: a string key takes no labels"

  @SCO-023
  Scenario: A score key that lists a level twice is refused on its Produce line
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Measure how urgent a message is."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure how urgent the message is." {
        Read message
        Run_Script scripts/measure.py
        Produce urgency: score [low, high, low] "How urgent the message is."
        Next_Step end
      }

      End "The urgency." {
        Read urgency
      }
      """
    And the procedure "triage" has a script "scripts/measure.py" that prints {"urgency": "high"}
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:12: error question_labels: urgency: a label is repeated"

  @SCO-024
  Scenario: An aggregation over a script's score key without a comparison is comparison_required
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Measure how urgent a message is and sum it up."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure how urgent the message is." {
        Read message
        Run_Script scripts/measure.py
        Produce urgency: score [low, medium, high] "How urgent the message is."
        Next_Step summarize
      }

      Aggregate summarize "Whether the message is urgent." {
        Read urgency
        Aggregations {
          urgent: All urgency
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "triage" has a script "scripts/measure.py" that prints {"urgency": "high"}
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains "procedure.aip:19: error comparison_required: urgency is a score and needs == or != with a label"
