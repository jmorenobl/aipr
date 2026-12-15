Feature: Run score answers
  A Decide asks a score question with its rubric: one criterion per level, in the
  order of the levels, as an array (AIP 0.9 spec, 2.4, "Three answer types"). The
  decision model numbers the levels from 0; aipr stores the answer as an answer
  object that speaks labels (2.4, "A score speaks labels"): value is the most
  probable level, confidence and score are kept as the model gives them, and the
  probabilities are keyed by label. Everything that reads answers then works on a
  score as on a choice: a Route branches on the value and its confidence check reads
  the confidence (runtime.md, "Steps"), and a condition == <level> takes that level's
  probability, != one minus it (2.5). A script or an agent may write a score key as the
  bare level or as an answer object, which aipr checks against the levels and stores
  as an object (runtime.md, "The state").

  Background:
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Rate how urgent a customer message is."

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
        Next_Step end
      }

      End "The rating." {
        Read rating
      }
      """
    And the procedure "triage" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """

  @SCR-001
  Scenario: The request carries the rubric as an array in the order of the levels, with the level itself where it has no criterion
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"urgency": {"type": "score", "score": 1.7, "legend": {"0": "It can wait.", "1": "medium", "2": "It needs an answer now."}, "probabilities": {"0": 0.1, "1": 0.1, "2": 0.8}, "confidence": 0.85}}}
      """
    When I run the procedure "triage" with inputs:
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
          "urgency": {"type": "score", "instructions": "How urgent is the message?", "criteria": ["It can wait.", "medium", "It needs an answer now."]}
        }
      }
      """

  @SCR-002
  Scenario: A score answer speaks labels and keeps the model's score and confidence as given
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"urgency": {"type": "score", "score": 1.7, "legend": {"0": "It can wait.", "1": "medium", "2": "It needs an answer now."}, "probabilities": {"0": 0.1, "1": 0.1, "2": 0.8}, "confidence": 0.85}}}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"rating": {"urgency": {"value": "high", "confidence": 0.85, "score": 1.7, "probabilities": {"low": 0.1, "medium": 0.1, "high": 0.8}}}}
      """

  @SCR-003
  Scenario: The value of a score answer is its most probable level, not the level nearest its score
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"urgency": {"type": "score", "score": 0.95, "legend": {"0": "It can wait.", "1": "medium", "2": "It needs an answer now."}, "probabilities": {"0": 0.45, "1": 0.15, "2": 0.4}, "confidence": 0.2}}}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"rating": {"urgency": {"value": "low", "confidence": 0.2, "score": 0.95, "probabilities": {"low": 0.45, "medium": 0.15, "high": 0.4}}}}
      """

  @SCR-004
  Scenario: When two levels are the most probable, the value is the first of them in the order of the levels
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"urgency": {"type": "score", "score": 0.8, "legend": {"0": "It can wait.", "1": "medium", "2": "It needs an answer now."}, "probabilities": {"0": 0.4, "1": 0.4, "2": 0.2}, "confidence": 0.1}}}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"rating": {"urgency": {"value": "low", "confidence": 0.1, "score": 0.8, "probabilities": {"low": 0.4, "medium": 0.4, "high": 0.2}}}}
      """

  @SCR-005
  Scenario: A reply of another type to a score question fails the step
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"urgency": {"type": "choice", "choice": "high", "probabilities": {"low": 0.1, "medium": 0.1, "high": 0.8}, "confidence": 0.85}}}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "rate"
    And the output contains "urgency: not a score answer"

  @SCR-006
  Scenario: A score reply whose probabilities do not match the levels fails the step
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"urgency": {"type": "score", "score": 0.5, "legend": {"0": "It can wait.", "1": "medium"}, "probabilities": {"0": 0.5, "1": 0.5}, "confidence": 0.0}}}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "rate"
    And the output contains "urgency: not a score answer"

  @SCR-007
  Scenario: A Route on a decision's score answer branches on the label of its value
    Given a procedure folder "routing" with procedure.aip:
      """
      Procedure routing "Rate how urgent a message is and queue it by its urgency."
        Requires python 3.10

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

      Route pick "Queue the message by its urgency." {
        Read rating.urgency
        Confidence_Below 0.5 -> review
        low    -> later
        medium -> later
        high   -> now
      }

      Execute review "Queue the message for a person to rate." {
        Read message
        Run_Script scripts/review.py
        Produce review_id: integer "The review ticket."
        Next_Step end
      }

      Execute later "Queue the message for later." {
        Read message
        Run_Script scripts/later.py
        Produce later_id: integer "The ticket for later."
        Next_Step end
      }

      Execute now "Queue the message for now." {
        Read message
        Run_Script scripts/now.py
        Produce now_id: integer "The ticket for now."
        Next_Step end
      }

      End "The ticket." {
        Read review_id, later_id, now_id
      }
      """
    And the procedure "routing" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And the procedure "routing" has a script "scripts/review.py" that prints {"review_id": 1}
    And the procedure "routing" has a script "scripts/later.py" that prints {"later_id": 2}
    And the procedure "routing" has a script "scripts/now.py" that prints {"now_id": 3}
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"urgency": {"type": "score", "score": 1.7, "legend": {"0": "low", "1": "medium", "2": "high"}, "probabilities": {"0": 0.1, "1": 0.1, "2": 0.8}, "confidence": 0.85}}}
      """
    When I run the procedure "routing" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"now_id": 3}
      """

  @SCR-008
  Scenario: A Route's confidence check on a score answer reads the confidence the model gave
    Given a procedure folder "routing" with procedure.aip:
      """
      Procedure routing "Rate how urgent a message is and queue it by its urgency."
        Requires python 3.10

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

      Route pick "Queue the message by its urgency." {
        Read rating.urgency
        Confidence_Below 0.5 -> review
        low    -> later
        medium -> later
        high   -> now
      }

      Execute review "Queue the message for a person to rate." {
        Read message
        Run_Script scripts/review.py
        Produce review_id: integer "The review ticket."
        Next_Step end
      }

      Execute later "Queue the message for later." {
        Read message
        Run_Script scripts/later.py
        Produce later_id: integer "The ticket for later."
        Next_Step end
      }

      Execute now "Queue the message for now." {
        Read message
        Run_Script scripts/now.py
        Produce now_id: integer "The ticket for now."
        Next_Step end
      }

      End "The ticket." {
        Read review_id, later_id, now_id
      }
      """
    And the procedure "routing" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And the procedure "routing" has a script "scripts/review.py" that prints {"review_id": 1}
    And the procedure "routing" has a script "scripts/later.py" that prints {"later_id": 2}
    And the procedure "routing" has a script "scripts/now.py" that prints {"now_id": 3}
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"urgency": {"type": "score", "score": 1.7, "legend": {"0": "low", "1": "medium", "2": "high"}, "probabilities": {"0": 0.1, "1": 0.1, "2": 0.8}, "confidence": 0.3}}}
      """
    And I have run the procedure "routing" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    When I get the JSON trace of that run
    Then its "result" is:
      """
      {"review_id": 1}
      """
    And the trace entry of step "pick" has "check":
      """
      {"below": 0.5, "confidence": 0.3, "fired": true, "reason": "below"}
      """

  @SCR-009
  Scenario: An Until with != on a score answer takes one minus the probability of the level it names
    Given a procedure folder "soften" with procedure.aip:
      """
      Procedure soften "Soften a reply until the model is sure it does not sound urgent."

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
          Next_Step rewrite
        }

        Task_Agent rewrite "Soften this reply: {reply}" {
          Read reply
          Produce reply: string "The softened reply."
          Continue
        }

        Next_Step end
      }

      End "The reply and its rating." {
        Read reply, rating
      }
      """
    And the procedure "soften" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"urgency": {"type": "score", "score": 1.4, "legend": {"0": "low", "1": "medium", "2": "high"}, "probabilities": {"0": 0.05, "1": 0.5, "2": 0.45}, "confidence": 0.3}}},
        {"model": "d3", "answers": {"urgency": {"type": "score", "score": 1.0, "legend": {"0": "low", "1": "medium", "2": "high"}, "probabilities": {"0": 0.2, "1": 0.6, "2": 0.2}, "confidence": 0.5}}}
      ]
      """
    And a test agent that always answers step "rewrite" with:
      """
      {"reply": "A softer reply."}
      """
    And I have run the procedure "soften" with inputs:
      """
      {"reply": "Answer me NOW!"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the test decision model received 2 requests
    And the test agent was called 1 times for step "rewrite"
    And the trace entry of step "calming" has "resolution":
      """
      {"answer": "rating.urgency", "value": "medium", "holds": true, "probability": 0.8, "barred": false}
      """

  @SCR-010
  Scenario: An aggregation over a score answer takes the probability of the level it compares
    Given a procedure folder "summed" with procedure.aip:
      """
      Procedure summed "Rate how urgent a message is and sum up what the model said."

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

      Aggregate summarize "How urgent the message is." {
        Read rating
        Aggregations {
          is_high: All rating.urgency == high With Probability_Above 0.7
          not_low: All rating.urgency != low With Probability_Above 0.85
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "summed" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"urgency": {"type": "score", "score": 1.7, "legend": {"0": "low", "1": "medium", "2": "high"}, "probabilities": {"0": 0.1, "1": 0.1, "2": 0.8}, "confidence": 0.3}}}
      """
    And I have run the procedure "summed" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    When I get the JSON trace of that run
    Then its "result" is:
      """
      {"summary": {"is_high": {"value": true}, "not_low": {"value": true}}}
      """
    And the trace entry of step "summarize" has "resolutions":
      """
      {
        "is_high": [{"source": "rating.urgency", "value": "high", "holds": true, "probability": 0.8, "barred": false}],
        "not_low": [{"source": "rating.urgency", "value": "high", "holds": true, "probability": 0.9, "barred": false}]
      }
      """

  @SCR-011
  Scenario: A script's bare level for a score key is stored as an answer object
    Given a procedure folder "measured" with procedure.aip:
      """
      Procedure measured "Measure how urgent a message is."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure how urgent the message is." {
        Read message
        Run_Script scripts/measure.py
        Produce urgency: score [low, medium, high] "How urgent the message is."
        Next_Step end
      }

      End "The urgency." {
        Read urgency
      }
      """
    And the procedure "measured" has a script "scripts/measure.py" that prints {"urgency": "high"}
    When I run the procedure "measured" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"urgency": {"value": "high"}}
      """

  @SCR-012
  Scenario: A script's measured score answer is kept whole, and its confidence can be read
    Given a procedure folder "measured" with procedure.aip:
      """
      Procedure measured "Measure how urgent a message is."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure how urgent the message is." {
        Read message
        Run_Script scripts/measure.py
        Produce urgency: score [low, medium, high] "How urgent the message is."
        Next_Step end
      }

      End "The urgency and how sure the measure is." {
        Read urgency, urgency.confidence
      }
      """
    And the procedure "measured" has a script "scripts/measure.py" that prints {"urgency": {"value": "high", "confidence": 0.7, "score": 1.6, "probabilities": {"low": 0.1, "medium": 0.2, "high": 0.7}}}
    When I run the procedure "measured" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"urgency": {"value": "high", "confidence": 0.7, "score": 1.6, "probabilities": {"low": 0.1, "medium": 0.2, "high": 0.7}}, "confidence": 0.7}
      """

  @SCR-013
  Scenario: A script's level outside the rubric fails the step and says why
    Given a procedure folder "measured" with procedure.aip:
      """
      Procedure measured "Measure how urgent a message is."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure how urgent the message is." {
        Read message
        Run_Script scripts/measure.py
        Produce urgency: score [low, medium, high] "How urgent the message is."
        Next_Step end
      }

      End "The urgency." {
        Read urgency
      }
      """
    And the procedure "measured" has a script "scripts/measure.py" that prints {"urgency": "urgent"}
    When I run the procedure "measured" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "measure"
    And the output contains "urgency: 'urgent' is not one of the labels ['low', 'medium', 'high']"

  @SCR-014
  Scenario: A script's score answer object with a field a score does not have fails the step
    Given a procedure folder "measured" with procedure.aip:
      """
      Procedure measured "Measure how urgent a message is."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure how urgent the message is." {
        Read message
        Run_Script scripts/measure.py
        Produce urgency: score [low, medium, high] "How urgent the message is."
        Next_Step end
      }

      End "The urgency." {
        Read urgency
      }
      """
    And the procedure "measured" has a script "scripts/measure.py" that prints {"urgency": {"value": "high", "noul": 0.9}}
    When I run the procedure "measured" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "measure"
    And the output contains "urgency: unexpected field 'noul'"

  @SCR-015
  Scenario: An agent's bare level for a score key is stored as an answer object and drives the Route
    Given a procedure folder "escalation" with procedure.aip:
      """
      Procedure escalation "Have an agent rate how urgent a message is and escalate urgent ones."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Task_Agent rate "How urgent is this message? {message}" {
        Read message
        Produce urgency: score [low, medium, high] "How urgent the message is."
        Next_Step pick
      }

      Route pick "Escalate urgent messages." {
        Read urgency
        low    -> end
        medium -> end
        high   -> escalate
      }

      Task_Agent escalate "Write a note for the on-call team about: {message}" {
        Read message
        Produce note: string "The note."
        Next_Step end
      }

      End "The urgency and the note." {
        Read urgency, note
      }
      """
    And a test agent that answers step "rate" with:
      """
      {"urgency": "high"}
      """
    And the test agent answers step "escalate" with:
      """
      {"note": "Call the customer now."}
      """
    When I run the procedure "escalation" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"urgency": {"value": "high"}, "note": "Call the customer now."}
      """

  @SCR-016
  Scenario: An agent's score answer object with a field beside value is rejected and asked again with the reason
    Given a procedure folder "escalation" with procedure.aip:
      """
      Procedure escalation "Have an agent rate how urgent a message is and escalate urgent ones."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Task_Agent rate "How urgent is this message? {message}" {
        Read message
        Produce urgency: score [low, medium, high] "How urgent the message is."
        Next_Step pick
      }

      Route pick "Escalate urgent messages." {
        Read urgency
        low    -> end
        medium -> end
        high   -> escalate
      }

      Task_Agent escalate "Write a note for the on-call team about: {message}" {
        Read message
        Produce note: string "The note."
        Next_Step end
      }

      End "The urgency and the note." {
        Read urgency, note
      }
      """
    And a test agent that answers step "rate" first with:
      """
      {"urgency": {"value": "high", "score": 2}}
      """
    And then with:
      """
      {"urgency": "high"}
      """
    And the test agent answers step "escalate" with:
      """
      {"note": "Call the customer now."}
      """
    When I run the procedure "escalation" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "rate"
    And the second prompt for step "rate" contains "urgency: unexpected field 'score'"

  @SCR-017
  Scenario: A script that writes a level's number instead of its label fails the step
    Given a procedure folder "measured" with procedure.aip:
      """
      Procedure measured "Measure how urgent a message is."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure how urgent the message is." {
        Read message
        Run_Script scripts/measure.py
        Produce urgency: score [low, medium, high] "How urgent the message is."
        Next_Step end
      }

      End "The urgency." {
        Read urgency
      }
      """
    And the procedure "measured" has a script "scripts/measure.py" that prints {"urgency": 2}
    When I run the procedure "measured" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "measure"
    And the output contains "urgency: 2 is not one of the labels ['low', 'medium', 'high']"

  @SCR-018
  Scenario: A score reply without its expected level as a number fails the step
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"urgency": {"type": "score", "legend": {"0": "It can wait.", "1": "medium", "2": "It needs an answer now."}, "probabilities": {"0": 0.1, "1": 0.1, "2": 0.8}, "confidence": 0.85}}}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "rate"
    And the output contains "urgency: not a score answer"
