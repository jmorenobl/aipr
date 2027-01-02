Feature: Example procedures that come with aipr, to check a program that runs procedures
  A program that runs procedures through aipr.api gives it its own ports: how a script is
  started, where the run file is kept, how the decision model is reached. The walk of the
  procedure is aipr's, so what can go wrong is in the ports. aipr.examples has a few small
  procedures with their inputs, every answer written down and how the run has to end, so that
  the program runs them through its own ports and compares. They need no agent, no decision
  model and no network. Which language they cover is part of what they promise.

  They are aipr's own procedures, not copies of the AIP examples. Three of them are those the
  reference of aipr make shows its agent (features/make_loops.feature, features/make_judging.feature).

  Rule: They end as they say

    @EXA-001
    Scenario: Every example ends as it says with the adapters of aipr
      When I run every example through the library with the adapters of aipr
      Then no example has problems

    @EXA-002
    Scenario: The example that pauses ends as it says once its answers are given
      When I run the example "approval" through the library with the adapters of aipr
      Then the run has status "paused"
      When I resume it with the answers of the example
      Then the example has no problems

    @EXA-003
    Scenario: Together the examples have every kind of step, every form of loop, every gate and the endings of a run
      When I load every example
      Then their steps are of the kinds "start, agent, script, route, decide, aggregate, end"
      And their loops are of the forms "until, times, over, for"
      And their agent steps have the gates "type, check, judge"
      And they end as "done, failed"
      And one of them pauses

  Rule: A port that is wrong is seen

    @EXA-004
    Scenario Outline: A script port made wrong is seen in an example
      When I run every example through the library with a script port that <fault>
      Then the example "<example>" has problems

      Examples:
        | fault                                 | example |
        | leaves out the arguments              | order   |
        | does not find the files of the folder | order   |
        | reads the output as ASCII             | order   |
        | mixes stderr with the output          | order   |
        | says that every script went well      | broken  |

    @EXA-005
    Scenario Outline: A store made wrong is seen in the example that pauses
      When I run every example through the library with a store that <fault>
      Then the example "approval" has problems

      Examples:
        | fault                            |
        | keeps only the first save        |
        | never saves the answer to a pause |

    @EXA-006
    Scenario: The problem says what came out and what was expected
      When I run every example through the library with a script port that says that every script went well
      Then the problem of the example "broken" is "the run ended as done, not failed"

  Rule: Their files

    @EXA-007
    Scenario: An example is written only in an empty folder
      Given a folder "mine" that has a file
      When I write the example "order" in "mine"
      Then it is refused as a usage error that says "mine is not empty"

    @EXA-008
    Scenario: A question the example has no answer for ends the run with its cause
      When I ask the agent of the example "book" about a step it does not have
      Then the agent is unavailable with the cause "the example book has no more answers for other"
