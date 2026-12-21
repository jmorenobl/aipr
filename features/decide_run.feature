Feature: Run Decide steps
  A Decide asks the decision model configured in aipr.toml. aipr posts the keys the
  step reads as the state to judge, with one question per line of Answer_Questions,
  and writes the answers as one key: each answer is stored as its value (true or
  false, or a label), its confidence and the model's noul or probabilities. A run with no
  decision model, or with a model that fails, fails at the Decide.

  Background:
    Given a procedure folder "classify" with procedure.aip:
      """
      Procedure classify "Classify a customer message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
            true: "It names a charge, an invoice or a refund."
          tone: choice [angry, calm] "How does the customer sound?"
            angry: "Frustrated or threatening to leave."
          refund: true_or_false "Does the customer ask for money back?"
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    And the procedure "classify" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """

  @DER-001
  Scenario: The request carries the model, the keys the step reads and one question per line
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.9, "calm": 0.1}, "confidence": 0.8}, "refund": {"type": "noul", "noul": 0.2}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And the test decision model received 1 request
    And request 1 to the test decision model is:
      """
      {
        "model": "d3",
        "state": {"message": "I was charged twice!"},
        "questions": {
          "billing": {"type": "noul", "instructions": "Is it about a charge or a refund?", "criteria": {"true": "It names a charge, an invoice or a refund."}},
          "tone": {"type": "choice", "instructions": "How does the customer sound?", "criteria": {"angry": "Frustrated or threatening to leave.", "calm": "calm"}},
          "refund": {"type": "noul", "instructions": "Does the customer ask for money back?"}
        }
      }
      """

  @DER-002
  Scenario: Each answer keeps the model's fields and adds its value
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.886965}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.95, "calm": 0.05}, "confidence": 0.729}, "refund": {"type": "noul", "noul": 0.2}}, "usage": {"input_tokens": 300, "output_tokens": 0}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"classification": {
        "billing": {"value": true, "confidence": 0.77393, "noul": 0.886965},
        "tone": {"value": "angry", "confidence": 0.729, "probabilities": {"angry": 0.95, "calm": 0.05}},
        "refund": {"value": false, "confidence": 0.6, "noul": 0.2}
      }}
      """

  @DER-003
  Scenario: A probability of yes of exactly one half is true, with no confidence
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.5}, "tone": {"type": "choice", "choice": "calm", "probabilities": {"angry": 0.3, "calm": 0.7}, "confidence": 0.4}, "refund": {"type": "noul", "noul": 0.49}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"classification": {
        "billing": {"value": true, "confidence": 0.0, "noul": 0.5},
        "tone": {"value": "calm", "confidence": 0.4, "probabilities": {"angry": 0.3, "calm": 0.7}},
        "refund": {"value": false, "confidence": 0.02, "noul": 0.49}
      }}
      """

  @DER-004
  Scenario: The trace shows a Decide step by its kind
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.9, "calm": 0.1}, "confidence": 0.8}, "refund": {"type": "noul", "noul": 0.2}}}
      """
    And I have run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    When I trace that run
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      start start ok attempts=1
      classify decide ok attempts=1
      end end ok attempts=1
      """

  @DER-005
  Scenario: The record of a Decide names the model that answered and the endpoint it asked
    Given a test decision model that answers:
      """
      {"model": "d3:q8", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.9, "calm": 0.1}, "confidence": 0.8}, "refund": {"type": "noul", "noul": 0.2}}}
      """
    And I have run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    When I get the JSON trace of that run
    Then the trace entry of step "classify" has "answered_by":
      """
      {"model": "d3:q8", "endpoint": "TEST_MODEL_URL"}
      """

  @DER-006
  Scenario: A run with no decision model fails at the Decide
    Given the procedure "classify" has aipr.toml:
      """
      # This aipr.toml configures no decision model.
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And the output contains "no_decision_model: classify is a decision and no decision model is configured"

  @DER-007
  Scenario: A model that answers with an HTTP error fails the run and says why
    Given a test decision model that answers with status "404":
      """
      {"error": "model 'd3' not found"}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And the output contains "decision_model_failed: the decision model d3 at "
    And the output contains "failed on classify"
    And the output contains "failed on classify: HTTP 404: model 'd3' not found"

  @DER-008
  Scenario: A model nobody answers at fails the run
    Given the procedure "classify" has aipr.toml:
      """
      decision_model = {url = "CLOSED_MODEL_URL", model = "d3"}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And the output contains "decision_model_failed: the decision model d3 at "
    And the output contains "failed on classify"

  @DER-009
  Scenario: A reply that is not a JSON object fails the run
    Given a test decision model that answers with status "200":
      """
      <html>busy</html>
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And the output contains "failed on classify: the reply is not a JSON object"

  @DER-010
  Scenario: A reply without an answer for a question fails the run
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "refund": {"type": "noul", "noul": 0.2}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And the output contains "no answer to tone"

  @DER-011
  Scenario: A reply with a label the question does not have fails the run
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "furious", "probabilities": {"furious": 0.9, "angry": 0.1}, "confidence": 0.8}, "refund": {"type": "noul", "noul": 0.2}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And the output contains "tone: 'furious' is not one of the labels ['angry', 'calm']"

  @DER-012
  Scenario: A key a question interpolates composes the question and is not sent as data
    Given a procedure folder "policy" with procedure.aip:
      """
      Procedure policy "Check the work against a policy."

      Start "Input." {
        work: string "The work to check."
        policy: string "The policy."
        Next_Step check
      }

      Decide check "Check the work." {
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
    And the procedure "policy" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3-mini"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.95}}}
      """
    When I run the procedure "policy" with inputs:
      """
      {"work": "Refunds take 5 days.", "policy": "No promises about dates."}
      """
    Then the exit code is 0
    And request 1 to the test decision model is:
      """
      {
        "model": "d3-mini",
        "state": {"work": "Refunds take 5 days."},
        "questions": {"follows": {"type": "noul", "instructions": "Does the work follow this policy? No promises about dates."}}
      }
      """

  @DER-013
  Scenario: A step that reads one answer of a decision gets the whole answer under the question's name
    Given a procedure folder "support" with procedure.aip:
      """
      Procedure support "Escalate angry or uncertain customers, reply to calm ones."
        Requires python 3.10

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

      Route by_tone "Angry or uncertain customers are escalated." {
        Read classification.tone
        Confidence_Below 0.9 -> escalate
        angry -> escalate
        calm  -> reply
      }

      Execute escalate "Open a ticket." {
        Read message, classification.tone
        Run_Script scripts/escalate.py
        Produce ticket_id: integer "The ticket."
        Next_Step end
      }

      Task_Agent reply "Reply to the customer. {message}" {
        Read message, classification.tone
        Produce reply: string "The reply."
        Next_Step end
      }

      End "A ticket or a reply." {
        Read ticket_id, reply
      }
      """
    And the procedure "support" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And the procedure "support" has a script "scripts/escalate.py" that prints {"ticket_id": 7}
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.98, "calm": 0.02}, "confidence": 0.96}}}
      """
    When I run the procedure "support" with inputs:
      """
      {"message": "Fix it or I cancel."}
      """
    Then the exit code is 0
    And the script "scripts/escalate.py" received a JSON object whose "state" is:
      """
      {"message": "Fix it or I cancel.", "tone": {"value": "angry", "confidence": 0.96, "probabilities": {"angry": 0.98, "calm": 0.02}}}
      """

  @DER-014
  Scenario: A Route's confidence check reads the model's confidence, not the label's probability
    Given a procedure folder "support" with procedure.aip:
      """
      Procedure support "Escalate angry or uncertain customers, reply to calm ones."
        Requires python 3.10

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

      Route by_tone "Angry or uncertain customers are escalated." {
        Read classification.tone
        Confidence_Below 0.9 -> escalate
        angry -> escalate
        calm  -> reply
      }

      Execute escalate "Open a ticket." {
        Read message
        Run_Script scripts/escalate.py
        Produce ticket_id: integer "The ticket."
        Next_Step end
      }

      Task_Agent reply "Reply to the customer. {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "A ticket or a reply." {
        Read ticket_id, reply
      }
      """
    And the procedure "support" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And the procedure "support" has a script "scripts/escalate.py" that prints {"ticket_id": 7}
    And a test agent that answers step "reply" with:
      """
      {"reply": "Thanks for writing."}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"tone": {"type": "choice", "choice": "calm", "probabilities": {"angry": 0.05, "calm": 0.95}, "confidence": 0.6}}}
      """
    When I run the procedure "support" with inputs:
      """
      {"message": "Hello, a question about my invoice."}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"ticket_id": 7}
      """
    And the test agent was never called

  @DER-015
  Scenario: A Decide in a For body asks the model once per pass, with that pass's item in the question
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
    And the procedure "policies" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}}}
      """
    When I run the procedure "policies" with inputs:
      """
      {"work": "Refunds take 5 days.", "policies": ["No superlatives.", "No pressure.", "Under 300 words."]}
      """
    Then the exit code is 0
    And the test decision model received 3 requests
    And request 2 to the test decision model is:
      """
      {
        "model": "d3",
        "state": {"work": "Refunds take 5 days."},
        "questions": {"follows": {"type": "noul", "instructions": "Does the work follow this policy? No pressure."}}
      }
      """

  @DER-016
  Scenario: A For collects each pass's decision whole, in the order of the list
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
    And the procedure "policies" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.9}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.25}}},
        {"model": "d3", "answers": {"follows": {"type": "noul", "noul": 0.75}}}
      ]
      """
    When I run the procedure "policies" with inputs:
      """
      {"work": "Refunds take 5 days.", "policies": ["No superlatives.", "No pressure.", "Under 300 words."]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"verdicts": [
        {"follows": {"value": true, "confidence": 0.8, "noul": 0.9}},
        {"follows": {"value": false, "confidence": 0.5, "noul": 0.25}},
        {"follows": {"value": true, "confidence": 0.5, "noul": 0.75}}
      ]}
      """

  @DER-017
  Scenario: billing-support escalates an angry customer to a ticket
    Given the fixture procedure "billing-support" from the AIP repository
    And the procedure "billing-support" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.97}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.99, "calm": 0.01}, "confidence": 0.98}}}
      """
    When I run the procedure "billing-support" with inputs:
      """
      {"message": "Third overcharge this year. Fix it or I cancel."}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"message": "Third overcharge this year. Fix it or I cancel.", "ticket_id": 7404, "queue": "tier2"}
      """
    And the test agent was never called

  @DER-018
  Scenario: billing-support escalates a customer the model is unsure of, even when it says calm
    Given the fixture procedure "billing-support" from the AIP repository
    And the procedure "billing-support" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.97}, "tone": {"type": "choice", "choice": "calm", "probabilities": {"angry": 0.2, "calm": 0.8}, "confidence": 0.6}}}
      """
    When I run the procedure "billing-support" with inputs:
      """
      {"message": "I was charged twice for March. Could you check?"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"message": "I was charged twice for March. Could you check?", "ticket_id": 10216, "queue": "tier2"}
      """
    And the test agent was never called

  @DER-019
  Scenario: billing-support has the agent draft a reply for a calm customer, with the policy in the prompt
    Given the fixture procedure "billing-support" from the AIP repository
    And the procedure "billing-support" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.97}, "tone": {"type": "choice", "choice": "calm", "probabilities": {"angry": 0.01, "calm": 0.99}, "confidence": 0.95}}}
      """
    And a test agent that answers step "reply" with:
      """
      {"reply": "We will refund the duplicate charge within 5 business days."}
      """
    When I run the procedure "billing-support" with inputs:
      """
      {"message": "I was charged twice for March. Could you check?"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"message": "I was charged twice for March. Could you check?", "reply": "We will refund the duplicate charge within 5 business days."}
      """
    And the test agent was called only for step "reply"
    And the prompt the test agent received for step "reply" contains "Duplicate charges are refunded in full within 5 business days."

  @DER-020
  Scenario: A noul outside 0 to 1 is not a noul answer and fails the step
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 1.7}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.9, "calm": 0.1}, "confidence": 0.8}, "refund": {"type": "noul", "noul": 0.2}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And its "code" is "invalid_output"
    And the output contains "billing: not a noul answer"

  @DER-021
  Scenario: A reply with NaN is not a JSON object and fails the run
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.9, "calm": 0.1}, "confidence": NaN}, "refund": {"type": "noul", "noul": 0.2}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And its "code" is "decision_model_failed"
    And the output contains "failed on classify: the reply is not a JSON object"

  @DER-022
  Scenario: A choice whose confidence is outside 0 to 1 is not a choice answer and fails the step
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.9, "calm": 0.1}, "confidence": 1.8}, "refund": {"type": "noul", "noul": 0.2}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And its "code" is "invalid_output"
    And the output contains "tone: not a choice answer"

  @DER-023
  Scenario: A reply with a label the question does not have fails with invalid_output
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "furious", "probabilities": {"furious": 0.9, "angry": 0.1}, "confidence": 0.8}, "refund": {"type": "noul", "noul": 0.2}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And its "code" is "invalid_output"

  @DER-024
  Scenario: A reply that leaves a question unanswered fails with invalid_output
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "refund": {"type": "noul", "noul": 0.2}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And its "code" is "invalid_output"
    And the output contains "no answer to tone"

  @DER-025
  Scenario: A reply with an answer to a question the step does not ask fails with invalid_output
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.9, "calm": 0.1}, "confidence": 0.8}, "refund": {"type": "noul", "noul": 0.2}, "urgency": {"type": "noul", "noul": 0.7}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "classify"
    And its "code" is "invalid_output"
    And the output contains "urgency is not a question of classify"
