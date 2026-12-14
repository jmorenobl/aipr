Feature: Nest loops inside loops
  A loop's body may hold another loop, a For inside a Loop or a Loop inside a For,
  to any depth. A loop nested in another loop's body ends with its exit line like
  any loop: Next_Step to a step of the same body, or Continue, which ends the pass
  of the loop around it. The body rules hold at every level: a step leaves a body
  only through Continue or the loop's exit line, and enters one only by naming
  the loop.

  @NST-001
  Scenario: A loop inside another loop validates
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Nested."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer Until done, At_Most 2, Else_Fail {
        Loop revise Until passed, At_Most 3, Else_Fail {
          Task_Agent check "Check the draft." {
            Read draft
            Produce passed: true_or_false "Whether the draft passes."
            Next_Step fix
          }

          Task_Agent fix "Fix the draft." {
            Read draft
            Produce draft: string "The fixed draft."
            Continue
          }

          Next_Step review
        }

        Task_Agent review "Review." {
          Read draft
          Produce done: true_or_false "Done."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 5 steps"

  @NST-002
  Scenario: A loop inside a For loop validates
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Polish a reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Loop polish 2 Times {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 3 steps"

  @NST-003
  Scenario: A For loop inside another loop validates
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, twice."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step twice
      }

      Loop twice 2 Times {
        For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 3 steps"

  @NST-004
  Scenario: Loops nest three deep
    Given a procedure folder "deep" with procedure.aip:
      """
      Procedure deep "Three levels."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop middle 2 Times {
          Loop inner 2 Times {
            Task_Agent improve "Improve the draft." {
              Read draft
              Produce draft: string "The improved draft."
              Continue
            }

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
    When I run "aipr validate deep"
    Then the exit code is 0
    And the output contains "ok deep: 3 steps"

  @NST-005
  Scenario: The ticket-triage example validates
    Given the fixture procedure "ticket-triage" from the AIP repository
    When I run "aipr validate ticket-triage"
    Then the exit code is 0
    And the output contains "ok ticket_triage: 9 steps"

  @NST-006
  Scenario: The dynamic-policy example validates
    Given the fixture procedure "dynamic-policy" from the AIP repository
    When I run "aipr validate dynamic-policy"
    Then the exit code is 0
    And the output contains "ok dynamic_policy: 6 steps"

  @NST-007
  Scenario: An inner loop may exit to a step of the outer body, which reads its iterations
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Count the passes of the inner loop."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner 2 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
            Continue
          }

          Next_Step note
        }

        Task_Agent note "Note how many passes the inner loop ran." {
          Read draft, inner.iterations
          Produce remark: string "The remark."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0

  @NST-008
  Scenario: An outer Until may watch an answer only the inner body produces
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "The inner loop decides when the outer one is done."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer Until done, At_Most 3 {
        Loop inner 3 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
                    done: true_or_false "Whether the draft is done."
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
    When I run "aipr validate polish"
    Then the exit code is 0

  @NST-009
  Scenario: A nested loop without an exit line is missing_loop_exit on its header
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Nested."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner 2 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
            Continue
          }
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error missing_loop_exit"

  @NST-010
  Scenario: Continue as the exit line of a loop that is not nested is continue_outside_loop
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Not nested."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Continue
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:15: error continue_outside_loop"

  @NST-011
  Scenario: An inner loop that exits to a step outside the outer body is flow_leaves_body on its exit line
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Nested."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner 2 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
            Continue
          }

          Next_Step publish
        }

        Next_Step publish
      }

      Task_Agent publish "Publish the draft." {
        Read draft
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The url." {
        Read url
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:16: error flow_leaves_body"

  @NST-012
  Scenario: A step of the outer body that points into the inner body is jump_into_body
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Nested."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Task_Agent outline "Outline the draft." {
          Read draft
          Produce outline: string "The outline."
          Next_Step improve
        }

        Loop inner 2 Times {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:12: error jump_into_body"

  @NST-013
  Scenario: A step of the outer body that leads back to the inner loop is cycle_without_loop
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Nested."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner 2 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
            Continue
          }

          Next_Step note
        }

        Task_Agent note "Note the draft." {
          Read draft
          Produce remark: string "The remark."
          Next_Step inner
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:22: error cycle_without_loop"

  @NST-014
  Scenario: A nested loop named like the loop around it is duplicate_step on its header
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Nested."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop outer 2 Times {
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
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error duplicate_step"

  @NST-015
  Scenario: The iterations of a loop inside a For are not available after the For
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Polish a reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3 {
        Loop polish 2 Times {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step report
      }

      Task_Agent report "Report how many passes the last polish ran." {
        Read polish.iterations
        Produce report: string "The report."
        Next_Step end
      }

      End "The report." {
        Read report
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains "procedure.aip:23: error unavailable_key: polish.iterations"

  @NST-016
  Scenario: A key only some passes of an inner Until loop reach is not available after it
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Nested."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop revise Until passed, At_Most 3 {
          Task_Agent check "Check the draft." {
            Read draft
            Produce passed: true_or_false "Whether the draft passes."
            Next_Step fix
          }

          Task_Agent fix "Fix the draft." {
            Read draft
            Produce draft: string "The fixed draft."
                    change: string "What changed."
            Continue
          }

          Next_Step note
        }

        Task_Agent note "Note the last change." {
          Read change
          Produce remark: string "The remark."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:27: error unavailable_key: change"

  @NST-017
  Scenario: Two steps of one pass that produce the same key are duplicate_producer
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Write the draft twice in one pass."

      Start "Input." {
        topic: string "The topic."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        Task_Agent write "Write a draft." {
          Read topic
          Produce draft: string "The draft."
          Next_Step rewrite
        }

        Task_Agent rewrite "Rewrite the draft." {
          Read draft
          Produce draft: string "The new draft."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:17: error duplicate_producer"

  @NST-018
  Scenario: A step after an inner loop that produces a key the inner body produces is duplicate_producer
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Nested."

      Start "Input." {
        topic: string "The topic."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner 2 Times {
          Task_Agent write "Write a draft." {
            Read topic
            Produce draft: string "The draft."
            Continue
          }

          Next_Step rewrite
        }

        Task_Agent rewrite "Rewrite the draft." {
          Read draft
          Produce draft: string "The new draft."
          Continue
        }

        Next_Step end
      }

      End "The topic." {
        Read topic
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:21: error duplicate_producer"

  @NST-019
  Scenario: A step of an inner loop may rewrite a key a step of the outer body produced
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Draft once per round, then revise the draft."

      Start "Input." {
        topic: string "The topic."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        Task_Agent write "Write a draft." {
          Read topic
          Produce draft: string "The draft."
          Next_Step revise
        }

        Loop revise 2 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The topic." {
        Read topic
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0

  @NST-020
  Scenario: The text graph writes a nested loop after the loop around it, and its Continue exit goes to that loop
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Draft once per round, then revise the draft."

      Start "Input." {
        topic: string "The topic."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        Task_Agent write "Write a draft." {
          Read topic
          Produce draft: string "The draft."
          Next_Step revise
        }

        Loop revise 2 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The topic." {
        Read topic
      }
      """
    When I run "aipr graph polish"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      start [start] -> rounds
      rounds [loop] 2 Times -> write, exit -> end
      write [agent] -> revise
      revise [loop] 2 Times -> improve, exit -> rounds
      improve [agent] -> revise
      end [end]
      """

  @NST-021
  Scenario: The text graph points a loop whose body starts with a loop at that loop
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Count the passes of the inner loop."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner 2 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
            Continue
          }

          Next_Step note
        }

        Task_Agent note "Note how many passes the inner loop ran." {
          Read draft, inner.iterations
          Produce remark: string "The remark."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr graph polish"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      start [start] -> outer
      outer [loop] 2 Times -> inner, exit -> end
      inner [loop] 2 Times -> improve, exit -> note
      improve [agent] -> inner
      note [agent] -> outer
      end [end]
      """

  @NST-022
  Scenario: The Mermaid graph draws a nested loop as a subgraph inside the subgraph of the loop around it
    Given the fixture procedure "dynamic-policy" from the AIP repository
    When I run "aipr graph dynamic-policy --format mermaid"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      subgraph Loop_revise ["Loop revise"]
      revise{{"Until check_summary.all_hold, At_Most 3"}}
      subgraph For_review ["For review"]
      review{{"Over policies As policy, At_Most 20, Collect verdict Into verdicts"}}
      check
      end
      summarize_check
      fix
      end
      """
    And the output contains the line "draft --> revise"
    And the output contains the line "revise --> review"
    And the output contains the line "review --> check"
    And the output contains the line "check --> review"
    And the output contains the line "review -->|exit| summarize_check"
    And the output contains the line "fix --> revise"
    And the output contains the line "revise -->|exit| End"

  @NST-023
  Scenario: A step of the inner body that goes to a step of the outer body is flow_leaves_body
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Nested."

      Start "Input." {
        draft: string "A draft."
        Next_Step outer
      }

      Loop outer 2 Times {
        Loop inner 2 Times {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
            Next_Step note
          }

          Next_Step note
        }

        Task_Agent note "Note the draft." {
          Read draft
          Produce remark: string "The remark."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:13: error flow_leaves_body"

  @NST-024
  Scenario: The Mermaid graph sends the Continue exit of a nested loop to the loop around it
    Given the fixture procedure "ticket-triage" from the AIP repository
    When I run "aipr graph ticket-triage --format mermaid"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      subgraph For_each_ticket ["For each_ticket"]
      each_ticket{{"Over tickets As ticket, At_Most 50, Collect reply Into replies"}}
      classify
      by_tone
      draft
      escalate
      subgraph Loop_revise ["Loop revise"]
      revise{{"Until passed, At_Most 4"}}
      check
      fix
      end
      end
      """
    And the output contains the line "draft --> revise"
    And the output contains the line "fix --> revise"
    And the output contains the line "revise -->|exit| each_ticket"
    And the output contains the line "each_ticket -->|exit| summarize"
