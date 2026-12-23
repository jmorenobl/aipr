Feature: A diagnostic about a loop names it by the word that opened it, and missing_loop_exit says what the exit line is
  A loop is a block with a name, and there are two kinds, Loop and For (AIP 0.9
  spec, section 2.6, "Loops"). The block ends with its exit line, Next_Step
  <step>, which is its last line and is required (missing_loop_exit); a loop
  nested in another loop's body may end with Continue instead (section 2.6, the
  paragraph on the exit line). The code is the spec's (section 2.2, table of
  codes); the words are aipr's. missing_loop_exit names the loop by the word
  its header opens with, Loop or For, as flow_leaves_body, jump_into_body,
  start_in_loop and the header diagnostics already do, and says what the
  missing line may be: for a nested loop, Continue too. empty_loop, end_in_loop
  and continue_outside_loop name the loop by its word as well.

  @LWD-001
  Scenario: A For without an exit line is missing_loop_exit, named For, and the message says what the line is
    Given a procedure folder "commits" with procedure.aip:
      """
      Procedure commits "Describe each commit."

      Start "Input." {
        commits: list "The commits."
        Next_Step each_commit
      }

      For each_commit Over commits As commit, At_Most 5, Collect note Into notes {
        Task_Agent describe "Describe this commit: {commit}" {
          Read commit
          Produce note: string "What the commit does."
          Continue
        }
      }

      End "The notes." {
        Read notes
      }
      """
    When I run "aipr validate commits"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error missing_loop_exit: For each_commit has no exit line: the last line of its block is Next_Step <step>"

  @LWD-002
  Scenario: A nested Loop without an exit line is named Loop, and its exit line may be Continue
    Given a procedure folder "commits" with procedure.aip:
      """
      Procedure commits "Describe each commit until the note is clear."

      Start "Input." {
        commits: list "The commits."
        Next_Step each_commit
      }

      For each_commit Over commits As commit, At_Most 5 {
        Loop polish Until clear, At_Most 2, Else_Exit {
          Task_Agent describe "Describe this commit: {commit}" {
            Read commit
            Produce clear: true_or_false "Whether the note is clear."
            Continue
          }
        }
        Next_Step end
      }

      End "The commits." {
        Read commits
      }
      """
    When I run "aipr validate commits"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error missing_loop_exit: Loop polish has no exit line: the last line of its block is Next_Step <step>, or Continue to end the pass of the loop around it"

  @LWD-003
  Scenario: A For with no steps is empty_loop, named For
    Given a procedure folder "commits" with procedure.aip:
      """
      Procedure commits "Describe each commit."

      Start "Input." {
        commits: list "The commits."
        Next_Step each_commit
      }

      For each_commit Over commits As commit, At_Most 5 {
        Next_Step end
      }

      End "The commits." {
        Read commits
      }
      """
    When I run "aipr validate commits"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error empty_loop: For each_commit has no steps"

  @LWD-004
  Scenario: An End inside the body of a For is end_in_loop, named For
    Given a procedure folder "commits" with procedure.aip:
      """
      Procedure commits "Describe each commit."

      Start "Input." {
        commits: list "The commits."
        Next_Step each_commit
      }

      For each_commit Over commits As commit, At_Most 5 {
        Task_Agent describe "Describe this commit: {commit}" {
          Read commit
          Produce note: string "What the commit does."
          Continue
        }

        End "The commits." {
          Read commits
        }

        Next_Step end
      }
      """
    When I run "aipr validate commits"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error end_in_loop: End is inside For each_commit"

  @LWD-005
  Scenario: Continue as the exit line of a For that is not nested is continue_outside_loop, named For
    Given a procedure folder "commits" with procedure.aip:
      """
      Procedure commits "Describe each commit."

      Start "Input." {
        commits: list "The commits."
        Next_Step each_commit
      }

      For each_commit Over commits As commit, At_Most 5 {
        Task_Agent describe "Describe this commit: {commit}" {
          Read commit
          Produce note: string "What the commit does."
          Continue
        }

        Continue
      }

      End "The commits." {
        Read commits
      }
      """
    When I run "aipr validate commits"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error continue_outside_loop: Continue ends For each_commit, which is not inside another loop"
