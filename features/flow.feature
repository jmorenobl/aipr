Feature: Flow diagnostics name their line, and a loop's braces hold in both directions
  The compiler "reports against source lines" (AIP 0.9 spec, section 2.2, first
  paragraph). unreachable_step is "nothing reaches a step or loop"; jump_into_body
  and flow_leaves_body are "a Next_Step or branch crosses a loop's braces in
  either direction" (section 2.2, table of codes). Nothing outside a body points
  into it and nothing inside leaves it but through the loop's own lines (section
  2.2, "Loops"; section 2.6): a body is entered through its loop, by the loop's
  name, and the first step of a body is no exception. A flow is a Next_Step, a
  branch, a Confidence_Below or a loop's exit line, and the diagnostic is on the
  line of the one at fault.

  @FLW-001
  Scenario: An unreachable step is reported at its line, and only the first in the file
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      Task_Agent orphan "Say goodbye to {name}." {
        Read name
        Produce farewell: string "The farewell."
        Next_Step end
      }

      Task_Agent stray "Wave at {name}." {
        Read name
        Produce wave: string "The wave."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:14: error unreachable_step: orphan is not reached by any step"
    And the output does not contain "stray"

  @FLW-002
  Scenario: A loop nothing enters is reported once, as the loop, at its header
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft."

      Start "Input." {
        draft: string "A draft."
        Next_Step end
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Next_Step proofread
        }

        Task_Agent proofread "Proofread the draft: {draft}" {
          Read draft
          Produce final: string "The proofread draft."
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
    And the output contains the line "procedure.aip:8: error unreachable_step: Loop polish is not reached by any step"
    And the output does not contain "improve"
    And the output does not contain "proofread"

  @FLW-003
  Scenario: A nested For nothing enters is reported as the For, inside a loop that is entered
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft."

      Start "Input." {
        draft: string "A draft."
        notes: list "Notes to apply."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        For each Over notes As note, At_Most 5 {
          Task_Agent apply "Apply {note} to the draft: {draft}" {
            Read draft
            Produce applied: string "The draft with the note applied."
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
    And the output contains the line "procedure.aip:16: error unreachable_step: For each is not reached by any step"
    And the output does not contain "apply is not"

  @FLW-004
  Scenario: A step nothing reaches inside a loop that is entered is reported as the step
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft."

      Start "Input." {
        draft: string "A draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Task_Agent proofread "Proofread the draft: {draft}" {
          Read draft
          Produce final: string "The proofread draft."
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
    And the output contains the line "procedure.aip:15: error unreachable_step: proofread is not reached by any step"
    And the output does not contain "Loop polish is not"

  @FLW-005
  Scenario: A branch that leaves a For body is flow_leaves_body at the line of the branch
    Given a procedure folder "answer" with procedure.aip:
      """
      Procedure answer "Answer tickets."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5 {
        Task_Agent check "Is the ticket urgent? {ticket}" {
          Read ticket
          Produce urgent: true_or_false "Whether it is urgent."
          Next_Step by_urgent
        }

        Route by_urgent "Escalate or go on." {
          Read urgent
          false -> Continue
          true -> escalate
        }

        Next_Step escalate
      }

      Task_Agent escalate "Escalate the tickets: {tickets}" {
        Read tickets
        Produce link: string "Where it was escalated."
        Next_Step end
      }

      End "The link." {
        Read link
      }
      """
    When I run "aipr validate answer"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error flow_leaves_body: by_urgent goes to escalate, which is outside For each"

  @FLW-006
  Scenario: A Confidence_Below that leaves a body is flow_leaves_body at its own line
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Execute check "Check the draft." {
          Read draft
          Run_Script scripts/check.py
          Produce ready: true_or_false "Whether the draft is ready."
          Next_Step by_ready
        }

        Route by_ready "Stop or go on." {
          Read ready
          Confidence_Below 0.8 -> end
          true -> Continue
          false -> Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And the procedure "polish" has a script "scripts/check.py" that prints {"ready": true}
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error flow_leaves_body: by_ready goes to end, which is outside Loop polish"

  @FLW-007
  Scenario: A Next_Step to the first step of a body is jump_into_body: a loop is entered by its name
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft."

      Start "Input." {
        draft: string "A draft."
        Next_Step improve
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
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
    And the output contains the line "procedure.aip:5: error jump_into_body: start goes to improve, which is inside Loop polish"

  @FLW-008
  Scenario: A branch to the first step of a For body is jump_into_body at the line of the branch
    Given a procedure folder "answer" with procedure.aip:
      """
      Procedure answer "Answer tickets."

      Start "Input." {
        tickets: list "The tickets."
        urgent: true_or_false "Whether to answer now."
        Next_Step by_urgent
      }

      Route by_urgent "Answer now or not at all." {
        Read urgent
        true -> reply
        false -> end
      }

      For each Over tickets As ticket, At_Most 5 {
        Task_Agent reply "Answer the ticket: {ticket}" {
          Read ticket
          Produce answer: string "The answer."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate answer"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error jump_into_body: by_urgent goes to reply, which is inside For each"

  @FLW-009
  Scenario: A Confidence_Below that points into a body is jump_into_body at its own line
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step check
      }

      Execute check "Check the draft." {
        Read draft
        Run_Script scripts/check.py
        Produce ready: true_or_false "Whether the draft is ready."
        Next_Step by_ready
      }

      Route by_ready "Polish or not." {
        Read ready
        true -> end
        false -> polish
        Confidence_Below 0.8 -> proofread
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Next_Step proofread
        }

        Task_Agent proofread "Proofread the draft: {draft}" {
          Read draft
          Produce final: string "The proofread draft."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And the procedure "polish" has a script "scripts/check.py" that prints {"ready": true}
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:20: error jump_into_body: by_ready goes to proofread, which is inside Loop polish"

  @FLW-010
  Scenario: A loop's exit line that points into another loop's body is jump_into_body at the exit line
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Draft, then polish."

      Start "Input." {
        topic: string "A topic."
        Next_Step draft
      }

      Loop draft 2 Times {
        Task_Agent write "Write about {topic}." {
          Read topic
          Produce text: string "The text."
          Continue
        }

        Next_Step improve
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the text: {text}" {
          Read text
          Produce text: string "The improved text."
          Continue
        }

        Next_Step end
      }

      End "The text." {
        Read text
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error jump_into_body: Loop draft exits to improve, which is inside Loop polish"

  @FLW-011
  Scenario: A nested loop is entered by its name and exits to a step of the body around it
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft."

      Start "Input." {
        draft: string "A draft."
        notes: list "Notes to apply."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Next_Step each
        }

        For each Over notes As note, At_Most 5 {
          Task_Agent apply "Apply {note} to the draft: {draft}" {
            Read draft
            Produce applied: string "The draft with the note applied."
            Continue
          }

          Next_Step proofread
        }

        Task_Agent proofread "Proofread the draft: {draft}" {
          Read draft
          Produce final: string "The proofread draft."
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

  @FLW-012
  Scenario: Of two nested loops nothing enters, the outer one is reported
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft."

      Start "Input." {
        draft: string "A draft."
        notes: list "Notes to apply."
        Next_Step end
      }

      Loop outer 2 Times {
        For each Over notes As note, At_Most 5 {
          Task_Agent apply "Apply {note} to the draft: {draft}" {
            Read draft
            Produce applied: string "The draft with the note applied."
            Continue
          }

          Next_Step proofread
        }

        Task_Agent proofread "Proofread the draft: {draft}" {
          Read draft
          Produce final: string "The proofread draft."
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
    And the output contains the line "procedure.aip:9: error unreachable_step: Loop outer is not reached by any step"
    And the output does not contain "For each is not"
