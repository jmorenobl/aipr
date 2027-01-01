Feature: A pause inside a For
  The passes of a For are independent, so a pass that waits does not stop the others: the run
  goes on with them and then pauses once, with a task for each pass that waits at the same step
  (AIP 0.9, runtime.md, "Pauses" and "Batching For passes"). The passes that wait at another step
  come in the next pause. All the tasks are answered at once. The result and the trace are
  those of a run that nobody had to answer: the lists and the entries go in the order of the items.

  Background:
    Given a procedure folder "refunds" with procedure.aip:
      """
      Procedure refunds "Decide each refund."

      Start "Input." {
        amounts: list "The amounts."
        Next_Step each
      }

      For each Over amounts As amount, At_Most 5, Collect words Into letters {
        Task_Agent look "Look at {amount}." {
          Read amount
          Produce size: choice [small, big] "How big it is."
          Next_Step by_size
        }

        Route by_size {
          Read size
          small -> write
          big -> approve
        }

        Task_Agent approve "Approve {amount}?" {
          Read amount
          Produce verdict: string "The verdict."
          Next_Step write
        }

        Task_Agent write "Write about {amount}." {
          Read amount
          Produce words: string "The letter."
          Continue
        }

        Next_Step end
      }

      End "The letters." {
        Read letters
      }
      """
    And the procedure "refunds" has aipr.toml:
      """
      [steps.approve]
      pause = true
      """

  @PFO-001
  Scenario: The passes that do not wait end, and the others are asked together
    Given a library agent that gives these answers:
      | step  | answer              |
      | look  | {"size": "big"}     |
      | look  | {"size": "small"}   |
      | look  | {"size": "big"}     |
      | write | {"words": "second"} |
      | write | {"words": "first"}  |
      | write | {"words": "third"}  |
    When I run "refunds" through the library as run "case-1" with inputs:
      """
      {"amounts": [500, 5, 900]}
      """
    Then the library result has status "paused" and run id "case-1"
    And the pause of the library result has these tasks, in order:
      | index | passes | prompt       | state           |
      | 0     | each 0 | Approve 500? | {"amount": 500} |
      | 1     | each 2 | Approve 900? | {"amount": 900} |
    And the trace of "case-1" has these entries, in order:
      | step    | passes |
      | start   |        |
      | look    | each 1 |
      | by_size | each 1 |
      | look    | each 2 |
      | by_size | each 2 |
      | write   | each 2 |
      | look    | each 3 |
      | by_size | each 3 |
    When I answer pause 1 of the run "case-1" of "refunds" through the library with:
      """
      {"0": {"verdict": "yes"}, "1": {"verdict": "no"}}
      """
    Then the library result has status "done" and run id "case-1"
    And the library result holds "letters":
      """
      ["first", "second", "third"]
      """
    And the trace of "case-1" has these entries, in order:
      | step    | passes |
      | start   |        |
      | look    | each 1 |
      | by_size | each 1 |
      | approve | each 1 |
      | write   | each 1 |
      | look    | each 2 |
      | by_size | each 2 |
      | write   | each 2 |
      | look    | each 3 |
      | by_size | each 3 |
      | approve | each 3 |
      | write   | each 3 |
      | each    |        |
      | end     |        |

  @PFO-002
  Scenario: One wrong answer refuses them all
    Given a library agent that gives these answers:
      | step | answer          |
      | look | {"size": "big"} |
    When I run "refunds" through the library as run "case-1" with inputs:
      """
      {"amounts": [500, 900, 700]}
      """
    And I answer pause 1 of the run "case-1" of "refunds" through the library with:
      """
      {"0": {"verdict": "yes"}, "1": {"verdict": 7}}
      """
    Then the library raises AnswersRefusedError with these problems:
      | task | key     | gate | message                            |
      | 1    | verdict | type | verdict: 7 is not of type string   |
      | 2    |         | type | no answer                          |
    And the run file of "case-1" has status "paused"
    And the run file given to resume is as it was, with status "paused" and 7 trace entries

  @PFO-003
  Scenario: Several tasks are answered by their index, not with one object
    Given a library agent that gives these answers:
      | step | answer          |
      | look | {"size": "big"} |
    When I run "refunds" through the library as run "case-1" with inputs:
      """
      {"amounts": [500, 900]}
      """
    And I answer pause 1 of the run "case-1" of "refunds" through the library with:
      """
      {"verdict": "yes"}
      """
    Then the library raises AnswersRefusedError containing "pause 1 has 2 tasks: give the answers by task"
    And the run file of "case-1" has status "paused"

  @PFO-004
  Scenario: The passes that wait at another step come in the next pause
    Given the procedure "refunds" has aipr.toml:
      """
      [steps.approve]
      pause = true

      [steps.write]
      pause = true
      """
    And a library agent that gives these answers:
      | step | answer            |
      | look | {"size": "small"} |
      | look | {"size": "big"}   |
    When I run "refunds" through the library as run "case-1" with inputs:
      """
      {"amounts": [5, 500]}
      """
    Then the pause of the library result has these tasks, in order:
      | index | passes | prompt         |
      | 0     | each 0 | Write about 5. |
    When I answer pause 1 of the run "case-1" of "refunds" through the library with:
      """
      {"words": "first"}
      """
    Then the pause of the library result has these tasks, in order:
      | index | passes | prompt       |
      | 0     | each 1 | Approve 500? |
    When I answer pause 2 of the run "case-1" of "refunds" through the library with:
      """
      {"verdict": "yes"}
      """
    Then the pause of the library result has these tasks, in order:
      | index | passes | prompt           |
      | 0     | each 1 | Write about 500. |
    When I answer pause 3 of the run "case-1" of "refunds" through the library with:
      """
      {"words": "second"}
      """
    Then the library result holds "letters":
      """
      ["first", "second"]
      """

  @PFO-005
  Scenario: A pass that fails after an answer does not make anybody answer twice
    Given a library agent that gives these answers:
      | step  | answer              |
      | look  | {"size": "big"}     |
      | write | {"words": 7}        |
      | write | {"words": "first"}  |
      | write | {"words": "second"} |
    When I run "refunds" through the library as run "case-1" with inputs:
      """
      {"amounts": [500, 900]}
      """
    And I answer pause 1 of the run "case-1" of "refunds" through the library, with at most 1 attempts, with:
      """
      {"0": {"verdict": "yes"}, "1": {"verdict": "no"}}
      """
    Then the library result has status "failed" and run id "case-1"
    And the trace of "case-1" has these entries, in order:
      | step    | passes |
      | start   |        |
      | look    | each 1 |
      | by_size | each 1 |
      | approve | each 1 |
      | write   | each 1 |
      | look    | each 2 |
      | by_size | each 2 |
      | approve | each 2 |
    When I resume the run "case-1" of "refunds" through the library
    Then the library result has status "done" and run id "case-1"
    And the library result holds "letters":
      """
      ["first", "second"]
      """

  @PFO-006
  Scenario: A pass that fails while another waits is run again before anybody is asked
    Given a library agent that gives these answers:
      | step  | answer              |
      | look  | {"size": "big"}     |
      | look  | {"size": "huge"}    |
      | look  | {"size": "big"}     |
    When I run "refunds" through the library, with at most 1 attempts, as run "case-1" with inputs:
      """
      {"amounts": [500, 900, 700]}
      """
    Then the library result has status "failed" and run id "case-1"
    And the library agent was asked 2 times
    When I resume the run "case-1" of "refunds" through the library
    Then the library result has status "paused" and run id "case-1"
    And the pause of the library result has these tasks, in order:
      | index | passes | prompt       |
      | 0     | each 0 | Approve 500? |
      | 1     | each 1 | Approve 900? |
      | 2     | each 2 | Approve 700? |
    And the pause of the library result has id 2
    And the library agent was asked 4 times

  @PFO-007
  Scenario: One pause asks for the passes that wait in a For inside another
    Given a procedure folder "teams" with procedure.aip:
      """
      Procedure teams "Greet every member of every team."

      Start "Input." {
        teams: list "The teams, each a list of names."
        Next_Step each_team
      }

      For each_team Over teams As team, At_Most 5, Collect greetings Into all {
        For each_member Over team As member, At_Most 5, Collect greeting Into greetings {
          Task_Agent greet "Greet {member}" {
            Read member
            Produce greeting: string "The greeting."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The greetings." {
        Read all
      }
      """
    And the procedure "teams" has aipr.toml:
      """
      [steps.greet]
      pause = true
      """
    When I run "teams" through the library as run "case-1" with inputs:
      """
      {"teams": [["Ana", "Luis"], [], ["Eva"]]}
      """
    Then the pause of the library result has these tasks, in order:
      | index | passes                     | prompt     |
      | 0     | each_team 0, each_member 0 | Greet Ana  |
      | 1     | each_team 0, each_member 1 | Greet Luis |
      | 2     | each_team 2, each_member 0 | Greet Eva  |
    When I answer pause 1 of the run "case-1" of "teams" through the library with:
      """
      {"2": {"greeting": "Hi, Eva"}, "0": {"greeting": "Hi, Ana"}, "1": {"greeting": "Hi, Luis"}}
      """
    Then the library result holds "all":
      """
      [["Hi, Ana", "Hi, Luis"], [], ["Hi, Eva"]]
      """
