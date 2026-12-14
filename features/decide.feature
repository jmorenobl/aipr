Feature: Validate Decide steps
  A Decide asks a decision model one question per line of its Answer_Questions block
  and writes one key whose fields are the answers. A step reads the whole decision
  (Read classification) or one answer (Read classification.tone), and a Route branches
  on one answer. aipr checks Decide steps with the reference compiler's diagnostic codes;
  score questions and History are not supported yet.

  @DEC-001
  Scenario: A Decide whose answer a Route reads, with criteria and a named instruction, is valid
    Given a procedure folder "support" with procedure.aip:
      """
      Procedure support "Classify a message and branch on its tone."

      tone_question = "How does the customer sound?"

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
            true:  "It names a charge, an invoice or a refund."
            false: "It is about something else."
          tone: choice [angry, calm] tone_question
            angry: "Frustrated or threatening to leave."
            calm:  "Neutral or polite."
        }
        Produce classification
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read classification.tone
        Confidence_Below 0.8 -> end
        angry -> end
        calm  -> end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate support"
    Then the exit code is 0
    And the output contains "ok support: 4 steps"

  @DEC-002
  Scenario: Decide keywords are case-insensitive and accept the documented aliases
    Given a procedure folder "support" with procedure.aip:
      """
      Procedure support "Classify a message and branch on its tone."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      decide With classify "Classify the message." {
        read message
        Questions {
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Return classification
        next classify_route
      }

      route classify_route "Branch on the tone." {
        Read classification.tone
        confidence_below 0.8 -> end
        angry -> end
        calm  -> end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate support"
    Then the exit code is 0
    And the output contains "ok support: 4 steps"

  @DEC-003
  Scenario: A Decide with History is reported as unsupported
    Given a procedure folder "support" with procedure.aip:
      """
      Procedure support "Classify a message with the run so far."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
        History true
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate support"
    Then the exit code is 1
    And the output contains "error unsupported"
    And the output contains "History"

  @DEC-004
  Scenario: A Decide that reads nothing is valid with a warning
    Given a procedure folder "blind" with procedure.aip:
      """
      Procedure blind "Ask the model without showing it anything."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify nothing." {
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read message, classification
      }
      """
    When I run "aipr validate blind"
    Then the exit code is 0
    And the output contains "procedure.aip:8: warning decide_reads_nothing: Decide classify has no Read"
    And the output contains "ok blind: 3 steps"

  @DEC-005
  Scenario: The warning of a Decide that reads nothing is in the JSON diagnostics
    Given a procedure folder "blind" with procedure.aip:
      """
      Procedure blind "Ask the model without showing it anything."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify nothing." {
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read message, classification
      }
      """
    When I run "aipr validate blind --json"
    Then the exit code is 0
    And the output is a JSON object whose "ok" is true
    And its "diagnostics" include one with "code" "decide_reads_nothing" and "severity" "warning"

  @DEC-006
  Scenario: A Decide without questions is refused
    Given a procedure folder "mute" with procedure.aip:
      """
      Procedure mute "A decision that asks nothing."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate mute"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error missing_clause: Decide classify asks no question"

  @DEC-007
  Scenario: A Decide without Produce is refused once, not again at each reader of its key
    Given a procedure folder "keyless" with procedure.aip:
      """
      Procedure keyless "A decision that names no key."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate keyless"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error missing_clause: Decide classify names no key"
    And the output does not contain "unknown_key"

  @DEC-008
  Scenario: A Decide's Produce with a type is a syntax error
    Given a procedure folder "typed" with procedure.aip:
      """
      Procedure typed "A decision key with a type."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
        Produce classification: object "The classification."
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate typed"
    Then the exit code is 1
    And the output contains "procedure.aip:13: error syntax_error"

  @DEC-009
  Scenario: A choice question with fewer than two labels is refused
    Given a procedure folder "one_label" with procedure.aip:
      """
      Procedure one_label "A choice with one label."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry] "How does the customer sound?"
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate one_label"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error question_labels: tone"

  @DEC-010
  Scenario: A true_or_false question with labels is refused
    Given a procedure folder "labelled" with procedure.aip:
      """
      Procedure labelled "A true_or_false with labels."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false [yes, no] "Is it about a charge or a refund?"
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate labelled"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error question_labels: billing"

  @DEC-011
  Scenario: A question asked twice in one Decide is refused at the second
    Given a procedure folder "twice" with procedure.aip:
      """
      Procedure twice "The same question twice."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "How does the customer sound?"
          tone: true_or_false "Is the customer upset?"
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate twice"
    Then the exit code is 1
    And the output contains "procedure.aip:12: error duplicate_question: tone"

  @DEC-012
  Scenario: A criterion for a label the question does not have is refused
    Given a procedure folder "furious" with procedure.aip:
      """
      Procedure furious "A criterion for a label that does not exist."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "How does the customer sound?"
            angry:   "Frustrated."
            furious: "Very frustrated."
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate furious"
    Then the exit code is 1
    And the output contains "procedure.aip:13: error unknown_label: furious"

  @DEC-013
  Scenario: Reading a question the decision does not have is refused
    Given a procedure folder "mood" with procedure.aip:
      """
      Procedure mood "Read a question that was never asked."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step reply
      }

      Task_Agent reply "Reply to the customer." {
        Read classification.mood
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply." {
        Read reply
      }
      """
    When I run "aipr validate mood"
    Then the exit code is 1
    And the output contains "procedure.aip:18: error unknown_field: classification has no question mood"

  @DEC-014
  Scenario: A Route that reads a whole decision is refused
    Given a procedure folder "whole" with procedure.aip:
      """
      Procedure whole "Route on the whole decision."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read classification
        angry -> end
        calm  -> end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate whole"
    Then the exit code is 1
    And the output contains "procedure.aip:18: error condition_on_plain_value: classification"

  @DEC-015
  Scenario: A Route on a decision's answer needs a branch for every label
    Given a procedure folder "half" with procedure.aip:
      """
      Procedure half "A branch is missing."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read classification.tone
        angry -> end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate half"
    Then the exit code is 1
    And the output contains "error missing_branch"
    And the output contains "calm"

  @DEC-016
  Scenario: A Route branch for a value the decision's answer cannot take is refused
    Given a procedure folder "maybe" with procedure.aip:
      """
      Procedure maybe "A branch for a value that does not exist."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
        Produce classification
        Next_Step by_billing
      }

      Route by_billing "Branch on billing." {
        Read classification.billing
        true  -> end
        false -> end
        maybe -> end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate maybe"
    Then the exit code is 1
    And the output contains "error unknown_label: maybe"

  @DEC-017
  Scenario: A question that interpolates a key nothing produces is refused
    Given a procedure folder "no_policy" with procedure.aip:
      """
      Procedure no_policy "The policy comes from nowhere."

      Start "Input." {
        work: string "The work to check."
        Next_Step check
      }

      Decide check "Check the work against the policy." {
        Read work
        Answer_Questions {
          follows: true_or_false "Does the work follow this policy? {policy}"
        }
        Produce verdict
        Next_Step end
      }

      End "The verdict." {
        Read verdict
      }
      """
    When I run "aipr validate no_policy"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error unknown_key: policy"

  @DEC-018
  Scenario: A decision key that another step already produces is refused
    Given a procedure folder "twice_produced" with procedure.aip:
      """
      Procedure twice_produced "The decision key is also an input."

      Start "Input." {
        message: string "The customer's message."
        classification: string "A classification from elsewhere."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate twice_produced"
    Then the exit code is 1
    And the output contains "procedure.aip:14: error duplicate_producer: classification"

  @DEC-019
  Scenario: A Decide in a For body, with a question composed from the item, is valid
    Given a procedure folder "policies" with procedure.aip:
      """
      Procedure policies "Check the work against each policy."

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
          }
          Produce verdict
          Continue
        }

        Next_Step end
      }

      End "A verdict per policy." {
        Read verdicts
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 0
    And the output contains "ok policies: 3 steps"

  @DEC-020
  Scenario: A decision model in aipr.toml that is not a table is refused
    Given a procedure folder "support" with procedure.aip:
      """
      Procedure support "Classify a message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    And the procedure "support" has aipr.toml:
      """
      decision_model = "d3"
      """
    When I run "aipr validate support"
    Then the exit code is 1
    And the output contains "aipr.toml: error invalid_config: decision_model"

  @DEC-021
  Scenario: A decision model in aipr.toml without a model name is refused
    Given a procedure folder "support" with procedure.aip:
      """
      Procedure support "Classify a message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    And the procedure "support" has aipr.toml:
      """
      decision_model = {url = "http://localhost:11434/v1/systemone"}
      """
    When I run "aipr validate support"
    Then the exit code is 1
    And the output contains "aipr.toml: error invalid_config: decision_model"
    And the output contains "decision_model must be a table with url and model strings"

  @DEC-022
  Scenario: The billing-support example from the AIP repository is valid
    Given the fixture procedure "billing-support" from the AIP repository
    When I run "aipr validate billing-support"
    Then the exit code is 0
    And the output contains "ok billing_support: 6 steps"

  @DEC-023
  Scenario: The text graph shows a Decide step by its kind
    Given the fixture procedure "billing-support" from the AIP repository
    When I run "aipr graph billing-support"
    Then the exit code is 0
    And the output contains the line "triage [decide] -> by_tone"
    And the output contains the line "by_tone [route] Confidence_Below 0.9 -> escalate, angry -> escalate, calm -> reply"

  @DEC-024
  Scenario: The Mermaid graph draws a Decide step as a plain node
    Given the fixture procedure "billing-support" from the AIP repository
    When I run "aipr graph billing-support --format mermaid"
    Then the exit code is 0
    And the output contains the line "start --> triage"
    And the output contains the line "triage --> by_tone"
    And the output contains the line "by_tone -->|Confidence_Below 0.9| escalate"
