Feature: Run with loop keys
  The runtime keeps each loop's key beside the state, never in it (AIP 0.9 spec,
  section 2.6, "index and iterations, by loop"; runtime.md, "The state"): while
  a loop runs its key is {"index": n}, the pass counted from 0, and once it has
  exited {"iterations": n}, the passes that ran, the one an Until ended included,
  and 0 when it exited at its head. A loop that runs again has only its index.
  Bare index is the pass of the innermost loop running, and once a nested loop
  exits it is the enclosing pass's again; in a For it is the item's position.
  Bare iterations is the count of the last loop that exited in the run. A For
  pass does not see what loops exited in another pass, and after the For,
  iterations is the For's own. A step gets what it reads under the last word of
  the path, and a template or a Decide question names a loop key without
  reading it. The run file's state never holds a loop key.

  Background:
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft." {
          Read draft, polish.index
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, polish
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    And the procedure "tidy" has a script "scripts/publish.py" that prints {"url": "https://example.com/p"}

  @LKR-001
  Scenario: A step reads its loop's pass by the loop's name, counted from 0, under the name index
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
    And prompt 1 the test agent received for step "improve" contains:
      """
      State: {"draft": "rough draft", "index": 0}
      """
    And prompt 2 the test agent received for step "improve" contains:
      """
      State: {"draft": "better draft", "index": 1}
      """
    And the script "scripts/publish.py" received a JSON object whose "state" is:
      """
      {"draft": "best draft", "polish": {"iterations": 2}}
      """

  @LKR-002
  Scenario: A script in a loop body gets bare index on its stdin
    Given a procedure folder "stamp" with procedure.aip:
      """
      Procedure stamp "Stamp a draft twice."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Execute stamp "Stamp the draft with its pass." {
          Read draft, index
          Run_Script scripts/stamp.py
          Produce draft: string "The stamped draft."
          Continue
        }

        Next_Step end
      }

      End "The stamped draft." {
        Read draft
      }
      """
    And the procedure "stamp" has a script "scripts/stamp.py" that prints {"draft": "stamped"}
    When I run the procedure "stamp" with inputs:
      """
      {"draft": "rough draft"}
      """
    Then the exit code is 0
    And the script "scripts/stamp.py" received a JSON object whose "state" is:
      """
      {"draft": "stamped", "index": 1}
      """

  @LKR-003
  Scenario: A loop read whole holds only its index inside its body and only its iterations after it, and End returns it
    Given a procedure folder "count" with procedure.aip:
      """
      Procedure count "Mark each pass, then publish."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Execute mark "Mark the pass." {
          Read polish
          Run_Script scripts/mark.py
          Produce mark: string "The mark."
          Continue
        }

        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft, polish
        Run_Script scripts/publish.py
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft and how it was polished." {
        Read url, polish
      }
      """
    And the procedure "count" has a script "scripts/mark.py" that prints {"mark": "marked"}
    And the procedure "count" has a script "scripts/publish.py" that prints {"url": "https://example.com/p"}
    When I run the procedure "count" with inputs:
      """
      {"draft": "rough draft"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"url": "https://example.com/p", "polish": {"iterations": 2}}
      """
    And the script "scripts/mark.py" received a JSON object whose "state" is:
      """
      {"polish": {"index": 1}}
      """
    And the script "scripts/publish.py" received a JSON object whose "state" is:
      """
      {"draft": "rough draft", "polish": {"iterations": 2}}
      """

  @LKR-004
  Scenario: A prompt template names loop keys without reading them
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve pass {polish.index} ({index}) of {polish}." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step publish
      }

      Task_Agent publish "Publish after {polish.iterations} passes ({iterations}), {polish}." {
        Read draft
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    And a test agent that answers step "improve" first with:
      """
      {"draft": "better draft"}
      """
    And then with:
      """
      {"draft": "best draft"}
      """
    And a test agent that answers step "publish" with:
      """
      {"url": "https://example.com/p"}
      """
    When I run the procedure "tidy" with inputs:
      """
      {"draft": "rough draft"}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "improve" contains:
      """
      Improve pass 0 (0) of {"index": 0}.
      State: {"draft": "rough draft"}
      """
    And prompt 2 the test agent received for step "improve" contains:
      """
      Improve pass 1 (1) of {"index": 1}.
      State: {"draft": "better draft"}
      """
    And prompt 1 the test agent received for step "publish" contains:
      """
      Publish after 2 passes (2), {"iterations": 2}.
      State: {"draft": "best draft"}
      """

  @LKR-005
  Scenario: Bare iterations is the count of the last loop that exited
    Given a procedure folder "warm" with procedure.aip:
      """
      Procedure warm "Warm up once, note it, improve twice, then publish."

      Start "Input." {
        draft: string "The draft."
        Next_Step warm
      }

      Loop warm 1 Times {
        Task_Agent heat "Warm up on the draft." {
          Read draft
          Produce draft: string "The warmed draft."
          Continue
        }

        Next_Step note
      }

      Task_Agent note "Note how the warm-up went." {
        Read iterations
        Produce remark: string "The remark."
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

      Task_Agent publish "Publish the draft." {
        Read draft, iterations
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url, remark
      }
      """
    And a test agent that always answers step "heat" with:
      """
      {"draft": "warm draft"}
      """
    And a test agent that always answers step "note" with:
      """
      {"remark": "warmed"}
      """
    And a test agent that always answers step "improve" with:
      """
      {"draft": "better draft"}
      """
    And a test agent that always answers step "publish" with:
      """
      {"url": "https://example.com/p"}
      """
    When I run the procedure "warm" with inputs:
      """
      {"draft": "rough draft"}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "note" contains:
      """
      State: {"iterations": 1}
      """
    And prompt 1 the test agent received for step "publish" contains:
      """
      State: {"draft": "better draft", "iterations": 2}
      """

  @LKR-006
  Scenario: Bare iterations after a Route is the count of the loop the run took
    Given a procedure folder "length" with procedure.aip:
      """
      Procedure length "Expand a draft three times or trim it twice, then publish it."

      Start "Input." {
        draft: string "The draft."
        Next_Step pick
      }

      Task_Agent pick "Choose whether the draft is too short or too long." {
        Read draft
        Produce length: choice [short, long] "Whether the draft is too short or too long."
        Next_Step by_length
      }

      Route On by_length "Expand a short draft, trim a long one." {
        Read length
        short -> grow
        long  -> shrink
      }

      Loop grow 3 Times {
        Task_Agent expand "Expand the draft." {
          Read draft
          Produce draft: string "The expanded draft."
          Continue
        }

        Next_Step publish
      }

      Loop shrink 2 Times {
        Task_Agent trim "Trim the draft." {
          Read draft
          Produce draft: string "The trimmed draft."
          Continue
        }

        Next_Step publish
      }

      Task_Agent publish "Publish the draft." {
        Read iterations
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    And a test agent that always answers step "pick" with:
      """
      {"length": "short"}
      """
    And a test agent that always answers step "expand" with:
      """
      {"draft": "longer draft"}
      """
    And a test agent that always answers step "publish" with:
      """
      {"url": "https://example.com/p"}
      """
    When I run the procedure "length" with inputs:
      """
      {"draft": "rough draft"}
      """
    Then the exit code is 0
    And the test agent was called 3 times for step "expand"
    And the test agent was called 0 times for step "trim"
    And prompt 1 the test agent received for step "publish" contains:
      """
      State: {"iterations": 3}
      """

  @LKR-007
  Scenario: Bare iterations after an Until loop that exited at its head is 0
    Given a procedure folder "revise" with procedure.aip:
      """
      Procedure revise "Revise a draft until it passes, then publish it."

      Start "Input." {
        draft: string "The draft."
        passed: true_or_false "Whether the draft already passes."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 2 {
        Task_Agent check "Check the draft." {
          Read draft
          Produce passed: true_or_false "Whether the draft passes."
          Continue
        }

        Next_Step publish
      }

      Task_Agent publish "Publish the draft." {
        Read draft, iterations
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    And a test agent that always answers step "publish" with:
      """
      {"url": "https://example.com/p"}
      """
    When I run the procedure "revise" with inputs:
      """
      {"draft": "rough draft", "passed": true}
      """
    Then the exit code is 0
    And the test agent was called 0 times for step "check"
    And prompt 1 the test agent received for step "publish" contains:
      """
      State: {"draft": "rough draft", "iterations": 0}
      """

  @LKR-008
  Scenario: A step inside two loops reads each pass by its loop's name, and an inner loop that runs again has only its index
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Mark each inner pass of each round."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner 3 Times {
          Execute mark "Mark the pass." {
            Read outer, inner
            Run_Script scripts/mark.py
            Produce mark: string "The mark."
            Continue
          }

          Continue
        }

        Next_Step tally
      }

      Execute tally "Tally the rounds." {
        Read iterations, inner
        Run_Script scripts/tally.py
        Produce tally: string "The tally."
        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And the procedure "rounds" has a script "scripts/mark.py" that prints {"mark": "marked"}
    And the procedure "rounds" has a script "scripts/tally.py" that prints {"tally": "done"}
    When I run the procedure "rounds" with inputs:
      """
      {"draft": "rough draft"}
      """
    Then the exit code is 0
    And the script "scripts/mark.py" received a JSON object whose "state" is:
      """
      {"outer": {"index": 1}, "inner": {"index": 2}}
      """
    And the script "scripts/tally.py" received a JSON object whose "state" is:
      """
      {"iterations": 2, "inner": {"iterations": 3}}
      """

  @LKR-009
  Scenario: Bare index is the innermost loop's pass, and the enclosing pass's again once the inner loop exits
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Improve a draft three times per round, and note each round."

      Start "Input." {
        draft: string "The draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner 3 Times {
          Task_Agent work "Improve the draft." {
            Read draft, index
            Produce draft: string "The improved draft."
            Continue
          }

          Next_Step note
        }

        Task_Agent note "Note the round." {
          Read index, inner.iterations
          Produce remark: string "The remark."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft, remark
      }
      """
    And a test agent that always answers step "work" with:
      """
      {"draft": "better draft"}
      """
    And a test agent that always answers step "note" with:
      """
      {"remark": "noted"}
      """
    When I run the procedure "rounds" with inputs:
      """
      {"draft": "rough draft"}
      """
    Then the exit code is 0
    And prompt 4 the test agent received for step "work" contains:
      """
      State: {"draft": "better draft", "index": 0}
      """
    And prompt 6 the test agent received for step "work" contains:
      """
      State: {"draft": "better draft", "index": 2}
      """
    And prompt 1 the test agent received for step "note" contains:
      """
      State: {"index": 0, "iterations": 3}
      """
    And prompt 2 the test agent received for step "note" contains:
      """
      State: {"index": 1, "iterations": 3}
      """

  @LKR-010
  Scenario: In a For, index is the position of the item
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket." {
          Read ticket, index
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    And a test agent that always answers step "draft" with:
      """
      {"reply": "done"}
      """
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["a", "b", "c"]}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "draft" contains:
      """
      State: {"index": 0, "ticket": "a"}
      """
    And prompt 3 the test agent received for step "draft" contains:
      """
      State: {"index": 2, "ticket": "c"}
      """

  @LKR-011
  Scenario: A For pass does not see loops another pass exited, and after the For, iterations is the For's own
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Warm up once, then note and fix each ticket, then report."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step warm
      }

      Loop warm 1 Times {
        Task_Agent heat "Warm up on the tickets." {
          Read tickets
          Produce plan: string "The plan."
          Continue
        }

        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect remark Into remarks {
        Task_Agent note "Note the ticket." {
          Read ticket, iterations
          Produce remark: string "The remark."
          Next_Step fix
        }

        Loop fix 2 Times {
          Task_Agent mend "Mend the ticket." {
            Read ticket
            Produce mended: string "The mended ticket."
            Continue
          }

          Continue
        }

        Next_Step report
      }

      Task_Agent report "Report on the tickets." {
        Read remarks, iterations
        Produce report: string "The report."
        Next_Step end
      }

      End "The report." {
        Read report, plan
      }
      """
    And a test agent that always answers step "heat" with:
      """
      {"plan": "the plan"}
      """
    And a test agent that always answers step "note" with:
      """
      {"remark": "noted"}
      """
    And a test agent that always answers step "mend" with:
      """
      {"mended": "mended"}
      """
    And a test agent that always answers step "report" with:
      """
      {"report": "all noted"}
      """
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["a", "b", "c"]}
      """
    Then the exit code is 0
    And the test agent was called 6 times for step "mend"
    And prompt 2 the test agent received for step "note" contains:
      """
      State: {"iterations": 1, "ticket": "b"}
      """
    And prompt 3 the test agent received for step "note" contains:
      """
      State: {"iterations": 1, "ticket": "c"}
      """
    And prompt 1 the test agent received for step "report" contains:
      """
      State: {"iterations": 3, "remarks": ["noted", "noted", "noted"]}
      """

  @LKR-012
  Scenario: A Decide in a For reads index, and its question names the For's pass
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Judge each draft."

      Start "Input." {
        drafts: list "The drafts."
        Next_Step each
      }

      For each Over drafts As draft, At_Most 3, Collect verdict Into verdicts {
        Decide judge "Judge the draft." {
          Read draft, index
          Answer_Questions {
            clear: true_or_false "Is draft number {each.index} clear?"
          }
          Produce verdict
          Continue
        }

        Next_Step end
      }

      End "The verdicts." {
        Read verdicts
      }
      """
    And the procedure "review" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"clear": {"type": "noul", "noul": 0.9}}}
      """
    When I run the procedure "review" with inputs:
      """
      {"drafts": ["a", "b"]}
      """
    Then the exit code is 0
    And the test decision model received 2 requests
    And request 1 to the test decision model is:
      """
      {"model": "d3", "state": {"draft": "a", "index": 0}, "questions": {"clear": {"type": "noul", "instructions": "Is draft number 0 clear?"}}}
      """
    And request 2 to the test decision model is:
      """
      {"model": "d3", "state": {"draft": "b", "index": 1}, "questions": {"clear": {"type": "noul", "instructions": "Is draft number 1 clear?"}}}
      """

  @LKR-013
  Scenario: Loop keys stay out of the run's state, and the trace records them as what the step read
    Given a test agent that answers step "improve" first with:
      """
      {"draft": "better draft"}
      """
    And then with:
      """
      {"draft": "best draft"}
      """
    And I have run the procedure "tidy" with inputs:
      """
      {"draft": "rough draft"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And its "state" is:
      """
      {"draft": "best draft", "url": "https://example.com/p"}
      """
    And the trace entry of step "improve" has "input":
      """
      {"draft": "rough draft", "index": 0}
      """
    And the trace entry of step "publish" has "input":
      """
      {"draft": "best draft", "polish": {"iterations": 2}}
      """

  @LKR-014
  Scenario: End reads a loop the run went around, and the result does not carry it
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Revise a poor draft twice, then publish it."

      Start "Input." {
        draft: string "The draft."
        Next_Step judge
      }

      Task_Agent judge "Judge the draft." {
        Read draft
        Produce verdict: choice [good, poor] "Whether the draft is good enough."
        Next_Step by_verdict
      }

      Route On by_verdict "Revise only a poor draft." {
        Read verdict
        good -> publish
        poor -> revise
      }

      Loop revise 2 Times {
        Task_Agent redo "Rework the draft." {
          Read draft
          Produce draft: string "The reworked draft."
          Continue
        }

        Next_Step publish
      }

      Task_Agent publish "Publish the draft." {
        Read draft
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url, revise
      }
      """
    And a test agent that always answers step "judge" with:
      """
      {"verdict": "good"}
      """
    And a test agent that always answers step "publish" with:
      """
      {"url": "https://example.com/p"}
      """
    When I run the procedure "review" with inputs:
      """
      {"draft": "rough draft"}
      """
    Then the exit code is 0
    And the test agent was called 0 times for step "redo"
    And its "result" is:
      """
      {"url": "https://example.com/p"}
      """
