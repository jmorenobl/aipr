Feature: The item of a loop over a collected list has the type of the key that was collected
  Collect gathers one key from every pass, and "the key may be a decision key,
  and the list then holds one decision object per pass" (AIP 0.9 spec, section
  2.6, "For: independent passes"). So the item of a loop that goes over an Into
  list holds one value of the collected key, and it is that key wherever the
  procedure asks what a name is: an Over on it needs the collected key to be a
  list (section 2.2, row type_mismatch: "Over names something other than a
  list"); a Route or an Until on it, or on one of its questions when it is a
  decision, is on an answer when the collected key is one (section 2.1,
  "Conditions"; section 2.2, "Routes, loops and aggregations"), with the values
  that answer has, and a diagnostic names the item as it is written. The item
  of any other list, such as an input of Start or a list two loops collect from
  different keys, has no declared type: an Over on it is left to the run, and a Route or an Until on
  it is condition_on_plain_value, as before.

  @ITY-001
  Scenario: An Over on the item of a list of collected strings is type_mismatch: the item is a string
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Answer every complaint of every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect complaints Into groups {
        Task_Agent split "Split this ticket into its complaints: {ticket}" {
          Read ticket
          Produce complaints: string "The complaints, one per line."
          Continue
        }

        Next_Step again
      }

      For again Over groups As group, At_Most 5, Collect answers Into answered {
        For parts Over group As complaint, At_Most 5, Collect answer Into answers {
          Task_Agent reply "Answer this complaint: {complaint}" {
            Read complaint
            Produce answer: string "The answer."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The answers." {
        Read answered
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error type_mismatch: group is the list of For parts but it is not a list"

  @ITY-002
  Scenario: An Over on the item of a list of collected lists is valid
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Answer every complaint of every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect complaints Into groups {
        Task_Agent split "Split this ticket into its complaints: {ticket}" {
          Read ticket
          Produce complaints: list "The complaints."
          Continue
        }

        Next_Step again
      }

      For again Over groups As group, At_Most 5, Collect answers Into answered {
        For parts Over group As complaint, At_Most 5, Collect answer Into answers {
          Task_Agent reply "Answer this complaint: {complaint}" {
            Read complaint
            Produce answer: string "The answer."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The answers." {
        Read answered
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 4 steps"

  @ITY-003
  Scenario: A Route may branch on the item of a list of collected answers
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Say which tickets are urgent, then write a note for each."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect urgent Into flags {
        Task_Agent check "Is this ticket urgent? {ticket}" {
          Read ticket
          Produce urgent: true_or_false "Whether the ticket is urgent."
          Continue
        }

        Next_Step again
      }

      For again Over flags As flag, At_Most 5, Collect note Into notes {
        Route by_flag "Branch on whether the ticket was urgent." {
          Read flag
          true  -> alarm
          false -> calm
        }

        Task_Agent alarm "Write an alarm." {
          Read flag
          Produce note: string "The note."
          Continue
        }

        Task_Agent calm "Write a calm note." {
          Read flag
          Produce note: string "The note."
          Continue
        }

        Next_Step end
      }

      End "The notes." {
        Read notes
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 6 steps"

  @ITY-004
  Scenario: A Route on the item of a list of collected choices names every label of the choice, in a Loop Over as in a For
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Say the mood of every ticket, then write a note for each."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect mood Into moods {
        Task_Agent check "What is the mood of this ticket? {ticket}" {
          Read ticket
          Produce mood: choice [angry, calm, happy] "The mood of the ticket."
          Continue
        }

        Next_Step again
      }

      Loop again Over moods As mood_of_one, At_Most 5 {
        Route by_mood "Branch on the mood of the ticket." {
          Read mood_of_one
          angry -> soothe
          calm  -> Continue
        }

        Task_Agent soothe "Write a soothing note." {
          Read mood_of_one
          Produce note: string "The note."
          Continue
        }

        Next_Step end
      }

      End "The moods." {
        Read moods
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:20: error missing_branch: by_mood has no branch for happy of mood_of_one"
    And the output does not contain "condition_on_plain_value"

  @ITY-005
  Scenario: The item of a list of collected decisions has their questions: a Route, a Read and a prompt may name one
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Judge every ticket, then write a note for each."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect verdict Into verdicts {
        Decide judge "Judge this ticket." {
          Read ticket
          Answer_Questions {
            ready: true_or_false "Is the ticket ready to close?"
          }
          Produce verdict
          Continue
        }

        Next_Step again
      }

      For again Over verdicts As one, At_Most 5, Collect note Into notes {
        Route by_ready "Branch on whether the ticket was ready." {
          Read one.ready
          true  -> close
          false -> keep
        }

        Task_Agent close "Write a closing note." {
          Read one: decision "The verdict on the ticket."
          Produce note: string "The note."
          Continue
        }

        Task_Agent keep "Write a note that says why the ticket stays open: {one.ready}" {
          Read one.ready.value
          Produce note: string "The note."
          Continue
        }

        Next_Step end
      }

      End "The notes." {
        Read notes
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 6 steps"

  @ITY-006
  Scenario: An Until may watch a question of the item of a list of collected decisions
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Judge every ticket, then work on the ones that are not ready."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect verdict Into verdicts {
        Decide judge "Judge this ticket." {
          Read ticket
          Answer_Questions {
            ready: true_or_false "Is the ticket ready to close?"
          }
          Produce verdict
          Continue
        }

        Next_Step again
      }

      For again Over verdicts As one, At_Most 5 {
        Loop fix Until one.ready, At_Most 2, Else_Exit {
          Task_Agent work "Work on the ticket this verdict is about: {one}" {
            Read one
            Produce progress: string "What was done."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The verdicts." {
        Read verdicts
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 4 steps"

  @ITY-007
  Scenario: A question the collected decision does not have is unknown_field, named as it is written
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Judge every ticket, then write a note for each."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect verdict Into verdicts {
        Decide judge "Judge this ticket." {
          Read ticket
          Answer_Questions {
            ready: true_or_false "Is the ticket ready to close?"
          }
          Produce verdict
          Continue
        }

        Next_Step again
      }

      For again Over verdicts As one, At_Most 5, Collect note Into notes {
        Route by_ready "Branch on whether the ticket was ready." {
          Read one.closed
          true  -> close
          false -> keep
        }

        Task_Agent close "Write a closing note." {
          Read one
          Produce note: string "The note."
          Continue
        }

        Task_Agent keep "Write a note that says why the ticket stays open: {one.ready}" {
          Read one.ready.value
          Produce note: string "The note."
          Continue
        }

        Next_Step end
      }

      End "The notes." {
        Read notes
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:23: error unknown_field: one has no question closed"

  @ITY-008
  Scenario: The item of a list nothing collected is no answer, even when a later step produces an answer of its name
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Look at every ticket, then say whether one was picked."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5 {
        Route by_ticket "Branch on the ticket." {
          Read ticket
          true  -> Continue
          false -> Continue
        }

        Next_Step pick
      }

      Task_Agent pick "Say whether one of these tickets is worth picking: {tickets}" {
        Read tickets
        Produce ticket: true_or_false "Whether a ticket was picked."
        Next_Step end
      }

      End "Whether a ticket was picked." {
        Read ticket
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error condition_on_plain_value: ticket is not an answer and a Route cannot branch on it"

  @ITY-009
  Scenario: The item of a list two For loops collect from different keys has no type: a Route on it is condition_on_plain_value
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Flag every ticket in one of two ways, then write a note for each."

      Start "Input." {
        tickets: list "The tickets."
        mode: choice [quick, careful] "How to flag the tickets."
        Next_Step by_mode
      }

      Route by_mode "Branch on the mode." {
        Read mode
        quick   -> each
        careful -> every
      }

      For each Over tickets As ticket, At_Most 5, Collect urgent Into flags {
        Task_Agent check "Is this ticket urgent? {ticket}" {
          Read ticket
          Produce urgent: true_or_false "Whether the ticket is urgent."
          Continue
        }

        Next_Step again
      }

      For every Over tickets As ticket, At_Most 5, Collect mood Into flags {
        Task_Agent weigh "What is the mood of this ticket? {ticket}" {
          Read ticket
          Produce mood: choice [angry, calm] "The mood of the ticket."
          Continue
        }

        Next_Step again
      }

      For again Over flags As flag, At_Most 5, Collect note Into notes {
        Route by_flag "Branch on the flag." {
          Read flag
          true  -> alarm
          false -> quiet
        }

        Task_Agent alarm "Write an alarm." {
          Read flag
          Produce note: string "The note."
          Continue
        }

        Task_Agent quiet "Write a calm note." {
          Read flag
          Produce note: string "The note."
          Continue
        }

        Next_Step end
      }

      End "The notes." {
        Read notes
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:37: error condition_on_plain_value: flag is not an answer and a Route cannot branch on it"

  @ITY-010
  Scenario: An Until on the item names the item as it is written, never the collected key
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Say the mood of every ticket, then soothe the ones that need it."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect mood Into moods {
        Task_Agent check "What is the mood of this ticket? {ticket}" {
          Read ticket
          Produce mood: choice [angry, calm, happy] "The mood of the ticket."
          Continue
        }

        Next_Step again
      }

      For again Over moods As mood_of_one, At_Most 5 {
        Loop fix Until mood_of_one == furious, At_Most 2, Else_Exit {
          Task_Agent soothe "Write a soothing note." {
            Read mood_of_one
            Produce note: string "The note."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The moods." {
        Read moods
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error unknown_label: furious is not a label of mood_of_one (angry, calm, happy)"

  @ITY-011
  Scenario: The value of an answer of the item is a plain value: an Until on it stays condition_on_plain_value
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Judge every ticket, then work on the ones that are not ready."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect verdict Into verdicts {
        Decide judge "Judge this ticket." {
          Read ticket
          Answer_Questions {
            ready: true_or_false "Is the ticket ready to close?"
          }
          Produce verdict
          Continue
        }

        Next_Step again
      }

      For again Over verdicts As one, At_Most 5 {
        Loop fix Until one.ready.value, At_Most 2, Else_Exit {
          Task_Agent work "Work on the ticket this verdict is about: {one}" {
            Read one
            Produce progress: string "What was done."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The verdicts." {
        Read verdicts
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error condition_on_plain_value: one.ready.value is the Until of Loop fix but it is a plain value"

  @ITY-012
  Scenario: A typed Read of the item says the type of the collected key
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Say which tickets are urgent, then write a note for each."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect urgent Into flags {
        Task_Agent check "Is this ticket urgent? {ticket}" {
          Read ticket
          Produce urgent: true_or_false "Whether the ticket is urgent."
          Continue
        }

        Next_Step again
      }

      For again Over flags As flag, At_Most 5, Collect note Into notes {
        Task_Agent write "Write a note for this flag: {flag}" {
          Read flag: string "Whether the ticket was urgent."
          Produce note: string "The note."
          Continue
        }

        Next_Step end
      }

      End "The notes." {
        Read notes
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:20: error type_mismatch: flag is read as a string in write, but it is a true_or_false"

  @ITY-013
  Scenario: A field of an item with no type is the item's, even when a later step produces a key of its name
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then pick the ticket to escalate."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket.value}" {
          Read ticket.value
          Produce reply: string "The reply."
          Continue
        }

        Next_Step pick
      }

      Task_Agent pick "Pick the ticket to escalate." {
        Read tickets, replies
        Produce ticket: string "The ticket to escalate."
        Next_Step end
      }

      End "The ticket to escalate." {
        Read ticket
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 4 steps"

@ITY-014
  Scenario: After the loop the name is the later key: a field of it is unknown_field
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then pick the ticket to escalate."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket.value}" {
          Read ticket.value
          Produce reply: string "The reply."
          Continue
        }

        Next_Step pick
      }

      Task_Agent pick "Pick the ticket to escalate." {
        Read tickets, replies
        Produce ticket: string "The ticket to escalate."
        Next_Step end
      }

      End "The ticket to escalate." {
        Read ticket.value
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:25: error unknown_field: ticket is a string and has no field value"

  @ITY-015
  Scenario: The item of a loop over another item has no type, even when a list collected elsewhere has that name
    Given a procedure folder "shadow" with procedure.aip:
      """
      Procedure shadow "Judge groups of moods."

      Start "Input." {
        groups: list "Groups of moods."
        batches: list "Batches."
        Next_Step outer
      }

      For outer Over groups As x, At_Most 3, Collect notes Into all_notes {
        For inner Over x As one, At_Most 3, Collect note Into notes {
          Route by_mood "By mood." {
            Read one
            angry -> write
            calm -> write
          }
          Task_Agent write "Write." {
            Read one
            Produce note: string "Note."
            Continue
          }
          Continue
        }
        Next_Step later
      }

      For later Over batches As batch, At_Most 3, Collect mood Into x {
        Task_Agent feel "Feel {batch}." {
          Read batch
          Produce mood: choice [angry, calm] "Mood."
          Continue
        }
        Next_Step end
      }

      End "Out." {
        Read all_notes, x
      }
      """
    When I run "aipr validate shadow"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error condition_on_plain_value: one is not an answer and a Route cannot branch on it"
