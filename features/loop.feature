Feature: Loops that run until a condition holds
  A Loop block repeats its body until a condition on one answer holds, at most a number of
  passes. Its body is a set of steps; a pass ends at Continue, and the block's last line, after
  the body's steps, says where the run goes when the loop exits. Loops are not steps: the step
  count of a procedure counts the steps inside them, not the loops.

  @LOO-001
  Scenario: A procedure with a Loop Until block is valid
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 3, Else_Fail {
        Execute check "Check the draft." {
          Read draft
          Run_Script scripts/check.py
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft." {
          Read draft
          Produce draft: string "The fixed draft."
          Continue
        }

        Next_Step publish
      }

      Task_Agent publish "Write the final text." {
        Read draft, passed
        Produce final: string "The final text."
        Next_Step end
      }

      End "The final text." {
        Read final
      }
      """
    And the procedure "polish" has a script "scripts/check.py" that prints {"passed": true}
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 5 steps"

  @LOO-002
  Scenario: The make_procedure example from the AIP repository is valid
    Given the fixture procedure "make_procedure" from the AIP repository
    When I run "aipr validate make_procedure"
    Then the exit code is 0
    And the output contains "ok make_procedure: 5 steps"

  @LOO-003
  Scenario: A loop without At_Most is rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until passed, Else_Fail {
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

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error missing_cap"

  @LOO-004
  Scenario: A loop block without its exit line is rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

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
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error missing_loop_exit"

  @LOO-005
  Scenario: A step in a loop body that goes to a step outside it is rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 3, Else_Fail {
        Task_Agent check "Check the draft." {
          Read draft
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft." {
          Read draft
          Produce draft: string "The fixed draft."
          Next_Step publish
        }

        Next_Step publish
      }

      Task_Agent publish "Publish the draft." {
        Read draft
        Produce final: string "The final text."
        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:18: error flow_leaves_body"

  @LOO-006
  Scenario: A step outside a loop that goes into its body is rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes, or skip to the fix in a rush."

      Start "Input." {
        draft: string "A draft."
        rush: true_or_false "Whether to skip the first check."
        Next_Step by_rush
      }

      Route On by_rush "Rush or not." {
        Read rush
        true  -> fix
        false -> revise
      }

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

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error jump_into_body"

  @LOO-007
  Scenario: Continue outside a loop body is rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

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

        Next_Step publish
      }

      Task_Agent publish "Publish the draft." {
        Read draft
        Produce final: string "The final text."
        Continue
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:27: error continue_outside_loop"

  @LOO-008
  Scenario: End written inside a loop body is rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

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

        End "The draft." {
          Read draft
        }

        Next_Step end
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:21: error end_in_loop"

  @LOO-009
  Scenario: A loop with no steps is rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step judge
      }

      Task_Agent judge "Judge the draft." {
        Read draft
        Produce passed: true_or_false "Whether the draft passes."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 3, Else_Fail {
        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:14: error empty_loop"

  @LOO-010
  Scenario: A flow that goes back to an earlier step without a loop is rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Fix a draft until it passes, without a loop."

      Start "Input." {
        draft: string "A draft."
        Next_Step check
      }

      Task_Agent check "Check the draft." {
        Read draft
        Produce verdict: choice [good, bad] "Whether the draft passes."
        Next_Step by_verdict
      }

      Route On by_verdict "Done or fix." {
        Read verdict
        good -> end
        bad  -> check
      }

      End "The verdict." {
        Read verdict
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:17: error cycle_without_loop"

  @LOO-011
  Scenario: A loop whose Until watches a key nothing produces is rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until approved, At_Most 3, Else_Fail {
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

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error unknown_key: approved"

  @LOO-012
  Scenario: A loop whose Until watches a plain value is rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until draft, At_Most 3, Else_Fail {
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

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error condition_on_plain_value"

  @LOO-013
  Scenario: A step that produces the runtime's key index is rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 3, Else_Fail {
        Task_Agent check "Check the draft." {
          Read draft
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft." {
          Read draft
          Produce draft: string "The fixed draft."
          Produce index: integer "A number."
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
    And the output contains "procedure.aip:18: error reserved_key"

  @LOO-014
  Scenario: Two steps on one path that produce the same key outside a loop are rejected
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Write a draft twice."

      Start "Input." {
        topic: string "A topic."
        Next_Step write
      }

      Task_Agent write "Write a draft about {topic}." {
        Read topic
        Produce draft: string "The draft."
        Next_Step rewrite
      }

      Task_Agent rewrite "Rewrite the draft." {
        Read draft
        Produce draft: string "The draft, rewritten."
        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:16: error duplicate_producer"

  @LOO-015
  Scenario: A key the body may not have written when the loop ends is not available to a step after it
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 3, Else_Fail {
        Task_Agent check "Check the draft." {
          Read draft
          Produce passed: true_or_false "Whether the draft passes."
          Next_Step fix
        }

        Task_Agent fix "Fix the draft." {
          Read draft
          Produce draft: string "The fixed draft."
          Produce note: string "What was fixed."
          Continue
        }

        Next_Step publish
      }

      Task_Agent publish "Write the final text." {
        Read draft, note
        Produce final: string "The final text."
        Next_Step end
      }

      End "The final text." {
        Read final
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "procedure.aip:26: error unavailable_key: note"

  @LOO-016
  Scenario: The arms of a Route may produce the same key
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Arms."

      Start "Input." {
        draft: string "A draft."
        Next_Step check
      }

      Task_Agent check "Check the draft." {
        Read draft
        Produce verdict: choice [good, bad] "Verdict."
        Next_Step by_verdict
      }

      Route On by_verdict "Done or fix." {
        Read verdict
        good -> praise
        bad  -> scold
      }

      Task_Agent praise "Praise." {
        Read draft
        Produce reply: string "Reply."
        Next_Step end
      }

      Task_Agent scold "Scold." {
        Read draft
        Produce reply: string "Reply."
        Next_Step end
      }

      End "The reply." {
        Read reply
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 6 steps"

  @LOO-017
  Scenario: A counted loop is reported as unsupported
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Revise a draft until a check passes."

      Start "Input." {
        draft: string "A draft."
        Next_Step revise
      }

      Loop revise 3 Times {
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

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains "error unsupported"
    And the output contains "Times"

  @LOO-018
  Scenario: A loop inside another loop is reported as unsupported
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
    Then the exit code is 1
    And the output contains "error unsupported"
