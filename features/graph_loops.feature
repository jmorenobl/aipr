Feature: Show the loops of a procedure in its graph
  aipr graph draws each loop with its head, the steps of its body, the Continue
  arrows back to the head and the exit line. A Next_Step that names a loop
  points at its head. In Mermaid a loop is a subgraph whose id starts with an
  upper-case letter, like the End node, so it never collides with a step name.

  Background:
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft a fixed number of times."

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
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    And a procedure folder "review" with procedure.aip:
      """
      Procedure review "Revise a draft until it is approved, or give up after three passes."

      Start "Input." {
        draft: string "The draft."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 3, Else_Exit {
        Task_Agent rewrite "Rewrite the draft." {
          Read draft
          Produce draft: string "The new draft."
          Next_Step grade
        }

        Task_Agent grade "Grade the draft." {
          Read draft
          Produce severity: choice [low, high] "How much is still wrong."
          Next_Step by_severity
        }

        Route On by_severity "Approve or revise again." {
          Read severity
          low  -> approve
          high -> Continue
        }

        Task_Agent approve "Approve the draft." {
          Read draft
          Produce passed: true_or_false "Whether it is approved."
          Continue
        }

        Next_Step end
      }

      End "The last draft." {
        Read draft
      }
      """
    And a procedure folder "chain" with procedure.aip:
      """
      Procedure chain "Polish a draft twice, then apply each review note."

      Start "Input." {
        draft: string "The draft."
        notes: list "The review notes, in order."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step apply
      }

      Loop apply Over notes As note, At_Most 3 {
        Task_Agent edit "Apply this note to the draft: {note}" {
          Read draft, note
          Produce draft: string "The edited draft."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """

  @GRA-006
  Scenario: The Mermaid graph draws a loop as a subgraph with its head, its body and its exit
    When I run "aipr graph tidy --format mermaid"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      subgraph Loop_polish ["Loop polish"]
      polish{{"2 Times"}}
      improve
      end
      """
    And the output contains the line "start --> polish"
    And the output contains the line "polish --> improve"
    And the output contains the line "improve --> polish"
    And the output contains the line "polish -->|exit| publish"
    And the output contains the line "publish --> End"
    And the output does not contain "Continue"

  @GRA-007
  Scenario: A Route branch to Continue points at the loop head, and a loop can exit to the end
    When I run "aipr graph review --format mermaid"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      subgraph Loop_revise ["Loop revise"]
      revise{{"Until passed, At_Most 3, Else_Exit"}}
      rewrite
      grade
      by_severity
      approve
      end
      """
    And the output contains the line "revise --> rewrite"
    And the output contains the line "by_severity -->|low| approve"
    And the output contains the line "by_severity -->|high| revise"
    And the output contains the line "approve --> revise"
    And the output contains the line "revise -->|exit| End"
    And the output contains the line "End([end])"
    And the output does not contain "Continue"

  @GRA-008
  Scenario: Two loops in a row are two subgraphs, and the first one exits to the head of the second
    When I run "aipr graph chain --format mermaid"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      subgraph Loop_polish ["Loop polish"]
      polish{{"2 Times"}}
      improve
      end
      """
    And the output contains these lines, one after another:
      """
      subgraph Loop_apply ["Loop apply"]
      apply{{"Over notes As note, At_Most 3"}}
      edit
      end
      """
    And the output contains the line "polish -->|exit| apply"
    And the output contains the line "apply --> edit"
    And the output contains the line "edit --> apply"
    And the output contains the line "apply -->|exit| End"

  @GRA-009
  Scenario: The text graph gives each loop a line with its header, its first step and its exit
    When I run "aipr graph chain"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      start [start] -> polish
      polish [loop] 2 Times -> improve, exit -> apply
      improve [agent] -> polish
      apply [loop] Over notes As note, At_Most 3 -> edit, exit -> end
      edit [agent] -> apply
      end [end]
      """

  @GRA-010
  Scenario: In the text graph a Continue, from a step or from a Route branch, goes to the loop
    Given a procedure folder "settle" with procedure.aip:
      """
      Procedure settle "Answer a question until the answer is confirmed."

      Start "Input." {
        question: string "The question."
        Next_Step ask
      }

      Loop ask Until confirmed, At_Most 2 {
        Task_Agent answer "Answer {question}." {
          Read question
          Produce verdict: choice [draft, done] "Whether the answer is done."
          Next_Step by_verdict
        }

        Route On by_verdict "Confirm or ask again." {
          Read verdict
          done  -> confirm
          draft -> Continue
        }

        Task_Agent confirm "Confirm the answer to {question}." {
          Read question
          Produce confirmed: true_or_false "Whether it is confirmed."
          Continue
        }

        Next_Step end
      }

      End "The question." {
        Read question
      }
      """
    When I run "aipr graph settle"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      start [start] -> ask
      ask [loop] Until confirmed, At_Most 2 -> answer, exit -> end
      answer [agent] -> by_verdict
      by_verdict [route] done -> confirm, draft -> ask
      confirm [agent] -> ask
      end [end]
      """

  @GRA-011
  Scenario: The text graph writes Else_Exit on the line of a loop that has it
    When I run "aipr graph review"
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      start [start] -> revise
      revise [loop] Until passed, At_Most 3, Else_Exit -> rewrite, exit -> end
      rewrite [agent] -> grade
      grade [agent] -> by_severity
      by_severity [route] low -> approve, high -> revise
      approve [agent] -> revise
      end [end]
      """
