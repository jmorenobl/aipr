Feature: Verification gates on agent steps
  The type check says an answer has the right shape. It does not say the answer
  is good. A file aipr.toml beside procedure.aip adds gates to a Task_Agent
  step, without touching procedure.aip, so the procedure stays portable:

    [steps.<step>]
    checks = ["scripts/<check>.py", ...]   # deterministic, run in order
    judge = "<agent command>"              # optional, only if every check passes
    criteria = "<what the judge looks for>"
    max_attempts = 3

  A check is a script that receives {"state": ..., "output": ...} on stdin and
  passes with exit code 0; what it prints is the reason when it fails. The judge
  is an agent command that answers {"pass": true|false, "reason": "..."}.
  A rejected answer goes back to the agent with the reason, like a type error.

  Background:
    Given a procedure folder "summary" with procedure.aip:
      """
      Procedure summary "Summarise a text in a short sentence."

      Start "Input." {
        text: string "The text."
        Next_Step summarise
      }

      Task_Agent summarise "Summarise the text in one sentence." {
        Read text
        Produce summary: string "The summary."
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "summary" has a check "scripts/short.py" that fails with "too long" when the output "summary" has more than 40 characters
    And the procedure "summary" has aipr.toml:
      """
      [steps.summarise]
      checks = ["scripts/short.py"]
      max_attempts = 3
      """

  @GAT-001
  Scenario: An answer that passes the checks is accepted
    Given a test agent that answers step "summarise" with:
      """
      {"summary": "A cat sat on a mat."}
      """
    When I run the procedure "summary" with inputs:
      """
      {"text": "The cat sat on the mat all afternoon."}
      """
    Then the exit code is 0
    And the test agent was called 1 times for step "summarise"

  @GAT-002
  Scenario: An answer that fails a check goes back to the agent with the reason
    Given a test agent that answers step "summarise" first with:
      """
      {"summary": "A cat, which was very relaxed, sat on a mat for the whole afternoon."}
      """
    And then with:
      """
      {"summary": "A cat sat on a mat."}
      """
    When I run the procedure "summary" with inputs:
      """
      {"text": "The cat sat on the mat all afternoon."}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "summarise"
    And the second prompt for step "summarise" contains "too long"

  @GAT-003
  Scenario: The judge only runs when the checks pass
    Given the procedure "summary" has aipr.toml:
      """
      [steps.summarise]
      checks = ["scripts/short.py"]
      judge = "TEST_JUDGE"
      criteria = "The summary mentions the cat."
      max_attempts = 3
      """
    And a test judge that answers:
      """
      {"pass": true, "reason": "mentions the cat"}
      """
    And a test agent that answers step "summarise" first with:
      """
      {"summary": "A cat, which was very relaxed, sat on a mat for the whole afternoon."}
      """
    And then with:
      """
      {"summary": "A cat sat on a mat."}
      """
    When I run the procedure "summary" with inputs:
      """
      {"text": "The cat sat on the mat all afternoon."}
      """
    Then the exit code is 0
    And the test judge was called 1 times
    And the prompt the test judge received contains "The summary mentions the cat."

  @GAT-004
  Scenario: A judge that rejects sends its reason back to the agent
    Given the procedure "summary" has aipr.toml:
      """
      [steps.summarise]
      judge = "TEST_JUDGE"
      criteria = "The summary mentions the cat."
      max_attempts = 3
      """
    And a test judge that answers first:
      """
      {"pass": false, "reason": "the cat is missing"}
      """
    And then answers:
      """
      {"pass": true, "reason": "ok"}
      """
    And a test agent that answers step "summarise" first with:
      """
      {"summary": "Something sat somewhere."}
      """
    And then with:
      """
      {"summary": "A cat sat on a mat."}
      """
    When I run the procedure "summary" with inputs:
      """
      {"text": "The cat sat on the mat all afternoon."}
      """
    Then the exit code is 0
    And the second prompt for step "summarise" contains "the cat is missing"

  @GAT-005
  Scenario: The attempts of the gates are bounded by max_attempts
    Given a test agent that always answers step "summarise" with:
      """
      {"summary": "A cat, which was very relaxed, sat on a mat for the whole afternoon."}
      """
    When I run the procedure "summary" with inputs:
      """
      {"text": "The cat sat on the mat all afternoon."}
      """
    Then the exit code is 2
    And the test agent was called 3 times for step "summarise"
    And its "failed_step" is "summarise"

  @GAT-006
  Scenario: aipr.toml naming a step that is not a Task_Agent is refused
    Given the procedure "summary" has aipr.toml:
      """
      [steps.nonexistent]
      checks = ["scripts/short.py"]
      """
    When I run "aipr validate summary"
    Then the exit code is 1
    And the output contains "error unknown_step"
    And the output contains "aipr.toml"

  @GAT-007
  Scenario: A check that does not exist is rejected before anything runs
    Given the procedure "summary" has aipr.toml:
      """
      [steps.summarise]
      checks = ["scripts/missing.py"]
      """
    When I run "aipr validate summary"
    Then the exit code is 1
    And the output contains "missing_file"
    And the output contains "scripts/missing.py"

  @GAT-008
  Scenario: A judge that is not a command is rejected
    Given the procedure "summary" has aipr.toml:
      """
      [steps.summarise]
      checks = ["scripts/short.py"]
      judge = ["not", "a", "string"]
      """
    When I run "aipr validate summary"
    Then the exit code is 1
    And the output contains "aipr.toml"
    And the output contains "judge"
    And the output contains "error invalid_config"

  @GAT-009
  Scenario: An aipr.toml whose steps table has the wrong shape is rejected
    Given the procedure "summary" has aipr.toml:
      """
      steps = 3
      """
    When I run "aipr validate summary"
    Then the exit code is 1
    And the output contains "aipr.toml"
    And the output contains "steps"
    And the output contains "error invalid_config"

  @GAT-010
  Scenario: A judge command with an unclosed quote is rejected
    Given the procedure "summary" has aipr.toml:
      """
      [steps.summarise]
      checks = ["scripts/short.py"]
      judge = "python 'x"
      """
    When I run "aipr validate summary"
    Then the exit code is 1
    And the output contains "aipr.toml"
    And the output contains "judge"
    And the output contains "error invalid_config"

  @GAT-011
  Scenario: An aipr.toml that is not TOML is a syntax error
    Given the procedure "summary" has aipr.toml:
      """
      [steps.summarise
      """
    When I run "aipr validate summary"
    Then the exit code is 1
    And the output contains "aipr.toml"
    And the output contains "error syntax_error"

  @GAT-012
  Scenario: A check path that climbs out of the folder is unsafe_path
    Given the procedure "summary" has aipr.toml:
      """
      [steps.summarise]
      checks = ["../outside.py"]
      """
    When I run "aipr validate summary"
    Then the exit code is 1
    And the output contains the line "aipr.toml: error unsafe_path: ../outside.py in summarise must be relative to the procedure folder"

  @GAT-013
  Scenario: A judge that cannot start fails the step and keeps the attempts made
    Given the procedure "summary" has aipr.toml:
      """
      [steps.summarise]
      checks = ["scripts/short.py"]
      judge = "no-such-judge-command-xyz"
      criteria = "The summary mentions the cat."
      max_attempts = 3
      """
    And a test agent that answers step "summarise" first with:
      """
      {"summary": "A cat, which was very relaxed, sat on a mat for the whole afternoon."}
      """
    And then with:
      """
      {"summary": "A cat sat on a mat."}
      """
    And I have run the procedure "summary" with inputs:
      """
      {"text": "The cat sat on the mat all afternoon."}
      """
    When I trace step "summarise" of that run
    Then the exit code is 0
    And the output contains the line "summarise agent failed attempts=2"
    And the output contains "too long"
    And the output contains "A cat sat on a mat."
    And the output contains "the judge command did not run"

  @GAT-014
  Scenario: A judge that cannot start fails the run with the code server
    Given the procedure "summary" has aipr.toml:
      """
      [steps.summarise]
      checks = ["scripts/short.py"]
      judge = "no-such-judge-command-xyz"
      criteria = "The summary mentions the cat."
      max_attempts = 3
      """
    And a test agent that always answers step "summarise" with:
      """
      {"summary": "A cat sat on a mat."}
      """
    When I run the procedure "summary" with inputs:
      """
      {"text": "The cat sat on the mat all afternoon."}
      """
    Then the exit code is 2
    And its "failed_step" is "summarise"
    And its "code" is "server"
    And the output contains "the judge command did not run"
    And the test agent was called 1 times for step "summarise"

  @GAT-015
  Scenario: Criteria with no judge to read them are not valid, so they are not skipped in silence
    Given the procedure "summary" has aipr.toml:
      """
      [steps.summarise]
      checks = ["scripts/short.py"]
      criteria = "The summary mentions the cat."
      """
    When I run "aipr validate summary"
    Then the exit code is 1
    And the output contains the line "aipr.toml: error invalid_config: summarise has criteria and no judge"
