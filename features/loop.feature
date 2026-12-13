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
