Feature: The item of a loop is named like no key the run may hold at the loop, nor like one its body writes
  `For <name> Over <list> As <item>` gives every pass its item under that name
  (AIP 0.9 spec, section 2.6, "The forms"). The name must be free: "a For item
  or Collect list named like an existing key" is duplicate_producer (section 2.2,
  the table of codes; section 2.3, "one producer per path"). A key exists at the
  loop when a step that can run before it wrote it and the write is still there.
  What a pass of a For wrote "is the pass's and is gone when the loop exits"
  (section 2.6, "For: independent passes"), so a key only a pass of an earlier
  For wrote does not exist at a later loop, and `Collect reply Into replies`
  followed by `For ... Over replies As reply` is the natural way to name the
  item. A pass of a For sees nothing from another pass, so a key a later step
  of that pass writes is not there when the next pass reaches the loop; in a
  Loop, whose passes build on each other, it is. The item itself is gone when
  its loop exits, so a later step may produce a key of that name. Inside the
  body the item is the loop's: no step of the body, at any depth, produces it,
  and no For nested in the body collects into it. The message names the loop by
  the word that opened it, For or Loop.

  @LIT-001
  Scenario: The item of a For over a collected list may be named like the key that was collected
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then write every reply in capitals."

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

        Next_Step loud
      }

      For loud Over replies As reply, At_Most 5, Collect shout Into shouts {
        Task_Agent shout "Write this reply in capitals: {reply}" {
          Read reply
          Produce shout: string "The reply in capitals."
          Continue
        }

        Next_Step end
      }

      End "The replies in capitals." {
        Read shouts
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 4 steps"

  @LIT-002
  Scenario: The item of a fold over a collected list may be named like the key that was collected
    Given a procedure folder "digest" with procedure.aip:
      """
      Procedure digest "Reply to every ticket, then fold the replies into one summary."

      Start "Input." {
        tickets: list "The tickets."
        summary: string "The summary to start from."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step fold
      }

      Loop fold Over replies As reply, At_Most 5 {
        Task_Agent add "Add this reply to the summary: {reply}" {
          Read summary, reply
          Produce summary: string "The summary so far."
          Continue
        }

        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate digest"
    Then the exit code is 0
    And the output contains "ok digest: 4 steps"

  @LIT-003
  Scenario: A For whose item is named like the key an earlier For collected runs one pass per collected value
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then write every reply in capitals."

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

        Next_Step loud
      }

      For loud Over replies As reply, At_Most 5, Collect shout Into shouts {
        Task_Agent shout "Write this reply in capitals: {reply}" {
          Read reply
          Produce shout: string "The reply in capitals."
          Continue
        }

        Next_Step end
      }

      End "The replies in capitals." {
        Read shouts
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
    And a test agent that answers step "shout" first with:
      """
      {"shout": "REPLY ONE"}
      """
    And then with:
      """
      {"shout": "REPLY TWO"}
      """
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["ticket one", "ticket two"]}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "shout"
    And prompt 1 the test agent received for step "shout" contains:
      """
      Write this reply in capitals: reply one
      """
    And prompt 2 the test agent received for step "shout" contains:
      """
      Write this reply in capitals: reply two
      """
    And its "result" is:
      """
      {"shouts": ["REPLY ONE", "REPLY TWO"]}
      """

  @LIT-004
  Scenario: A step after the loop may produce a key named like the item: the item is gone when the loop exits
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then pick the ticket to escalate."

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

  @LIT-005
  Scenario: An item named like a key an earlier Loop left in the state is duplicate_producer, and the message says For for a For
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Polish a reply, then send it to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        topic: string "What the reply is about."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent draft "Write or improve the reply." {
          Read topic
          Produce reply: string "The reply."
          Continue
        }

        Next_Step each
      }

      For each Over tickets As reply, At_Most 5 {
        Task_Agent send "Send the reply to this ticket: {reply}" {
          Read reply
          Produce sent: string "What was sent."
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
    And the output contains the line "procedure.aip:19: error duplicate_producer: reply is produced in draft and is the item of For each"

  @LIT-006
  Scenario: A key written after the loop, in a Loop around it, is there on the next pass: an item named like it is duplicate_producer
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Reply to every ticket, twice over."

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

          Next_Step pick
        }

        Task_Agent pick "Pick the ticket to escalate." {
          Read tickets, replies
          Produce ticket: string "The ticket to escalate."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate rounds"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error duplicate_producer: ticket is produced in pick and is the item of For each"

  @LIT-010
  Scenario: A key written after the loop, in a For around it, is gone on the next pass: the item may be named like it
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue, and pick one ticket per queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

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

        Next_Step end
      }

      End "The queues." {
        Read queues
      }
      """
    When I run "aipr validate queues"
    Then the exit code is 0
    And the output contains "ok queues: 4 steps"

  @LIT-007
  Scenario: An item named like the list an earlier For collected is duplicate_producer
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then go over the tickets again."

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

        Next_Step again
      }

      For again Over tickets As replies, At_Most 5 {
        Task_Agent check "Check this ticket: {replies}" {
          Read replies
          Produce checked: string "What the check found."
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
    And the output contains the line "procedure.aip:18: error duplicate_producer: replies is the Into list of For each and is the item of For again"

  @LIT-008
  Scenario: An item named like the item of the loop around it is duplicate_producer
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      For every Over queues As ticket, At_Most 3 {
        For each Over ticket As ticket, At_Most 5 {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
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
    When I run "aipr validate queues"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error duplicate_producer: ticket is the item of For every and is the item of For each"

  @LIT-009
  Scenario: A step of a For nested in the body that produces the item is duplicate_producer on its Produce, and the message says For
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3 {
        For each Over queue As ticket, At_Most 5 {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce queue: string "The reply."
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
    When I run "aipr validate queues"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error duplicate_producer: queue is produced in draft and is the item of For every"

  @LIT-011
  Scenario: A For nested in the body that collects into the name of the item is duplicate_producer on the nested header
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3 {
        For each Over queue As ticket, At_Most 5, Collect reply Into queue {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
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
    When I run "aipr validate queues"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error duplicate_producer: queue is the Into list of For each and is the item of For every"
