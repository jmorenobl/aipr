Feature: Example procedures that come with aipr, to check a program that runs procedures
  A program that runs procedures through aipr.api gives it its own ports. The walk of the
  procedure is aipr's, so what can go wrong is in them: how a script is started and where the
  run file is kept. aipr.examples has a few small procedures as data, with their inputs, every
  answer written down and how the run has to end. The program runs them through its own ports
  and compares the run file it stored. They need no agent, no decision model and
  no network: the examples answer for them, so those ports of the program are not checked.

  They are aipr's own procedures, not copies of the AIP examples.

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

  @EXA-003
  Scenario: A script port that leaves out the arguments is seen in an example
    When I run every example through the library with a script port that leaves out the arguments
    Then the example "order" has problems

  @EXA-004
  Scenario: A script port that does not find the files of the folder is seen in an example
    When I run every example through the library with a script port that does not find the files of the folder
    Then the example "order" has problems

  @EXA-005
  Scenario: A script port that reads the output as ASCII is seen in an example
    When I run every example through the library with a script port that reads the output as ASCII
    Then the example "order" has problems

  @EXA-006
  Scenario: A script port that mixes stderr with the output is seen in an example
    When I run every example through the library with a script port that mixes stderr with the output
    Then the example "order" has problems

  @EXA-007
  Scenario: A script port that says that every script went well is seen in an example
    When I run every example through the library with a script port that says that every script went well
    Then the example "broken" has problems

  @EXA-008
  Scenario: A script port that leaves out the exit code is seen in an example
    When I run every example through the library with a script port that leaves out the exit code
    Then the example "broken" has problems

  @EXA-009
  Scenario: A script port that leaves out what stderr says is seen in an example
    When I run every example through the library with a script port that leaves out what stderr says
    Then the example "broken" has problems

  @EXA-010
  Scenario: A store that keeps only the first save is seen in the example that pauses
    When I run every example through the library with a store that keeps only the first save
    Then the example "approval" ends with "only a paused run takes answers"

  @EXA-011
  Scenario: A store that never saves the answer to a pause is seen in the example that pauses
    When I run every example through the library with a store that never saves the answer to a pause
    Then the example "approval" ends with "it was answered or cancelled"

  @EXA-012
  Scenario: A store that saves the second answer to a pause too is seen in the example that pauses
    When I run every example through the library with a store that saves the second answer to a pause too
    Then the example "approval" ends with "the same pause was answered twice"

  @EXA-013
  Scenario: A store that stops saving after the pause is seen in the example that pauses
    When I run every example through the library with a store that stops saving after the pause
    Then the example "approval" ends with "the run is paused, not done"

  @EXA-014
  Scenario: The problem says how the run ended and how it had to
    When I run every example through the library with a script port that says that every script went well
    Then the example "broken" ends with "the run is done, not failed"

  @EXA-015
  Scenario: A question the example has no answer for ends the run with its cause
    When I ask the agent of the example "notes" about the step "other"
    Then the agent is unavailable with the cause "the example notes has no answer left for other"

  @EXA-016
  Scenario: The examples end as they say whatever attempts the program gives a step
    When I run every example through the library with at most 1 attempt
    Then no example has problems

  @EXA-017
  Scenario: The examples end as they say where scripts do not use UTF-8 by themselves
    When I run every example through the library with scripts whose own encoding is not UTF-8
    Then no example has problems
