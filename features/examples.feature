Feature: Example procedures that come with aipr, to check a program that runs procedures
  A program that runs procedures through aipr.api gives it its own ports. The walk of the
  procedure is aipr's, so what can go wrong is in them: how a script is started and where the
  run file is kept. aipr.examples has a few small procedures as data, with their inputs, every
  answer written down and how the run has to end. The program runs them through its own ports
  and compares the result and the run file it stored. They need no agent, no decision model and
  no network: the examples answer for them, so those ports of the program are not checked.

  They are aipr's own procedures, not copies of the AIP examples.

  Rule: They end as they say

    @EXA-001
    Scenario: Every example ends as it says with the adapters of aipr
      When I run every example through the library with the adapters of aipr
      Then no example has problems

    @EXA-002
    Scenario: Together the examples have every kind of step, every gate, a pause and a run that fails
      When I load every example
      Then their steps are of the kinds "start, agent, script, route, decide, aggregate, end"
      And their agent steps have the gates "type, check, judge"
      And one of them pauses
      And one of them ends as "failed"

  Rule: A port that is wrong is seen

    @EXA-003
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
        | leaves out the exit code              | broken  |
        | leaves out what stderr says           | broken  |

    @EXA-004
    Scenario Outline: A store made wrong is seen in the run file or in the resume of the example that pauses
      When I run every example through the library with a store that <fault>
      Then the example "approval" ends with "<problem>"

      Examples:
        | fault                                  | problem                                         |
        | keeps only the first save              | only a paused run takes answers                 |
        | never saves the answer to a pause      | it was answered or cancelled                    |
        | saves the second answer to a pause too | the same pause was answered twice               |
        | stops saving after the pause           | the stored run is paused, not done              |

  Rule: What they say

    @EXA-005
    Scenario: The problem says how the run ended and how it had to
      When I run every example through the library with a script port that says that every script went well
      Then the example "broken" ends with "the run is done, not failed"

    @EXA-006
    Scenario: A question the example has no answer for ends the run with its cause
      When I ask the agent of the example "notes" about the step "other"
      Then the agent is unavailable with the cause "the example notes has no answer left for other"
