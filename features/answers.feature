Feature: Answers written by scripts
  A script may write an answer-typed key (true_or_false, choice) as the bare value or as an
  answer object, {"value": ...} with the confidence and probabilities it measured. aipr checks
  what a script prints against the declared types, as it does an agent's answer, and a Route
  branches on the answer's value.

  Background:
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Ship a draft that passes the check, hold one that does not."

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
      {"passed": false, "severity": "high", "status": "held"}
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
