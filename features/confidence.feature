Feature: Confidence checks on a Route
  A Route may check the confidence of the answer it reads before it branches on the
  answer's value: Confidence_Below <n> -> <target> takes that target when the
  confidence is below n, or when the answer has no confidence at all. The check is
  allowed on a decision's answer and on a script's, which may carry a confidence, and
  is an error on an agent's answer, an input of Start or an aggregation, which never
  carry one.

  Background:
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate angry or uncertain customers, reply to calm ones."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure the tone of the message." {
        Read message
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Angry or uncertain customers are escalated." {
        Read tone
        angry -> escalate
        Confidence_Below 0.9 -> escalate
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
    And the procedure "triage" has a script "scripts/measure.py" that prints {"tone": "calm"}
    And the procedure "triage" has a script "scripts/escalate.py" that prints {"ticket_id": 7}
    And a test agent that answers step "reply" with:
      """
      {"reply": "Thanks for writing."}
      """

  @CON-001
  Scenario: A Route with a confidence check on a script's answer is valid
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 6 steps"

  @CON-002
  Scenario: A confidence below the bound takes the check's branch whatever the value
    Given the procedure "triage" has a script "scripts/measure.py" that prints {"tone": {"value": "calm", "confidence": 0.85, "probabilities": {"angry": 0.2, "calm": 0.8}}}
    When I run the procedure "triage" with inputs:
      """
      {"message": "Hello"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"ticket_id": 7}
      """
    And the test agent was never called

  @CON-003
  Scenario: A confidence equal to the bound is not below it, so the Route branches on the value
    Given the procedure "triage" has a script "scripts/measure.py" that prints {"tone": {"value": "calm", "confidence": 0.9, "probabilities": {"angry": 0.2, "calm": 0.8}}}
    When I run the procedure "triage" with inputs:
      """
      {"message": "Hello"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"reply": "Thanks for writing."}
      """
    And the test agent was called only for step "reply"

  @CON-004
  Scenario: An answer with no confidence takes the check's branch, and the record says it was absent
    Given the procedure "triage" has a script "scripts/measure.py" that prints {"tone": "calm"}
    And I have run the procedure "triage" with inputs:
      """
      {"message": "Hello"}
      """
    When I get the JSON trace of that run
    Then its "result" is:
      """
      {"ticket_id": 7}
      """
    And the trace entry of step "by_tone" has "check":
      """
      {"below": 0.9, "confidence": null, "fired": true, "reason": "absent"}
      """

  @CON-005
  Scenario: The record of a check that fired below the bound has the confidence it read
    Given the procedure "triage" has a script "scripts/measure.py" that prints {"tone": {"value": "angry", "confidence": 0.35, "probabilities": {"angry": 0.6, "calm": 0.4}}}
    And I have run the procedure "triage" with inputs:
      """
      {"message": "Hello"}
      """
    When I get the JSON trace of that run
    Then the trace entry of step "by_tone" has "check":
      """
      {"below": 0.9, "confidence": 0.35, "fired": true, "reason": "below"}
      """

  @CON-006
  Scenario: The record of a check that did not fire has no reason
    Given the procedure "triage" has a script "scripts/measure.py" that prints {"tone": {"value": "calm", "confidence": 0.95, "probabilities": {"angry": 0.02, "calm": 0.98}}}
    And I have run the procedure "triage" with inputs:
      """
      {"message": "Hello"}
      """
    When I get the JSON trace of that run
    Then the trace entry of step "by_tone" has "check":
      """
      {"below": 0.9, "confidence": 0.95, "fired": false}
      """

  @CON-007
  Scenario: A confidence check on an agent's answer is refused
    Given a procedure folder "agent_tone" with procedure.aip:
      """
      Procedure agent_tone "The agent classifies the message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the message. {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        Confidence_Below 0.9 -> end
        angry -> end
        calm  -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate agent_tone"
    Then the exit code is 1
    And the output contains "procedure.aip:16: error confidence_on_agent_answer: tone"

  @CON-008
  Scenario: A confidence check on an input of Start is refused
    Given a procedure folder "input_tone" with procedure.aip:
      """
      Procedure input_tone "The tone arrives as an input."

      Start "Input." {
        tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        Confidence_Below 0.9 -> end
        angry -> end
        calm  -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate input_tone"
    Then the exit code is 1
    And the output contains "procedure.aip:10: error confidence_on_input: tone"

  @CON-009
  Scenario: A confidence check on an aggregation is refused
    Given a procedure folder "summary_tone" with procedure.aip:
      """
      Procedure summary_tone "Branch on an aggregation."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step measure
      }

      Execute measure "Measure the draft." {
        Read draft
        Run_Script scripts/measure.py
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
        Confidence_Below 0.9 -> end
        true  -> end
        false -> end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "summary_tone" has a script "scripts/measure.py" that prints {"passed": true}
    When I run "aipr validate summary_tone"
    Then the exit code is 1
    And the output contains "procedure.aip:27: error confidence_on_aggregate: summary.all_pass"

  @CON-010
  Scenario: A confidence check without a target is a syntax error
    Given a procedure folder "no_target" with procedure.aip:
      """
      Procedure no_target "The check names no target."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure the tone of the message." {
        Read message
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        Confidence_Below 0.9
        angry -> end
        calm  -> end
      }

      End "The tone." {
        Read tone
      }
      """
    And the procedure "no_target" has a script "scripts/measure.py" that prints {"tone": "calm"}
    When I run "aipr validate no_target"
    Then the exit code is 1
    And the output contains "error syntax_error"
    And the output contains "Confidence_Below"

  @CON-011
  Scenario: A confidence check that goes to a step that does not exist is refused
    Given a procedure folder "lost" with procedure.aip:
      """
      Procedure lost "The check goes nowhere."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure the tone of the message." {
        Read message
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        Confidence_Below 0.9 -> nowhere
        angry -> end
        calm  -> end
      }

      End "The tone." {
        Read tone
      }
      """
    And the procedure "lost" has a script "scripts/measure.py" that prints {"tone": "calm"}
    When I run "aipr validate lost"
    Then the exit code is 1
    And the output contains "error unknown_step"
    And the output contains "nowhere"

  @CON-012
  Scenario: The text graph writes the confidence check before the branches
    When I run "aipr graph triage"
    Then the exit code is 0
    And the output contains the line "by_tone [route] Confidence_Below 0.9 -> escalate, angry -> escalate, calm -> reply"

  @CON-013
  Scenario: The Mermaid graph draws the confidence check as a labelled edge
    When I run "aipr graph triage --format mermaid"
    Then the exit code is 0
    And the output contains the line "by_tone -->|Confidence_Below 0.9| escalate"
    And the output contains the line "by_tone -->|angry| escalate"
    And the output contains the line "by_tone -->|calm| reply"

  @CON-014
  Scenario: A step that only a confidence check leads to is reachable
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Uncertain answers go to a review step nothing else reaches."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure the tone of the message." {
        Read message
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Uncertain answers are reviewed." {
        Read tone
        Confidence_Below 0.9 -> review
        angry -> end
        calm  -> end
      }

      Execute review "Review the message." {
        Read message
        Run_Script scripts/review.py
        Produce ticket_id: integer "The ticket."
        Next_Step end
      }

      End "The tone, and a ticket if it was reviewed." {
        Read tone, ticket_id
      }
      """
    And the procedure "review" has a script "scripts/measure.py" that prints {"tone": "calm"}
    And the procedure "review" has a script "scripts/review.py" that prints {"ticket_id": 7}
    When I run "aipr validate review"
    Then the exit code is 0
    And the output contains "ok review: 5 steps"
