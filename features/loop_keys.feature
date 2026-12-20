Feature: Loop keys
  Every loop has a key with its name, which the runtime writes (AIP 0.9 spec,
  section 2.6, "index and iterations, by loop"): while the loop runs it holds the
  pass, {"index": n} from 0, and once the loop has exited it holds the passes
  that ran, {"iterations": n}. A step reads <loop>.index inside the loop's body,
  <loop>.iterations after the loop, or the loop whole; bare index is the pass of
  the innermost loop running, and bare iterations the count of the last loop
  that exited. Any other field is unknown_field, a loop key read where the loop
  is neither running nor behind on every path is unavailable_key, and a loop key
  is a plain value, so a Route or an Until on it is condition_on_plain_value
  (section 2.2, table of codes). A question of a Decide that names a key reads it
  (section 2.1, "Questions composed from data"). index and iterations are
  reserved names (section 6, "Reserved names"): a loop, an item, a collected list
  or a key called so is reserved_key, and an item, a collected list or a key
  named like a loop is duplicate_name (section 2.2).

  @LKY-001
  Scenario: A step in a loop body may read the pass by the loop's name, bare, or the loop whole
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft." {
          Read draft, polish.index
          Produce draft: string "The improved draft."
          Next_Step check
        }

        Task_Agent check "Check the draft." {
          Read draft, index
          Produce remark: string "A remark on the draft."
          Next_Step note
        }

        Task_Agent note "Note the remark with its pass." {
          Read remark, polish
          Produce note: string "The note."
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
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 0
    And the output contains "ok tidy: 6 steps"

  @LKY-002
  Scenario: A step after a loop may read its count bare or the loop whole, and End may read it by the loop's name
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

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

      Task_Agent publish "Publish the draft." {
        Read draft, iterations
        Produce url: string "Where it was published."
        Next_Step report
      }

      Task_Agent report "Report how the draft was polished." {
        Read url, polish
        Produce report: string "The report."
        Next_Step end
      }

      End "The published draft." {
        Read url, report, polish.iterations
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 0
    And the output contains "ok tidy: 5 steps"

  @LKY-003
  Scenario: A loop's count read inside its own body is unknown_field
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft." {
          Read draft, polish.iterations
          Produce draft: string "The improved draft."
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
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error unknown_field: polish.iterations: polish is the key of Loop polish, which has only index inside its body"

  @LKY-004
  Scenario: A loop's pass read after the loop is unknown_field
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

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

      Task_Agent publish "Publish the draft." {
        Read draft, polish.index
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error unknown_field: polish.index: polish is the key of Loop polish, which has only iterations after it exits"

  @LKY-005
  Scenario: An outer loop's count read in an inner loop's body is unknown_field, since the outer loop is still running
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Improve a draft twice per round, for two rounds."

      Start "Input." {
        draft: string "The draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner 2 Times {
          Task_Agent improve "Improve the draft." {
            Read draft, outer.iterations
            Produce draft: string "The improved draft."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error unknown_field: outer.iterations: outer is the key of Loop outer, which has only index inside its body"

  @LKY-022
  Scenario: A For's count read inside its own body is unknown_field, and the message calls it a For
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket." {
          Read ticket, each.iterations
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error unknown_field: each.iterations: each is the key of For each, which has only index inside its body"

  @LKY-006
  Scenario: A field a loop key never has is unknown_field
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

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

      Task_Agent publish "Publish the draft." {
        Read draft, polish.count
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error unknown_field: polish.count: polish is the key of Loop polish, which has only iterations after it exits"

  @LKY-007
  Scenario: A loop's count read after a Route that may send the run around the loop is unavailable_key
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
        Read draft, revise.iterations
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:31: error unavailable_key: revise.iterations is read in publish, where Loop revise is neither running nor behind on every path"

  @LKY-008
  Scenario: An inner loop's count read in the outer body before the inner loop is unavailable_key, even though an earlier outer pass ran it
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Plan, then improve a draft twice, for two rounds."

      Start "Input." {
        draft: string "The draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Task_Agent plan "Plan the round." {
          Read draft, inner.iterations
          Produce plan: string "The plan."
          Next_Step inner
        }

        Loop inner 2 Times {
          Task_Agent improve "Improve the draft." {
            Read draft, plan
            Produce draft: string "The improved draft."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error unavailable_key: inner.iterations is read in plan, where Loop inner is neither running nor behind on every path"

  @LKY-009
  Scenario: A loop read whole before the loop is unavailable_key
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Write a draft, improve it twice, then publish it."

      Start "Input." {
        topic: string "The topic."
        Next_Step write
      }

      Task_Agent write "Write a draft." {
        Read topic, polish
        Produce draft: string "The draft."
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
        Read draft
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unavailable_key: polish is read in write, where Loop polish is neither running nor behind on every path"

  @LKY-023
  Scenario: End may read a loop that only some paths ran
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
    When I run "aipr validate review"
    Then the exit code is 0
    And the output contains "ok review: 6 steps"

  @LKY-010
  Scenario: Bare index read outside every loop body is unavailable_key
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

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

      Task_Agent publish "Publish the draft." {
        Read draft, index
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error unavailable_key: index is read in publish, which is in no loop body"

  @LKY-011
  Scenario: Bare iterations read where no loop has exited yet is unavailable_key
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft." {
          Read draft, iterations
          Produce draft: string "The improved draft."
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
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error unavailable_key: iterations is read in improve, but no loop has exited on every path to it"

  @LKY-024
  Scenario: A bare iterations read after a Route that may send the run around every loop is unavailable_key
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
        Read draft, iterations
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:31: error unavailable_key: iterations is read in publish, but no loop has exited on every path to it"

  @LKY-012
  Scenario: A Decide question that names a loop's count inside the loop is unknown_field, on the line of the question
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Judge and improve a draft twice, then publish it."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Decide judge "Judge the draft." {
          Read draft
          Answer_Questions {
            good: true_or_false "Is the draft good after {polish.iterations} passes?"
          }
          Produce verdict
          Next_Step improve
        }

        Task_Agent improve "Improve the draft." {
          Read draft, verdict
          Produce draft: string "The improved draft."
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
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error unknown_field: polish.iterations: polish is the key of Loop polish, which has only index inside its body"

  @LKY-013
  Scenario: A Route on a loop's pass is condition_on_plain_value
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Route On by_pass "Branch on the pass." {
          Read polish.index
          true  -> improve
          false -> improve
        }

        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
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
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error condition_on_plain_value: polish.index is not an answer and a Route cannot branch on it"

  @LKY-014
  Scenario: An Until on an outer loop's pass is condition_on_plain_value
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Improve a draft in rounds."

      Start "Input." {
        draft: string "The draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner Until outer.index, At_Most 2 {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error condition_on_plain_value: outer.index is the Until of Loop inner but it is a plain value"

  @LKY-015
  Scenario: A loop called index is reserved_key
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

      Start "Input." {
        draft: string "The draft."
        Next_Step index
      }

      Loop index 2 Times {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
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
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error reserved_key: index is the name of a loop but the runtime keeps it"

  @LKY-016
  Scenario: The item of a fold called iterations is reserved_key
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Apply each review note to a draft, in order."

      Start "Input." {
        draft: string "The draft."
        notes: list "The review notes, in order."
        Next_Step apply
      }

      Loop apply Over notes As iterations, At_Most 3 {
        Task_Agent edit "Apply this note to the draft: {iterations}" {
          Read draft, iterations
          Produce draft: string "The edited draft."
          Continue
        }

        Next_Step end
      }

      End "The edited draft." {
        Read draft
      }
      """
    When I run "aipr validate notes"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error reserved_key: iterations is the item of Loop apply but the runtime keeps it"

  @LKY-017
  Scenario: The list a For collects into called index is reserved_key
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into index {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error reserved_key: index is the Into list of For each but the runtime keeps it"

  @LKY-018
  Scenario: An input of Start called iterations is reserved_key
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft a given number of times, then publish it."

      Start "Input." {
        draft: string "The draft."
        iterations: integer "How many passes the draft already had."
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
        Read draft
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:5: error reserved_key: iterations is produced in start but the runtime keeps it"

  @LKY-019
  Scenario: A key named like a loop is duplicate_name
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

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

      Task_Agent publish "Publish the draft." {
        Read draft
        Produce polish: string "How polished the published draft is."
        Next_Step end
      }

      End "The published draft." {
        Read draft
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:20: error duplicate_name: polish is produced in publish but it is the name of a loop"

  @LKY-020
  Scenario: The item of a fold named like a loop inside it is duplicate_name
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Apply each review note to a draft twice, in order."

      Start "Input." {
        draft: string "The draft."
        notes: list "The review notes, in order."
        Next_Step outer
      }

      Loop outer Over notes As inner, At_Most 3 {
        Loop inner 2 Times {
          Task_Agent edit "Apply this note to the draft." {
            Read draft
            Produce draft: string "The edited draft."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The edited draft." {
        Read draft
      }
      """
    When I run "aipr validate notes"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error duplicate_name: inner is the item of Loop outer but it is the name of a loop"

  @LKY-021
  Scenario: The list a For collects into named like a loop is duplicate_name
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, then polish the replies twice."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into polish {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the replies." {
          Read tickets
          Produce note: string "A note on the replies."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error duplicate_name: polish is the Into list of For each but it is the name of a loop"

  @LKY-025
  Scenario: An aggregation over a loop's count is condition_on_plain_value
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then sum up."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "The passes that ran." {
        Read polish
        Aggregations {
          all_ran: All polish.iterations
        }
        Produce summary
        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error condition_on_plain_value: polish.iterations is not an answer and cannot be aggregated"

  @LKY-026
  Scenario: An aggregation over the bare index is condition_on_plain_value
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, summing up each pass."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Next_Step summarize
        }

        Aggregate summarize "The pass." {
          Read index
          Aggregations {
            any_pass: Any index
          }
          Produce summary
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error condition_on_plain_value: index is not an answer and cannot be aggregated"

  @LKY-027
  Scenario: A loop's key as the list of a fold is type_mismatch
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then go over the passes."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step recount
      }

      Loop recount Over polish As pass, At_Most 3 {
        Task_Agent note "Write a note on this pass: {pass}" {
          Read pass
          Produce remark: string "The note."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error type_mismatch: polish is the list of Loop recount but it is not a list"

  @LKY-028
  Scenario: A loop's count as the list of a For is type_mismatch
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then go over the passes."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step recount
      }

      For recount Over polish.iterations As pass, At_Most 3 {
        Task_Agent note "Write a note on this pass: {pass}" {
          Read pass
          Produce remark: string "The note."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error type_mismatch: polish.iterations is the list of For recount but it is not a list"

  @LKY-029
  Scenario: An aggregation over a loop's count written exactly as the Read is still condition_on_plain_value
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then sum up."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step summarize
      }

      Aggregate summarize "The passes that ran." {
        Read polish.iterations
        Aggregations {
          all_ran: All polish.iterations
        }
        Produce summary
        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error condition_on_plain_value: polish.iterations is not an answer and cannot be aggregated"

  @LKY-030
  Scenario: An Aggregate before a loop that reads the loop's key is unavailable_key on its Read
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Sum up, then improve a draft twice."

      Start "Input." {
        draft: string "The draft."
        Next_Step summarize
      }

      Aggregate summarize "The passes that ran." {
        Read polish.iterations
        Aggregations {
          all_ran: All polish.iterations
        }
        Produce summary
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
        Read summary
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unavailable_key: polish.iterations is read in summarize, where Loop polish is neither running nor behind on every path"
