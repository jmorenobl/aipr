Feature: Counted loops and folds over a list
  A counted loop, Loop <name> <n> Times, runs its body exactly n passes. A fold,
  Loop <name> Over <list> As <item>, At_Most <n>, runs one pass per item, in
  order, and each pass sees what the pass before it wrote; a list longer than
  the cap fails the run before any pass. In both, each pass sees the state the
  pass before it left, and <loop>.iterations counts the passes once the loop
  has exited. A Route in a loop body may send a branch to Continue.

  Background:
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft a fixed number of times."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, polish.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    And the procedure "tidy" has a script "scripts/publish.py" that prints {"url": "https://example.com/p"}
    And a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Apply each review note to a draft, in order."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        notes: list "The review notes, in order."
        Next_Step apply
      }

      Loop apply Over notes As note, At_Most 3 {
        Task_Agent edit "Apply this note to the draft: {note}" {
          Read draft, note
          Produce draft: string "The edited draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, apply.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    And the procedure "notes" has a script "scripts/publish.py" that prints {"url": "https://example.com/p"}

  @LFM-001
  Scenario: A counted loop runs its body exactly n times, each pass on the last pass's work
    Given a test agent that answers step "improve" first with:
      """
      {"draft": "better draft"}
      """
    And then with:
      """
      {"draft": "best draft"}
      """
    When I run the procedure "tidy" with inputs:
      """
      {"draft": "rough draft"}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "improve"
    And the second prompt for step "improve" contains "better draft"
    And the script "scripts/publish.py" received a JSON object whose "state" is:
      """
      {"draft": "best draft", "iterations": 2}
      """

  @LFM-002
  Scenario: The agent in a counted loop is told which pass it is on, and when it is the last
    Given a test agent that always answers step "improve" with:
      """
      {"draft": "better draft"}
      """
    When I run the procedure "tidy" with inputs:
      """
      {"draft": "rough draft"}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "improve" contains "Loop polish: pass 1 of 2"
    And that prompt does not contain "last pass"
    And the second prompt for step "improve" contains "Loop polish: pass 2 of 2"
    And that prompt contains "This is the last pass: no pass follows it."

  @LFM-003
  Scenario: The trace of a counted loop shows each pass and that it ended by its count
    Given a test agent that always answers step "improve" with:
      """
      {"draft": "better draft"}
      """
    And I have run the procedure "tidy" with inputs:
      """
      {"draft": "rough draft"}
      """
    When I trace that run
    Then the exit code is 0
    And the output lists the steps "start, improve, improve, publish, end" in that order
    And the output contains the line "improve agent ok attempts=1 pass=1"
    And the output contains the line "improve agent ok attempts=1 pass=2"
    And the output contains the line "polish loop ok iterations=2 reason=times"

  @LFM-004
  Scenario: A fold runs one pass per item, in order, each pass on the last pass's work
    Given a test agent that answers step "edit" first with:
      """
      {"draft": "short draft"}
      """
    And then with:
      """
      {"draft": "short warm draft"}
      """
    When I run the procedure "notes" with inputs:
      """
      {"draft": "rough draft", "notes": ["shorter", "warmer"]}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "edit"
    And the prompt the test agent received for step "edit" contains "Apply this note to the draft: shorter"
    And that prompt contains "Loop apply: pass 1 of 2"
    And that prompt does not contain "last pass"
    And the second prompt for step "edit" contains "Apply this note to the draft: warmer"
    And that prompt contains "short draft"
    And that prompt contains "Loop apply: pass 2 of 2"
    And that prompt contains "last pass"
    And the script "scripts/publish.py" received a JSON object whose "state" is:
      """
      {"draft": "short warm draft", "iterations": 2}
      """

  @LFM-005
  Scenario: A fold over an empty list runs no pass
    When I run the procedure "notes" with inputs:
      """
      {"draft": "rough draft", "notes": []}
      """
    Then the exit code is 0
    And the test agent was never called
    And the script "scripts/publish.py" received a JSON object whose "state" is:
      """
      {"draft": "rough draft", "iterations": 0}
      """

  @LFM-006
  Scenario: A fold over a list longer than its cap fails the run before any pass
    When I run the procedure "notes" with inputs:
      """
      {"draft": "rough draft", "notes": ["a", "b", "c", "d"]}
      """
    Then the exit code is 2
    And the test agent was never called
    And the output contains "loop_cap: apply has 4 items, At_Most 3"
    And the output is a JSON object whose "done" is false
    And its "failed_step" is "apply"

  @LFM-007
  Scenario: The trace of a fold as long as its cap says it ended when the items ran out
    Given a test agent that always answers step "edit" with:
      """
      {"draft": "short draft"}
      """
    And I have run the procedure "notes" with inputs:
      """
      {"draft": "rough draft", "notes": ["shorter", "warmer", "clearer"]}
      """
    When I trace that run
    Then the exit code is 0
    And the output lists the steps "start, edit, edit, edit, publish, end" in that order
    And the output contains the line "edit agent ok attempts=1 pass=3"
    And the output contains the line "apply loop ok iterations=3 reason=items"

  @LFM-008
  Scenario: The trace of a fold over too long a list shows the loop failed before any pass
    Given I have run the procedure "notes" with inputs:
      """
      {"draft": "rough draft", "notes": ["a", "b", "c", "d"]}
      """
    When I trace that run
    Then the exit code is 0
    And the output lists the steps "start" in that order
    And the output contains the line "apply loop failed iterations=0 reason=cap"

  @LFM-009
  Scenario: The item of a fold is not left in the state after the loop
    Given a test agent that always answers step "edit" with:
      """
      {"draft": "short draft"}
      """
    And I have run the procedure "notes" with inputs:
      """
      {"draft": "rough draft", "notes": ["shorter", "warmer"]}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And its "state" is:
      """
      {"draft": "short draft", "notes": ["shorter", "warmer"], "url": "https://example.com/p"}
      """

  @LFM-010
  Scenario: A Route in a loop body may end the pass with Continue
    Given a procedure folder "rework" with procedure.aip:
      """
      Procedure rework "Review a draft twice and rework it only when it is poor."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        Task_Agent review "Review the draft." {
          Read draft
          Produce verdict: choice [good, poor] "Whether the draft is good enough."
          Next_Step by_verdict
        }

        Route On by_verdict "Rework only a poor draft." {
          Read verdict
          good -> Continue
          poor -> redo
        }

        Task_Agent redo "Rework the draft." {
          Read draft
          Produce draft: string "The reworked draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    And the procedure "rework" has a script "scripts/publish.py" that prints {"url": "https://example.com/p"}
    And a test agent that answers step "review" first with:
      """
      {"verdict": "good"}
      """
    And then with:
      """
      {"verdict": "poor"}
      """
    And a test agent that always answers step "redo" with:
      """
      {"draft": "reworked draft"}
      """
    And I have run the procedure "rework" with inputs:
      """
      {"draft": "rough draft"}
      """
    When I trace that run
    Then the exit code is 0
    And the output lists the steps "start, review, by_verdict, review, by_verdict, redo, publish, end" in that order
    And the output contains the line "rounds loop ok iterations=2 reason=times"
    And the test agent was called 1 times for step "redo"
    And the second prompt for step "review" contains "Loop rounds: pass 2 of 2"
    And the script "scripts/publish.py" received a JSON object whose "state" is:
      """
      {"draft": "reworked draft"}
      """

  @LFM-011
  Scenario: A counted loop of zero passes has no cap
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft a fixed number of times."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 0 Times {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, polish.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error missing_cap"

  @LFM-012
  Scenario: A counted loop takes no Else_Exit
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft a fixed number of times."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times, Else_Exit {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, polish.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error syntax_error"

  @LFM-013
  Scenario: A fold without At_Most has no cap
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Apply each review note to a draft, in order."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        notes: list "The review notes, in order."
        Next_Step apply
      }

      Loop apply Over notes As note {
        Task_Agent edit "Apply this note to the draft: {note}" {
          Read draft, note
          Produce draft: string "The edited draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, apply.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate notes"
    Then the exit code is 1
    And the output contains "procedure.aip:10: error missing_cap"

  @LFM-014
  Scenario: A fold over a key nothing produces is rejected
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Apply each review note to a draft, in order."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        notes: list "The review notes, in order."
        Next_Step apply
      }

      Loop apply Over remarks As note, At_Most 3 {
        Task_Agent edit "Apply this note to the draft: {note}" {
          Read draft, note
          Produce draft: string "The edited draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, apply.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate notes"
    Then the exit code is 1
    And the output contains "procedure.aip:10: error unknown_key: remarks"

  @LFM-015
  Scenario: A fold over a key that is not a list is rejected
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Apply each review note to a draft, in order."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        notes: string "The review notes, in order."
        Next_Step apply
      }

      Loop apply Over notes As note, At_Most 3 {
        Task_Agent edit "Apply this note to the draft: {note}" {
          Read draft, note
          Produce draft: string "The edited draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, apply.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate notes"
    Then the exit code is 1
    And the output contains "procedure.aip:10: error type_mismatch"

  @LFM-016
  Scenario: The item of a fold cannot be read after the loop
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Apply each review note to a draft, in order."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        notes: list "The review notes, in order."
        Next_Step apply
      }

      Loop apply Over notes As note, At_Most 3 {
        Task_Agent edit "Apply this note to the draft: {note}" {
          Read draft, note
          Produce draft: string "The edited draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, note
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate notes"
    Then the exit code is 1
    And the output contains "procedure.aip:21: error unknown_key: note"

  @LFM-017
  Scenario: A step in a fold may not produce the item
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Apply each review note to a draft, in order."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        notes: list "The review notes, in order."
        Next_Step apply
      }

      Loop apply Over notes As note, At_Most 3 {
        Task_Agent edit "Apply this note to the draft: {note}" {
          Read draft, note
          Produce note: string "The edited note."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, apply.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate notes"
    Then the exit code is 1
    And the output contains "procedure.aip:13: error duplicate_producer"

  @LFM-018
  Scenario: A fold item may not share its name with another key
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Apply each review note to a draft, in order."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        notes: list "The review notes, in order."
        note: string "A note."
        Next_Step apply
      }

      Loop apply Over notes As note, At_Most 3 {
        Task_Agent edit "Apply this note to the draft: {note}" {
          Read draft, note
          Produce draft: string "The edited draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, apply.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate notes"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error duplicate_producer"

  @LFM-020
  Scenario: A run that fails inside a fold keeps the item out of its state
    Given a test agent that always answers step "edit" with:
      """
      {"draft": 7}
      """
    And I have run the procedure "notes" with inputs:
      """
      {"draft": "rough draft", "notes": ["shorter", "warmer"]}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the output is a JSON object whose "status" is "failed"
    And its "state" is:
      """
      {"draft": "rough draft", "notes": ["shorter", "warmer"]}
      """

  @LFM-021
  Scenario: A counted loop may also carry At_Most, and the graph shows it by its count
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft a fixed number of times."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times, At_Most 5 {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, polish.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr graph tidy"
    Then the exit code is 0
    And the output contains the line "polish [loop] 2 Times -> improve, exit -> publish"

  @LFM-022
  Scenario: A counted loop runs exactly its count of passes even when its At_Most is smaller
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft a fixed number of times."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 3 Times, At_Most 2 {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, polish.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    And a test agent that always answers step "improve" with:
      """
      {"draft": "better draft"}
      """
    And I have run the procedure "tidy" with inputs:
      """
      {"draft": "rough draft"}
      """
    When I trace that run
    Then the exit code is 0
    And the output contains the line "polish loop ok iterations=3 reason=times"
    And the test agent was called 3 times for step "improve"
    And prompt 3 the test agent received for step "improve" contains:
      """
      Loop polish: pass 3 of 3
      This is the last pass: no pass follows it.
      """
    And the script "scripts/publish.py" received a JSON object whose "state" is:
      """
      {"draft": "better draft", "iterations": 3}
      """

  @LFM-023
  Scenario: A counted loop with At_Most still takes no Else_Exit
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft a fixed number of times."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times, At_Most 5, Else_Exit {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, polish.iterations
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error syntax_error: Else_Fail and Else_Exit only belong to Loop Until"
