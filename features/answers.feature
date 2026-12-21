Feature: Answers as answer objects
  An answer of type true_or_false or choice that a Task_Agent or an Execute produces
  is an answer object (AIP 0.9 spec 2.4; runtime.md, "The state"). A script or an agent
  may write it as the bare value or as {"value": ...}, and a script may add the
  confidence and probabilities it measured. aipr checks it against the declared type
  and stores it as an object: {"value": v} for a bare value, the object as written
  otherwise. A Route branches on the answer's value. A step that reads the answer
  receives the object; one that reads <answer>.value or <answer>.confidence receives
  that field under the last word of the path, and so does one that reads
  <decision>.<question>.value or <aggregate>.<aggregation>.value. A Task_Agent template
  names a field the same way, and writes anything that is not a string as JSON (a
  choice aipr records in docs/interpretations.md: the spec is silent on it). Two reads
  of one step that end in the same word are ambiguous_read, and a field an answer or a
  key does not have is unknown_field (spec 2, table of codes). A check and the judge
  see the state and the answer as a script would.

  Background:
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Ship a draft that passes the check, hold one that does not."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step check
      }

      Execute check "Check the draft." {
        Read draft
        Run_Script scripts/check.py
        Produce passed: true_or_false "Whether the draft passes."
        Produce severity: choice [low, high] "How serious its problems are."
        Next_Step by_check
      }

      Route On by_check "Ship or hold." {
        Read passed
        true  -> ship
        false -> hold
      }

      Execute ship "Ship the draft." {
        Read draft
        Run_Script scripts/ship.py
        Produce status: string "What happened."
        Next_Step end
      }

      Execute hold "Hold the draft." {
        Read draft
        Run_Script scripts/hold.py
        Produce status: string "What happened."
        Next_Step end
      }

      End "The verdict and what happened." {
        Read passed, severity, status
      }
      """
    And the procedure "review" has a script "scripts/ship.py" that prints {"status": "shipped"}
    And the procedure "review" has a script "scripts/hold.py" that prints {"status": "held"}

    And a procedure folder "reads" with procedure.aip:
      """
      Procedure reads "Hand each step the part of an answer it reads."
        Requires python 3.10

      Start "Input." {
        message: string "A customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step measure
      }

      Execute measure "Measure how urgent the message is." {
        Read message
        Run_Script scripts/measure.py
        Produce urgent: true_or_false "Whether the message is urgent."
        Next_Step look_whole
      }

      Execute look_whole "Look at both answers whole." {
        Read tone, urgent
        Run_Script scripts/whole.py
        Produce seen_whole: string "What the script saw."
        Next_Step look_value
      }

      Execute look_value "Look at the tone's value." {
        Read tone.value
        Run_Script scripts/value.py
        Produce seen_value: string "What the script saw."
        Next_Step look_confidence
      }

      Execute look_confidence "Look at the urgency's confidence." {
        Read urgent.confidence
        Run_Script scripts/confidence.py
        Produce seen_confidence: string "What the script saw."
        Next_Step reply
      }

      Task_Agent reply "Tone {tone}, value {tone.value}, urgent {urgent} is {urgent.value} at {urgent.confidence}." {
        Read message, tone, urgent
        Produce reply: string "A reply to the customer."
        Next_Step end
      }

      End "The tone's value, the urgency and the reply." {
        Read tone.value, urgent, reply
      }
      """
    And the procedure "reads" has a script "scripts/measure.py" that prints {"urgent": {"value": true, "confidence": 0.8, "noul": 0.9}}
    And the procedure "reads" has a script "scripts/whole.py" that prints {"seen_whole": "ok"}
    And the procedure "reads" has a script "scripts/value.py" that prints {"seen_value": "ok"}
    And the procedure "reads" has a script "scripts/confidence.py" that prints {"seen_confidence": "ok"}
    And a file "reads/scripts/echo.py" with:
      """
      import json
      import sys

      payload = json.load(sys.stdin)
      if payload["output"].get("reply") == "First." or payload["output"].get("tone") == {"value": "calm"}:
          print(json.dumps(payload, sort_keys=True))
          sys.exit(1)
      """
    And a procedure folder "decided" with procedure.aip:
      """
      Procedure decided "Read the fields of a decision's answer and of an aggregation."
        Requires python 3.10

      Start "Input." {
        message: string "A customer's message."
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

      Aggregate summarize "Whether the message is about billing." {
        Read classification
        Aggregations {
          all_billing: All classification.billing
        }
        Produce summary
        Next_Step look
      }

      Execute look "Look at the fields." {
        Read classification.tone.value, classification.billing.confidence, summary.all_billing
        Run_Script scripts/look.py
        Produce seen: string "What the script saw."
        Next_Step reply
      }

      Task_Agent reply "Tone {classification.tone.value}, billing {summary.all_billing.value}." {
        Read classification, summary
        Produce reply: string "A reply to the customer."
        Next_Step end
      }

      End "The aggregation's value and the reply." {
        Read summary.all_billing.value, reply
      }
      """
    And the procedure "decided" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And the procedure "decided" has a script "scripts/look.py" that prints {"seen": "ok"}
    And a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And the test agent answers step "reply" with:
      """
      {"reply": "On it."}
      """

  @ANS-001
  Scenario: A script answer written as an object drives the Route by its value
    Given the procedure "review" has a script "scripts/check.py" that prints {"passed": {"value": false}, "severity": {"value": "high"}}
    When I run the procedure "review" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"passed": {"value": false}, "severity": {"value": "high"}, "status": "held"}
      """

  @ANS-002
  Scenario: An answer object with the fields a measured answer has is kept whole
    Given the procedure "review" has a script "scripts/check.py" that prints {"passed": {"value": false, "confidence": 0.8, "noul": 0.1}, "severity": {"value": "low", "confidence": 0.4, "probabilities": {"low": 0.7, "high": 0.3}}}
    When I run the procedure "review" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"passed": {"value": false, "confidence": 0.8, "noul": 0.1}, "severity": {"value": "low", "confidence": 0.4, "probabilities": {"low": 0.7, "high": 0.3}}, "status": "held"}
      """

  @ANS-003
  Scenario: A script value of the wrong type fails the step and says why
    Given the procedure "review" has a script "scripts/check.py" that prints {"passed": "yes", "severity": "low"}
    When I run the procedure "review" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 2
    And its "failed_step" is "check"
    And the output contains "passed: 'yes' is not of type true_or_false"

  @ANS-004
  Scenario: A script label outside the choice fails the step, also inside an answer object
    Given the procedure "review" has a script "scripts/check.py" that prints {"passed": true, "severity": {"value": "urgent"}}
    When I run the procedure "review" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 2
    And its "failed_step" is "check"
    And the output contains "severity: 'urgent' is not one of the labels ['low', 'high']"

  @ANS-005
  Scenario: An answer object with a field its type does not have fails the step
    Given the procedure "review" has a script "scripts/check.py" that prints {"passed": true, "severity": {"value": "low", "noul": 0.9}}
    When I run the procedure "review" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 2
    And its "failed_step" is "check"
    And the output contains "severity: unexpected field 'noul'"

  @ANS-006
  Scenario: A script value of a plain type is checked too
    Given the procedure "review" has a script "scripts/check.py" that prints {"passed": true, "severity": "low"}
    And the procedure "review" has a script "scripts/ship.py" that prints {"status": 5}
    When I run the procedure "review" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 2
    And its "failed_step" is "ship"
    And the output contains "status: 5 is not of type string"

  @ANS-007
  Scenario: A bare answer from a script is stored as an answer object
    Given the procedure "review" has a script "scripts/check.py" that prints {"passed": false, "severity": "high"}
    When I run the procedure "review" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"passed": {"value": false}, "severity": {"value": "high"}, "status": "held"}
      """

  @ANS-008
  Scenario: A step that reads answers whole receives the answer objects
    When I run the procedure "reads" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the script "scripts/whole.py" received a JSON object whose "state" is:
      """
      {"tone": {"value": "angry"}, "urgent": {"value": true, "confidence": 0.8, "noul": 0.9}}
      """

  @ANS-009
  Scenario: A step that reads an answer's value receives it under "value"
    When I run the procedure "reads" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the script "scripts/value.py" received a JSON object whose "state" is:
      """
      {"value": "angry"}
      """

  @ANS-010
  Scenario: A step that reads an answer's confidence receives it under "confidence"
    When I run the procedure "reads" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the script "scripts/confidence.py" received a JSON object whose "state" is:
      """
      {"confidence": 0.8}
      """

  @ANS-011
  Scenario: End returns an answer it reads whole as the object, and a value it reads under "value"
    When I run the procedure "reads" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"value": "angry", "urgent": {"value": true, "confidence": 0.8, "noul": 0.9}, "reply": "On it."}
      """

  @ANS-012
  Scenario: A template writes a whole answer as JSON and a field as its plain value
    When I run the procedure "reads" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "reply" contains:
      """
      Tone {"value": "angry"}, value angry, urgent {"value": true, "confidence": 0.8, "noul": 0.9} is true at 0.8.
      """

  @ANS-013
  Scenario: The State line of a prompt shows the answers the step reads as answer objects
    When I run the procedure "reads" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "reply" contains:
      """
      State: {"message": "Charged twice!", "tone": {"value": "angry"}, "urgent": {"confidence": 0.8, "noul": 0.9, "value": true}}
      """

  @ANS-014
  Scenario: A check receives the state the step reads with its answers as answer objects
    Given the procedure "reads" has aipr.toml:
      """
      [steps.reply]
      checks = ["scripts/echo.py"]
      max_attempts = 2
      """
    And a test agent that answers step "reply" first with:
      """
      {"reply": "First."}
      """
    And then with:
      """
      {"reply": "On it."}
      """
    When I run the procedure "reads" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And prompt 2 the test agent received for step "reply" contains:
      """
      Your previous answer was rejected: {"output": {"reply": "First."}, "state": {"message": "Charged twice!", "tone": {"value": "angry"}, "urgent": {"confidence": 0.8, "noul": 0.9, "value": true}}}
      """

  @ANS-015
  Scenario: A check receives a bare answer of the agent as an answer object
    Given the procedure "reads" has aipr.toml:
      """
      [steps.classify]
      checks = ["scripts/echo.py"]
      max_attempts = 2
      """
    And a test agent that answers step "classify" first with:
      """
      {"tone": "calm"}
      """
    And then with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "reads" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And prompt 2 the test agent received for step "classify" contains:
      """
      Your previous answer was rejected: {"output": {"tone": {"value": "calm"}}, "state": {"message": "Charged twice!"}}
      """

  @ANS-016
  Scenario: The judge sees a bare answer of the agent as an answer object
    Given the procedure "reads" has aipr.toml:
      """
      [steps.classify]
      judge = "TEST_JUDGE"
      criteria = "The tone fits the message."
      max_attempts = 2
      """
    And a test judge that answers:
      """
      {"pass": true, "reason": "it fits"}
      """
    When I run the procedure "reads" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the prompt the test judge received contains "Answer:"
    And that prompt contains:
      """
      Answer: {"tone": {"value": "angry"}}
      """

  @ANS-017
  Scenario: A step that reads fields of a decision's answers and an aggregation receives each under its last word
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.95}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.9, "calm": 0.1}, "confidence": 0.8}}}
      """
    When I run the procedure "decided" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And the script "scripts/look.py" received a JSON object whose "state" is:
      """
      {"value": "angry", "confidence": 0.9, "all_billing": {"value": true}}
      """

  @ANS-018
  Scenario: A template names the value of a decision's answer and of an aggregation, and End returns an aggregation's value
    Given a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.9, "calm": 0.1}, "confidence": 0.8}}}
      """
    When I run the procedure "decided" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "reply" contains "Tone angry, billing true."
    And its "result" is:
      """
      {"value": true, "reply": "On it."}
      """

  @ANS-019
  Scenario: Reads of the fields of answers, of decisions and of aggregations are valid
    When I run "aipr validate reads"
    Then the exit code is 0
    And running "aipr validate decided" exits with code 0

  @ANS-020
  Scenario: Two reads of one step that end in "value" are ambiguous_read
    Given a procedure folder "twice" with procedure.aip:
      """
      Procedure twice "Read two values in one step."
        Requires python 3.10

      Start "Input." {
        message: string "A customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Produce urgent: true_or_false "Whether it is urgent."
        Next_Step look
      }

      Execute look "Look at what the step reads." {
        Read tone.value, urgent.value
        Run_Script scripts/look.py
        Produce seen: string "What the script saw."
        Next_Step end
      }

      End "What the script saw." {
        Read seen
      }
      """
    And the procedure "twice" has a script "scripts/look.py" that prints {"seen": "ok"}
    When I run "aipr validate twice"
    Then the exit code is 1
    And the output contains "procedure.aip:17: error ambiguous_read: tone.value and urgent.value both reach look as value"

  @ANS-021
  Scenario: A whole key and a question of the same name in one step are ambiguous_read
    Given a procedure folder "clash" with procedure.aip:
      """
      Procedure clash "Read an answer and a question of the same name."
        Requires python 3.10

      Start "Input." {
        message: string "A customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Produce urgent: true_or_false "Whether it is urgent."
        Next_Step decide
      }

      Decide decide "Classify the message again." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step look
      }

      Execute look "Look at what the step reads." {
        Read tone, classification.tone
        Run_Script scripts/look.py
        Produce seen: string "What the script saw."
        Next_Step end
      }

      End "What the script saw." {
        Read seen
      }
      """
    And the procedure "clash" has a script "scripts/look.py" that prints {"seen": "ok"}
    When I run "aipr validate clash"
    Then the exit code is 1
    And the output contains "procedure.aip:27: error ambiguous_read: tone and classification.tone both reach look as tone"

  @ANS-022
  Scenario: A field an answer does not have is unknown_field
    Given a procedure folder "probs" with procedure.aip:
      """
      Procedure probs "Read the noul of an agent answer."
        Requires python 3.10

      Start "Input." {
        message: string "A customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Produce urgent: true_or_false "Whether it is urgent."
        Next_Step look
      }

      Execute look "Look at what the step reads." {
        Read urgent.noul
        Run_Script scripts/look.py
        Produce seen: string "What the script saw."
        Next_Step end
      }

      End "What the script saw." {
        Read seen
      }
      """
    And the procedure "probs" has a script "scripts/look.py" that prints {"seen": "ok"}
    When I run "aipr validate probs"
    Then the exit code is 1
    And the output contains "procedure.aip:17: error unknown_field: urgent is a true_or_false answer; its fields are value and confidence"

  @ANS-023
  Scenario: A field of a key that is not an answer is unknown_field
    Given a procedure folder "fieldless" with procedure.aip:
      """
      Procedure fieldless "Read a field of a string."
        Requires python 3.10

      Start "Input." {
        message: string "A customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Produce urgent: true_or_false "Whether it is urgent."
        Next_Step look
      }

      Execute look "Look at what the step reads." {
        Read message.value
        Run_Script scripts/look.py
        Produce seen: string "What the script saw."
        Next_Step end
      }

      End "What the script saw." {
        Read seen
      }
      """
    And the procedure "fieldless" has a script "scripts/look.py" that prints {"seen": "ok"}
    When I run "aipr validate fieldless"
    Then the exit code is 1
    And the output contains "procedure.aip:17: error unknown_field: message is a string and has no field value"

  @ANS-024
  Scenario: A field a decision's answer does not have is unknown_field
    Given a procedure folder "qprobs" with procedure.aip:
      """
      Procedure qprobs "Read the probabilities of a decision's answer."
        Requires python 3.10

      Start "Input." {
        message: string "A customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Produce urgent: true_or_false "Whether it is urgent."
        Next_Step decide
      }

      Decide decide "Classify the message again." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge?"
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step look
      }

      Execute look "Look at what the step reads." {
        Read classification.tone.probabilities
        Run_Script scripts/look.py
        Produce seen: string "What the script saw."
        Next_Step end
      }

      End "What the script saw." {
        Read seen
      }
      """
    And the procedure "qprobs" has a script "scripts/look.py" that prints {"seen": "ok"}
    When I run "aipr validate qprobs"
    Then the exit code is 1
    And the output contains "procedure.aip:27: error unknown_field: classification.tone is a choice answer; its fields are value and confidence"

  @ANS-025
  Scenario: The judge sees the state the step reads with its answers as answer objects
    Given the procedure "reads" has aipr.toml:
      """
      [steps.reply]
      judge = "TEST_JUDGE"
      criteria = "The reply fits the message."
      """
    And a test judge that answers:
      """
      {"pass": true, "reason": "it fits"}
      """
    When I run the procedure "reads" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the prompt the test judge received contains "Answer:"
    And that prompt contains:
      """
      State: {"message": "Charged twice!", "tone": {"value": "angry"}, "urgent": {"confidence": 0.8, "noul": 0.9, "value": true}}
      Answer: {"reply": "On it."}
      """

  @ANS-026
  Scenario: A script answer with a confidence outside 0 to 1 fails the step
    Given the procedure "review" has a script "scripts/check.py" that prints {"passed": true, "severity": {"value": "low", "confidence": 1.4, "probabilities": {"low": 0.7, "high": 0.3}}}
    When I run the procedure "review" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 2
    And its "failed_step" is "check"
    And its "code" is "invalid_output"
    And the output contains "severity: the confidence 1.4 is not a number from 0 to 1"

  @ANS-027
  Scenario: A script answer with a probability outside 0 to 1 fails the step
    Given the procedure "review" has a script "scripts/check.py" that prints {"passed": true, "severity": {"value": "low", "confidence": 0.4, "probabilities": {"low": 1.7, "high": 0.3}}}
    When I run the procedure "review" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 2
    And its "code" is "invalid_output"
    And the output contains "severity: the probabilities are not numbers from 0 to 1"

  @ANS-028
  Scenario: A script answer with a noul outside 0 to 1 fails the step
    Given the procedure "review" has a script "scripts/check.py" that prints {"passed": {"value": false, "noul": -0.1}, "severity": "low"}
    When I run the procedure "review" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 2
    And its "code" is "invalid_output"
    And the output contains "passed: the noul -0.1 is not a number from 0 to 1"
