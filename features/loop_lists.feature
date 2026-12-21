Feature: What a loop header may name: the list of an Over, the answer of an Until, the key of a Collect
  A loop's header reads one thing: `Over <list>` or `Until <condition>` (AIP 0.9
  spec, section 2.6, "The forms"). The list of an Over is any list the run holds
  when it reaches the loop: a key a step or Start declares as a list (`array` is
  the alias of `list`, section 6, "Types"), the list a For collected (`Collect
  <key> Into <list>`: "gathers one key from every pass", section 2.6), or the item
  of a loop around it, which a pass may read like any key (section 2.6: a pass
  "may read the item"; loops nest). An item belongs to the body of its loop: the
  loop's own header, and any loop outside that body, cannot name it, and nothing
  else produces it (section 2.2, unknown_key: "a key no step produces is ...
  looped over"). An Until holds a condition on one answer (section 2.1,
  "Conditions"; section 2.2, condition_on_plain_value: "an Until ... is on
  something that is not an answer"): a collected list and a loop's item are not
  answers. A For keeps one key of each pass with `Collect <key> Into <list>`: "a
  For collects only what every pass produces" (section 2.2, "Loops"). A For
  nested in the body produces its Into list in the pass, and what its own passes
  wrote is gone when it exits (section 2.3).

  @LLS-001
  Scenario: A For Over the Into list of an earlier For validates
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then shout every reply."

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

      For loud Over replies As sent, At_Most 5, Collect shout Into shouts {
        Task_Agent shout "Write this reply in capitals: {sent}" {
          Read sent
          Produce shout: string "The reply in capitals."
          Continue
        }

        Next_Step end
      }

      End "The shouts." {
        Read shouts
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 4 steps"
    And the output does not contain "unknown_key"

  @LLS-002
  Scenario: A Loop Over the Into list of an earlier For validates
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

      Loop fold Over replies As sent, At_Most 5 {
        Task_Agent add "Add this reply to the summary: {sent}" {
          Read summary, sent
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

  @LLS-003
  Scenario: A For Over the item of the For around it validates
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
    Then the exit code is 0
    And the output contains "ok queues: 3 steps"
    And the output does not contain "unknown_key"

  @LLS-004
  Scenario: A Loop Over the item of a loop two bodies up validates
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Fold every ticket of every queue into one summary, twice over."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        summary: string "The summary to start from."
        Next_Step every
      }

      Loop every Over queues As queue, At_Most 3 {
        Loop twice 2 Times {
          Loop each Over queue As ticket, At_Most 5 {
            Task_Agent add "Add this ticket to the summary: {ticket}" {
              Read summary, ticket
              Produce summary: string "The summary so far."
              Continue
            }

            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    When I run "aipr validate queues"
    Then the exit code is 0
    And the output contains "ok queues: 3 steps"

  @LLS-005
  Scenario: A For Over a key declared array, the alias of list, validates
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Split the inbox and reply to every ticket."

      Start "Input." {
        inbox: string "The inbox, as text."
        Next_Step split
      }

      Task_Agent split "Split the inbox into tickets." {
        Read inbox
        Produce tickets: array "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 4 steps"
    And the output does not contain "type_mismatch"

  @LLS-006
  Scenario: A For Over its own item is unknown_key: the item exists inside the body only
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over ticket As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unknown_key: ticket is the list of For each but nothing produces it"

  @LLS-007
  Scenario: A For Over the item of a loop that is not around it is unknown_key
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3 {
        Task_Agent count "Count the tickets of this queue: {queue}" {
          Read queue
          Produce size: integer "How many tickets."
          Continue
        }

        Next_Step each
      }

      For each Over queue As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate queues"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error unknown_key: queue is the list of For each but nothing produces it"
    And the output does not contain "unavailable_key"

  @LLS-008
  Scenario: An Until on the Into list of a For is condition_on_plain_value: a list is not an answer
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then review."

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

        Next_Step review
      }

      Loop review Until replies, At_Most 2 {
        Task_Agent check "Check these replies: {replies}" {
          Read replies
          Produce passed: true_or_false "Whether every ticket was answered."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error condition_on_plain_value: replies is the Until of Loop review but it is a plain value"
    And the output does not contain "unknown_key"

  @LLS-009
  Scenario: An Until on the item of the loop around it is condition_on_plain_value: an item has no declared type
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Review every ticket until it is fine."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5 {
        Loop review Until ticket, At_Most 2 {
          Task_Agent check "Check this ticket: {ticket}" {
            Read ticket
            Produce passed: true_or_false "Whether the ticket is fine."
            Continue
          }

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
    And the output contains the line "procedure.aip:9: error condition_on_plain_value: ticket is the Until of Loop review but it is a plain value"
    And the output does not contain "unknown_key"

  @LLS-010
  Scenario: An Until on a question through a list of collected decisions is condition_on_plain_value: an Until is on one answer
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Judge every ticket, then review."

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

        Next_Step review
      }

      Loop review Until verdicts.ready, At_Most 2 {
        Task_Agent check "Check the tickets: {tickets}" {
          Read tickets
          Produce passed: true_or_false "Whether every ticket was answered."
          Continue
        }

        Next_Step end
      }

      End "The verdicts." {
        Read verdicts
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error condition_on_plain_value: verdicts.ready is the Until of Loop review but it is a plain value"
    And the output does not contain "unknown_key"

  @LLS-011
  Scenario: A For collects the Into list of a For nested in its body: the nested For produces it in every pass
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3, Collect replies Into answered {
        For each Over queue As ticket, At_Most 5, Collect reply Into replies {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The replies, queue by queue." {
        Read answered
      }
      """
    When I run "aipr validate queues"
    Then the exit code is 0
    And the output contains "ok queues: 3 steps"
    And the output does not contain "unknown_key"

  @LLS-012
  Scenario: A Collect of a key only a pass of a For nested in the body produces is unavailable_key: that pass kept nothing
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "Input." {
        queues: list "The queues."
        tickets: list "The tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3, Collect reply Into answered {
        For each Over tickets As ticket, At_Most 5 {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The replies, queue by queue." {
        Read answered
      }
      """
    When I run "aipr validate queues"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unavailable_key: reply is collected by For every but not every pass produces it"
    And the output does not contain "unknown_key"

  @LLS-013
  Scenario: A Collect of the Into list of a nested For that only one arm of a Route runs is unavailable_key
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        answer: true_or_false "Whether to answer the tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3, Collect replies Into answered {
        Route by_answer "Answer only when asked." {
          Read answer
          true -> each
          false -> Continue
        }

        For each Over queue As ticket, At_Most 5, Collect reply Into replies {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The replies, queue by queue." {
        Read answered
      }
      """
    When I run "aipr validate queues"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unavailable_key: replies is collected by For every but not every pass produces it"
    And the output does not contain "unknown_key"

  @LLS-014
  Scenario: A Collect of a key a step of a Loop nested in the body produces validates: a Loop keeps what its last pass wrote
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Reply to every ticket of every queue."

      Start "Input." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3, Collect reply Into answered {
        Loop twice 2 Times {
          Task_Agent draft "Reply to the first ticket of this queue: {queue}" {
            Read queue
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The replies, queue by queue." {
        Read answered
      }
      """
    When I run "aipr validate queues"
    Then the exit code is 0
    And the output contains "ok queues: 3 steps"

  @LLS-015
  Scenario: A Read of a question through a list of collected decisions is unknown_field: a list has no fields
    Given a procedure folder "policies" with procedure.aip:
      """
      Procedure policies "Check the work against each policy, then report on the verdicts."

      Start "Input." {
        work: string "The work to check."
        policies: list "The policies, one string each."
        Next_Step review
      }

      For review Over policies As policy, At_Most 5, Collect verdict Into verdicts {
        Decide check "Does the work follow this one policy?" {
          Read work
          Answer_Questions {
            follows: true_or_false "Does the work follow this policy? {policy}"
            fit: choice [good, poor] "How well does the work fit this policy? {policy}"
          }
          Produce verdict
          Continue
        }

        Next_Step report
      }

      Task_Agent report "Write a report on these verdicts: {verdicts}" {
        Read verdicts.follows
        Produce text: string "The report."
        Next_Step end
      }

      End "The report." {
        Read text
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:24: error unknown_field: verdicts is a list and has no field follows"

  @LLS-016
  Scenario: A prompt that names a question through a list of collected decisions is unknown_field: a list has no fields
    Given a procedure folder "policies" with procedure.aip:
      """
      Procedure policies "Check the work against each policy, then report on the verdicts."

      Start "Input." {
        work: string "The work to check."
        policies: list "The policies, one string each."
        Next_Step review
      }

      For review Over policies As policy, At_Most 5, Collect verdict Into verdicts {
        Decide check "Does the work follow this one policy?" {
          Read work
          Answer_Questions {
            follows: true_or_false "Does the work follow this policy? {policy}"
            fit: choice [good, poor] "How well does the work fit this policy? {policy}"
          }
          Produce verdict
          Continue
        }

        Next_Step report
      }

      Task_Agent report "Write a report on these verdicts: {verdicts.follows}" {
        Read verdicts
        Produce text: string "The report."
        Next_Step end
      }

      End "The report." {
        Read text
      }
      """
    When I run "aipr validate policies"
    Then the exit code is 1
    And the output contains the line "procedure.aip:23: error unknown_field: verdicts is a list and has no field follows"

  @LLS-017
  Scenario: A Read of the value through a list of collected answers is unknown_field: a list has no fields
    Given a procedure folder "claims" with procedure.aip:
      """
      Procedure claims "Rate each claim of a draft, then report on the ratings."

      Start "Input." {
        claims: list "The claims in the draft."
        Next_Step each
      }

      For each Over claims As claim, At_Most 3, Collect rating Into ratings {
        Task_Agent rate "How well supported is this claim? {claim}" {
          Read claim
          Produce rating: choice [strong, weak] "How well supported the claim is."
          Continue
        }

        Next_Step report
      }

      Task_Agent report "Write a report on these ratings: {ratings}" {
        Read ratings.value
        Produce text: string "The report."
        Next_Step end
      }

      End "The report." {
        Read text
      }
      """
    When I run "aipr validate claims"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error unknown_field: ratings is a list and has no field value"
