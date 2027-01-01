Feature: Pauses through the library
  A run that pauses gives a result with status "paused" and its pause, and returns: no process
  waits. Whoever answers, now or days later, in this process or another, needs only the saved
  run. Of two answers to one pause, or an answer and a cancel, one wins and the other is told:
  the store saves the first only while the run is still at that pause. A store that cannot do it
  is refused before the run starts.

  Background:
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      pause = true
      """
    And a library agent that gives these answers:
      | step   | answer                            |
      | triage | {"billing": true, "tone": "calm"} |

  @PLI-001
  Scenario: A paused run returns its pause, and the events tell what ran
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "paused" and run id "case-1"
    And the library result has no failure
    And the pause of the library result is the one in the run file of "case-1"
    And the observer got these events, in order:
      | event            | step    | detail |
      | step_started     | start   | start  |
      | step_finished    | start   | ok     |
      | step_started     | triage  | agent  |
      | attempt_accepted | triage  | 1      |
      | step_finished    | triage  | ok     |
      | step_started     | by_tone | route  |
      | step_finished    | by_tone | ok     |
      | run_finished     |         | paused |

  @PLI-002
  Scenario: An answer ends the run, and the events start at the answered step
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I answer pause 1 of the run "case-1" of "billing-support-agent" through the library with:
      """
      {"reply": "It is refunded."}
      """
    Then the library result has status "done" and run id "case-1"
    And the library result holds "reply" with "It is refunded."
    And the steps in the run file of "case-1" are "start, triage, by_tone, reply, end"
    And the run file of "case-1" has no "pause"
    And the run file of "case-1" has no "position"
    And the run file given to resume is as it was, with status "paused" and 3 trace entries
    And the library agent was asked 1 time
    And the observer got these events, in order:
      | event            | step  | detail |
      | step_started     | reply | agent  |
      | attempt_accepted | reply | 1      |
      | step_finished    | reply | ok     |
      | step_started     | end   | end    |
      | step_finished    | end   | ok     |
      | run_finished     |       | done   |

  @PLI-003
  Scenario: The wait is told apart from the work
    Given the library clock reads "2027-01-01T10:00:00Z" when the run pauses and "2027-01-04T10:00:00Z" when it is answered
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the pause in the run file of "case-1" has "since" with "2027-01-01T10:00:00.000+00:00"
    When I answer pause 1 of the run "case-1" of "billing-support-agent" through the library with:
      """
      {"reply": "It is refunded."}
      """
    Then the trace entry of step "reply" in "case-1" has "waited_seconds" with 259200.0
    And the trace entry of step "reply" in "case-1" has "seconds" with 0.0
    And the trace entry of step "reply" in "case-1" has "pause" with 1
    And the trace entry of step "triage" in "case-1" has no "pause"

  @PLI-004
  Scenario: Of two answers to the same pause, the second is refused and changes nothing
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I answer pause 1 of the run "case-1" of "billing-support-agent" through the library with:
      """
      {"reply": "It is refunded."}
      """
    And I answer pause 1 of the run "case-1" of "billing-support-agent" through the library, with the run file it had when it paused, with:
      """
      {"reply": "No refund."}
      """
    Then the library raises UsageError containing "pause 1 of run case-1 is over: it was answered or cancelled"
    And the run file of "case-1" has status "done"
    And the state in the run file of "case-1" holds "reply" with "It is refunded."

  @PLI-005
  Scenario: The accepted answer is saved before any other step runs
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet and thank."

      Start "Input." {
        name: string "The name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step thanks
      }

      Task_Agent thanks "Thank {name}." {
        Read name
        Produce thanks_note: string "The thanks."
        Next_Step end
      }

      End "The output." {
        Read greeting, thanks_note
      }
      """
    And the procedure "greet" has aipr.toml:
      """
      [steps.hello]
      pause = true
      """
    And the library agent raises RuntimeError "socket closed" at step "thanks"
    When I run "greet" through the library as run "case-1" with inputs:
      """
      {"name": "Ana"}
      """
    And I answer pause 1 of the run "case-1" of "greet" through the library with:
      """
      {"greeting": "Hi, Ana"}
      """
    Then the library raises RuntimeError containing "socket closed"
    And the steps in the run file of "case-1" are "start, hello"

  @PLI-006
  Scenario: A paused run is cancelled, and a late answer is refused
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I cancel the run "case-1" through the library
    Then the library result has status "cancelled" and run id "case-1"
    And the run file of "case-1" has status "cancelled"
    And the run file of "case-1" has no "pause"
    When I answer pause 1 of the run "case-1" of "billing-support-agent" through the library, with the run file it had when it paused, with:
      """
      {"reply": "It is refunded."}
      """
    Then the library raises UsageError containing "pause 1 of run case-1 is over: it was answered or cancelled"
    And the run file of "case-1" has status "cancelled"

  @PLI-007
  Scenario: A store that cannot tell two answers apart is refused before the run starts
    Given a library store that can only save
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library raises UsageError containing "step reply can pause and the store has no save_if_paused"
    And the library agent was not called

  @PLI-008
  Scenario: A cancel that comes after the answer changes nothing
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I answer pause 1 of the run "case-1" of "billing-support-agent" through the library with:
      """
      {"reply": "It is refunded."}
      """
    And I cancel the run "case-1" through the library, with the run file it had when it paused
    Then the library raises UsageError containing "pause 1 of run case-1 is over: it was answered or cancelled"
    And the run file of "case-1" has status "done"

  @PLI-009
  Scenario: The file store of aipr refuses the second answer too
    Given the library store is the file store of aipr
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I answer pause 1 of the run "case-1" of "billing-support-agent" through the library with:
      """
      {"reply": "It is refunded."}
      """
    And I answer pause 1 of the run "case-1" of "billing-support-agent" through the library, with the run file it had when it paused, with:
      """
      {"reply": "No refund."}
      """
    Then the library raises UsageError containing "pause 1 of run case-1 is over: it was answered or cancelled"
    And the run file of "case-1" has status "done"
    And the state in the run file of "case-1" holds "reply" with "It is refunded."
