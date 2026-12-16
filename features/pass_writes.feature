Feature: What a pass of a For wrote is gone when the For exits: a later step may produce that key, and a later item may take its name
  "What a pass writes is the pass's and is gone when the loop exits, unless
  Collect <key> Into <list> keeps it" (AIP 0.9 spec, section 2.6, "For:
  independent passes"); "In a For, whose passes are independent, keys the body
  writes are per-pass and are gone after the loop" (section 2.3, "Nothing to
  declare"). The rule of section 2.3, one producer per path, is a rule about the
  state: an accidental overwrite is the mistake it catches, and with it "the
  end-state value of a key has exactly one producer per run" (section 2.3,
  "Why"). By its letter the rule counts writes, "a key is written at most once"
  along a path, and excepts only a writer inside a loop body; it does not say
  whether a write that is gone still counts as the first of two. aipr reads the
  rule as it reads the state (docs/interpretations.md):
  a key only a pass of a finished For wrote is not in the state, so the step
  after the For that produces it is its one producer, not the duplicate_producer
  of section 2.2, "a second producer of a key on one path outside a loop". A
  Loop is not a For: "when the loop exits the key is bound once, to the last
  pass's value" (section 2.3, "Loop bodies"), so a step after a Loop that
  produces a key its body wrote is a second producer.
  The same holds for the name of an item, "a For item or Collect list named like
  an existing key" (section 2.2): what a step of a pass of a For writes after
  the item's loop, or a For of that pass collects, lives as long as that pass.
  It is not there when the next pass reaches the item's loop, nor when a later
  pass of a Loop around that For does. In a fold, whose passes build on each
  other, it is.

  @PWR-001
  Scenario: A step after a For may produce a key only a pass of that For wrote, also the key the For collected
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then write one reply to the whole queue."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step overall
      }

      Task_Agent overall "Write one reply to the whole queue from these replies: {replies}" {
        Read replies
        Produce reply: string "The reply to the whole queue."
        Next_Step end
      }

      End "Every reply and the reply to the whole queue." {
        Read replies, reply
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 4 steps"

  @PWR-002
  Scenario: A step of a For pass may produce a key only a pass of a For nested before it wrote
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue, then write one reply per queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3, Collect reply Into queue_replies {
        For each Over queue As ticket, At_Most 5, Collect reply Into replies {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Next_Step overall
        }

        Task_Agent overall "Write one reply to the whole queue from these replies: {replies}" {
          Read replies
          Produce reply: string "The reply to the whole queue."
          Continue
        }

        Next_Step end
      }

      End "The reply to each queue." {
        Read queue_replies
      }
      """
    When I run "aipr validate queues"
    Then the exit code is 0
    And the output contains "ok queues: 4 steps"

  @PWR-003
  Scenario: In a Loop around the For the step after it may produce that key too: the next pass of the For's body rewrites a key from before the For
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Reply to every ticket and to the whole queue, twice over."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Next_Step overall
        }

        Task_Agent overall "Write one reply to the whole queue from these replies: {replies}" {
          Read replies
          Produce reply: string "The reply to the whole queue."
          Continue
        }

        Next_Step end
      }

      End "The reply to the whole queue." {
        Read reply
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 0
    And the output contains "ok rounds: 4 steps"

  @PWR-004
  Scenario: A Loop is not a For: a step of a For pass that produces a key the body of a Loop nested before it wrote is duplicate_producer
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket twice, then once more."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5 {
        Loop twice 2 Times {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Next_Step redo
        }

        Task_Agent redo "Reply to this ticket once more: {ticket}" {
          Read ticket
          Produce reply: string "The last reply."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error duplicate_producer: reply is produced in redo and already in draft"

  @PWR-005
  Scenario: The key a step after a For produces is that step's: the result carries it beside the collected list
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then write one reply to the whole queue."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step overall
      }

      Task_Agent overall "Write one reply to the whole queue from these replies: {replies}" {
        Read replies
        Produce reply: string "The reply to the whole queue."
        Next_Step end
      }

      End "Every reply and the reply to the whole queue." {
        Read replies, reply
      }
      """
    And a test agent that answers step "draft" first with:
      """
      {"reply": "reply one"}
      """
    And then with:
      """
      {"reply": "reply two"}
      """
    And a test agent that answers step "overall" with:
      """
      {"reply": "one reply to all"}
      """
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["ticket one", "ticket two"]}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "overall" contains:
      """
      Write one reply to the whole queue from these replies: ["reply one", "reply two"]
      """
    And its "result" is:
      """
      {"replies": ["reply one", "reply two"], "reply": "one reply to all"}
      """

  @PWR-006
  Scenario: A key written after the item's loop in a pass of a For is gone when a later pass of the Loop around that For reaches the loop: the item may be named like it
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Reply to every ticket of every queue and pick one ticket per queue, twice over."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        For every Over queues As queue, At_Most 3 {
          For each Over queue As ticket, At_Most 5, Collect reply Into replies {
            Task_Agent draft "Reply to this ticket: {ticket}" {
              Read ticket
              Produce reply: string "The reply."
              Continue
            }

            Next_Step pick
          }

          Task_Agent pick "Pick the ticket to escalate." {
            Read queue, replies
            Produce ticket: string "The ticket to escalate."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The queues." {
        Read queues
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 0
    And the output contains "ok rounds: 4 steps"

  @PWR-007
  Scenario: A list collected after the item's loop in a pass of a For is gone the same way: the item may be named like it
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Reply to every ticket of every queue and list the tickets to escalate, twice over."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        For every Over queues As queue, At_Most 3 {
          For each Over queue As urgent, At_Most 5, Collect reply Into replies {
            Task_Agent draft "Reply to this ticket: {urgent}" {
              Read urgent
              Produce reply: string "The reply."
              Continue
            }

            Next_Step sift
          }

          For sift Over replies As one, At_Most 5, Collect flag Into urgent {
            Task_Agent weigh "Does this reply call for an escalation? {one}" {
              Read one
              Produce flag: string "Escalate, or leave."
              Continue
            }

            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The queues." {
        Read queues
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 0
    And the output contains "ok rounds: 4 steps"

  @PWR-008
  Scenario: A key written after the item's loop in a pass of a fold is there on the fold's next pass: an item named like it is duplicate_producer
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Reply to every ticket of every queue and pick one ticket per queue, twice over."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        Loop every Over queues As queue, At_Most 3 {
          For each Over queue As ticket, At_Most 5, Collect reply Into replies {
            Task_Agent draft "Reply to this ticket: {ticket}" {
              Read ticket
              Produce reply: string "The reply."
              Continue
            }

            Next_Step pick
          }

          Task_Agent pick "Pick the ticket to escalate." {
            Read queue, replies
            Produce ticket: string "The ticket to escalate."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The queues." {
        Read queues
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error duplicate_producer: ticket is produced in pick and is the item of For each"

  @PWR-009
  Scenario: A step after a For may produce a key the body of a Loop inside that For's pass wrote: the pass took it along
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket twice, then write one reply to the whole queue."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5 {
        Loop twice 2 Times {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step overall
      }

      Task_Agent overall "Write one reply to the whole queue: {tickets}" {
        Read tickets
        Produce reply: string "The reply to the whole queue."
        Next_Step end
      }

      End "The reply to the whole queue." {
        Read reply
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 4 steps"

  @PWR-010
  Scenario: Inside one pass of the For a Loop around the item's loop and the later step goes round with the key: an item named like it is duplicate_producer
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "For every queue, twice over: reply to every ticket and pick one ticket."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3 {
        Loop rounds 2 Times {
          For each Over queue As ticket, At_Most 5, Collect reply Into replies {
            Task_Agent draft "Reply to this ticket: {ticket}" {
              Read ticket
              Produce reply: string "The reply."
              Continue
            }

            Next_Step pick
          }

          Task_Agent pick "Pick the ticket to escalate." {
            Read queue, replies
            Produce ticket: string "The ticket to escalate."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The queues." {
        Read queues
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error duplicate_producer: ticket is produced in pick and is the item of For each"
