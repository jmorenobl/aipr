Feature: Run loops that repeat until an answer holds
  A Loop Until runs its body in passes. Each pass sees what the pass before it
  wrote. The loop tests its answer before every pass, the first included, and
  again the moment a step of the body produces it; when the answer holds the
  loop ends there and the rest of the pass does not run. At its cap the loop
  fails the run (Else_Fail, the default) or leaves by its exit line (Else_Exit).
  After the loop, <loop>.iterations is how many passes ran.

  Background:
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Write a draft and revise it until it passes the check."
        Requires python 3.10

      Start "Input." {
        topic: string "What to write about."
        Next_Step write
      }

      Task_Agent write "Write a short draft about {topic}." {
        Read topic
        Produce draft: string "The draft."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 3 {
        Task_Agent check "Check the draft." {
          Read draft
          Produce passed: true_or_false "Whether the draft is ready."
          Next_Step fix
        }

        Task_Agent fix "Fix what the check found." {
          Read draft
          Produce draft: string "The fixed draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, passed, revise.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    And the procedure "polish" has a script "scripts/publish.py" that prints {"url": "https://example.com/p"}
    And a procedure folder "lenient" with procedure.aip:
      """
      Procedure lenient "Revise a draft at most twice, then publish it anyway."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        passed: true_or_false "Whether the draft already passed."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 2, Else_Exit {
        Task_Agent check "Check the draft." {
          Read draft
          Produce passed: true_or_false "Whether the draft is ready."
          Next_Step fix
        }

        Task_Agent fix "Fix what the check found." {
          Read draft
          Produce draft: string "The fixed draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, passed, revise.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    And the procedure "lenient" has a script "scripts/publish.py" that prints {"url": "https://example.com/p"}
    And a test agent that answers step "write" with:
      """
      {"draft": "first draft"}
      """

  @LRN-001
  Scenario: A draft that passes the first check is published without a fix
    Given the test agent answers step "check" with:
      """
      {"passed": true}
      """
    When I run the procedure "polish" with inputs:
      """
      {"topic": "loops"}
      """
    Then the exit code is 0
    And the test agent was called 0 times for step "fix"
    And the test agent was called 1 times for step "check"
    And the test agent was called 1 times for step "write"
    And the script "scripts/publish.py" received a JSON object whose "state" is:
      """
      {"draft": "first draft", "passed": {"value": true}, "iterations": 1}
      """

  @LRN-002
  Scenario: A failed check is fixed, and the next pass checks the fixed draft
    Given a test agent that answers step "check" first with:
      """
      {"passed": false}
      """
    And then with:
      """
      {"passed": true}
      """
    And the test agent answers step "fix" with:
      """
      {"draft": "second draft"}
      """
    When I run the procedure "polish" with inputs:
      """
      {"topic": "loops"}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "check"
    And the test agent was called 1 times for step "fix"
    And the test agent was called 1 times for step "write"
    And the second prompt for step "check" contains "second draft"
    And the script "scripts/publish.py" received a JSON object whose "state" is:
      """
      {"draft": "second draft", "passed": {"value": true}, "iterations": 2}
      """

  @LRN-003
  Scenario: At its cap the loop fails the run, after a fix that no pass checks
    Given a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    And a test agent that always answers step "fix" with:
      """
      {"draft": "second draft"}
      """
    When I run the procedure "polish" with inputs:
      """
      {"topic": "loops"}
      """
    Then the exit code is 2
    And the test agent was called 3 times for step "check"
    And the test agent was called 3 times for step "fix"
    And the output contains "loop_cap: revise ran 3 passes, At_Most 3"
    And the output is a JSON object whose "done" is false
    And its "failed_step" is "revise"

  @LRN-004
  Scenario: With Else_Exit the loop leaves by its exit line at the cap
    Given a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    And a test agent that always answers step "fix" with:
      """
      {"draft": "better draft"}
      """
    When I run the procedure "lenient" with inputs:
      """
      {"draft": "rough draft", "passed": false}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "check"
    And the test agent was called 2 times for step "fix"
    And the script "scripts/publish.py" received a JSON object whose "state" is:
      """
      {"draft": "better draft", "passed": {"value": false}, "iterations": 2}
      """

  @LRN-005
  Scenario: An answer that already holds when the loop is reached runs no pass
    When I run the procedure "lenient" with inputs:
      """
      {"draft": "rough draft", "passed": true}
      """
    Then the exit code is 0
    And the test agent was never called
    And the script "scripts/publish.py" received a JSON object whose "state" is:
      """
      {"draft": "rough draft", "passed": {"value": true}, "iterations": 0}
      """

  @LRN-006
  Scenario: The agent in a loop is told which pass it is on, and when it is the last
    Given a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    And a test agent that always answers step "fix" with:
      """
      {"draft": "better draft"}
      """
    When I run the procedure "lenient" with inputs:
      """
      {"draft": "rough draft", "passed": false}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "check" contains "Loop revise: pass 1 of 2"
    And that prompt does not contain "last pass"
    And the prompt the test agent received for step "fix" contains "Loop revise: pass 1 of 2"
    And that prompt does not contain "last pass"
    And the second prompt for step "fix" contains "Loop revise: pass 2 of 2"
    And that prompt contains "last pass"

  @LRN-007
  Scenario: The trace shows each pass and why the loop ended
    Given a test agent that answers step "check" first with:
      """
      {"passed": false}
      """
    And then with:
      """
      {"passed": true}
      """
    And the test agent answers step "fix" with:
      """
      {"draft": "second draft"}
      """
    And I have run the procedure "polish" with inputs:
      """
      {"topic": "loops"}
      """
    When I trace that run
    Then the exit code is 0
    And the output lists the steps "start, write, check, fix, check, publish, end" in that order
    And the output contains the line "write agent ok attempts=1"
    And the output contains the line "check agent ok attempts=1 pass=1"
    And the output contains the line "fix agent ok attempts=1 pass=1"
    And the output contains the line "check agent ok attempts=1 pass=2"
    And the output contains the line "revise loop ok iterations=2 reason=until"
    And the output contains the line "publish script ok attempts=1"

  @LRN-008
  Scenario: The trace of a run that reached the cap says so
    Given a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    And a test agent that always answers step "fix" with:
      """
      {"draft": "second draft"}
      """
    And I have run the procedure "polish" with inputs:
      """
      {"topic": "loops"}
      """
    When I trace that run
    Then the exit code is 0
    And the output lists the steps "start, write, check, fix, check, fix, check, fix" in that order
    And the output contains the line "fix agent ok attempts=1 pass=3"
    And the output contains the line "revise loop failed iterations=3 reason=cap"
    And the output does not contain "publish"

  @LRN-009
  Scenario: The trace says why a loop with Else_Exit ended
    Given a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    And a test agent that always answers step "fix" with:
      """
      {"draft": "better draft"}
      """
    And I have run the procedure "lenient" with inputs:
      """
      {"draft": "rough draft", "passed": false}
      """
    When I trace that run
    Then the exit code is 0
    And the output lists the steps "start, check, fix, check, fix, publish, end" in that order
    And the output contains the line "revise loop ok iterations=2 reason=cap"

  @LRN-010
  Scenario: A loop that runs no pass is in the trace with no iterations
    Given I have run the procedure "lenient" with inputs:
      """
      {"draft": "rough draft", "passed": true}
      """
    When I trace that run
    Then the exit code is 0
    And the output contains the line "revise loop ok iterations=0 reason=until"
    And the output lists the steps "start, publish, end" in that order

  @LRN-011
  Scenario: The run file keeps the last value of each key and no loop key
    Given a test agent that answers step "check" first with:
      """
      {"passed": false}
      """
    And then with:
      """
      {"passed": true}
      """
    And the test agent answers step "fix" with:
      """
      {"draft": "second draft"}
      """
    And I have run the procedure "polish" with inputs:
      """
      {"topic": "loops"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And its "state" is:
      """
      {"topic": "loops", "draft": "second draft", "passed": {"value": true}, "url": "https://example.com/p"}
      """
    And its "trace" include one with "step" "revise" and "kind" "loop"

  @LRN-012
  Scenario: A run that failed at the cap keeps its last state and no loop key
    Given a test agent that always answers step "check" with:
      """
      {"passed": false}
      """
    And a test agent that always answers step "fix" with:
      """
      {"draft": "second draft"}
      """
    And I have run the procedure "polish" with inputs:
      """
      {"topic": "loops"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the output is a JSON object whose "status" is "failed"
    And its "state" is:
      """
      {"topic": "loops", "draft": "second draft", "passed": {"value": false}}
      """
    And its "trace" include one with "step" "revise" and "reason" "cap"
