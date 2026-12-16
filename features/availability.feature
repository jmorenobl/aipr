Feature: A key that some step produces, read where no path has produced it, is unavailable_key
  Every key a step reads is produced on every path to it, or declared on Start
  (AIP 0.9 spec, section 2.2, "The state contract"). The table of codes names
  two cases: unknown_key, "a key no step produces is read, interpolated, looped
  over or collected", and unavailable_key, "a key is read where some path to the
  step has not produced it". So a key that a step of the file does produce, but
  later or on another branch, is unavailable_key wherever it is read too early:
  in a Read, in the prompt of a Task_Agent or in a question (section 2.1,
  "Questions composed from data": an interpolated key counts as a read).
  unknown_key stays for a key nothing in the file produces.

  @AVL-001
  Scenario: A Read of a key only a later step produces is unavailable_key
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello." {
        Read name, farewell
        Produce greeting: string "The greeting."
        Next_Step bye
      }

      Task_Agent bye "Say goodbye." {
        Read name
        Produce farewell: string "The farewell."
        Next_Step end
      }

      End "The greeting." {
        Read greeting, farewell
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unavailable_key: farewell is read in hello but not every path to it produces it"
    And the output does not contain "unknown_key"

  @AVL-002
  Scenario: A prompt that interpolates a key only a later step produces is unavailable_key
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}, and remember: {farewell}" {
        Read name
        Produce greeting: string "The greeting."
        Next_Step bye
      }

      Task_Agent bye "Say goodbye to {name}." {
        Read name
        Produce farewell: string "The farewell."
        Next_Step end
      }

      End "The greeting." {
        Read greeting, farewell
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unavailable_key: farewell is read in hello but not every path to it produces it"
    And the output does not contain "unknown_key"

  @AVL-003
  Scenario: A question that interpolates a key only a later step produces is unavailable_key
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Check a text against a policy."

      Start "Input." {
        text: string "The text."
        Next_Step check
      }

      Decide check "Check the text." {
        Read text
        Answer_Questions {
          follows: true_or_false "Does the text follow this policy? {policy}"
        }
        Produce verdict
        Next_Step fetch
      }

      Task_Agent fetch "Write the policy down." {
        Read text
        Produce policy: string "The policy."
        Next_Step end
      }

      End "The verdict." {
        Read verdict
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error unavailable_key: policy is read in check but not every path to it produces it"
    And the output does not contain "unknown_key"

  @AVL-004
  Scenario: A key produced only on the other arm of a Route is unavailable_key
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate or answer."

      Start "Input." {
        message: string "The message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route by_tone "Escalate or answer." {
        Read tone
        angry -> escalate
        calm -> reply
      }

      Task_Agent escalate "Open a ticket for {message}." {
        Read message
        Produce ticket: string "The ticket."
        Next_Step end
      }

      Task_Agent reply "Answer {message}." {
        Read message, ticket
        Produce answer: string "The answer."
        Next_Step end
      }

      End "What was done." {
        Read ticket, answer
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:27: error unavailable_key: ticket is read in reply but not every path to it produces it"
    And the output does not contain "unknown_key"

  @AVL-005
  Scenario: A Route on an answer only a later step produces is unavailable_key
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate or answer."

      Start "Input." {
        message: string "The message."
        Next_Step by_tone
      }

      Route by_tone "Escalate or answer." {
        Read tone
        angry -> classify
        calm -> classify
      }

      Task_Agent classify "Classify the tone of {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unavailable_key: tone is read in by_tone but not every path to it produces it"
    And the output does not contain "unknown_key"

  @AVL-006
  Scenario: A key nothing in the file produces is still unknown_key
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello." {
        Read name, farewell
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unknown_key: farewell is read in hello before any step produces it"
    And the output does not contain "unavailable_key"

  # What a loop header reads (AIP 0.9 spec, section 2.2, "Loops": "Until watches an
  # answer produced before the loop or by a step in its body"; section 2.6, "The
  # compiler checks that the answer is produced by a step in the body or before the
  # loop"; section 2.3: a For pass leaves only what Collect keeps, and the list is
  # there once the loop has exited). The header of a loop reads like a step: the
  # list of an Over, the answer of an Until. A key some step produces, but not where
  # the loop needs it, is unavailable_key on the line of the loop.

  @AVL-007
  Scenario: An Until on an answer only a step after the loop produces is unavailable_key, on the loop's line
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step review
      }

      Task_Agent review "Say whether the draft is ready." {
        Read draft
        Produce ready: true_or_false "Whether it is ready."
        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unavailable_key: ready is the Until of Loop polish but neither every path to the loop nor a pass of its body produces it"
    And the output does not contain "unknown_key"

  @AVL-008
  Scenario: An Until on an answer that only one arm of a Route produces before the loop, and no step of the body, is unavailable_key
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        reviewed: true_or_false "Whether somebody reviewed it already."
        Next_Step by_reviewed
      }

      Route by_reviewed "A reviewed draft comes with its verdict." {
        Read reviewed
        true -> review
        false -> polish
      }

      Task_Agent review "Say whether the draft is ready." {
        Read draft
        Produce ready: true_or_false "Whether it is ready."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error unavailable_key: ready is the Until of Loop polish but neither every path to the loop nor a pass of its body produces it"

  @AVL-009
  Scenario: An Until on a question of a decision taken only after the loop is unavailable_key, and names the answer as written
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish Until verdict.ready, At_Most 3 {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step judge
      }

      Decide judge "Judge the draft." {
        Read draft
        Answer_Questions {
          ready: true_or_false "Is the draft ready?"
        }
        Produce verdict
        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unavailable_key: verdict.ready is the Until of Loop polish but neither every path to the loop nor a pass of its body produces it"

  @AVL-010
  Scenario: An Until on an answer only a pass of a For inside the body produces is unavailable_key: a For pass leaves nothing behind
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a document until every section reads well."

      Start "Input." {
        sections: list "The sections."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        For each Over sections As section, At_Most 5 {
          Task_Agent check "Say whether this section is ready: {section}" {
            Read section
            Produce ready: true_or_false "Whether it is ready."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The sections." {
        Read sections
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unavailable_key: ready is the Until of Loop polish but neither every path to the loop nor a pass of its body produces it"

  @AVL-011
  Scenario: An Until of a nested loop on an answer the enclosing body produces only after it is unavailable_key, on the nested loop's line
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft in rounds."

      Start "Input." {
        draft: string "The draft."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        Loop polish Until ready, At_Most 3 {
          Task_Agent improve "Improve the draft." {
            Read draft
            Produce draft: string "The improved draft."
            Continue
          }

          Next_Step review
        }

        Task_Agent review "Say whether the draft is ready." {
          Read draft
          Produce ready: true_or_false "Whether it is ready."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unavailable_key: ready is the Until of Loop polish but neither every path to the loop nor a pass of its body produces it"

  @AVL-012
  Scenario: An Until on an answer a step of the body produces validates, even if only some paths produce it before the loop
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        reviewed: true_or_false "Whether somebody reviewed it already."
        Next_Step by_reviewed
      }

      Route by_reviewed "A reviewed draft comes with its verdict." {
        Read reviewed
        true -> review
        false -> polish
      }

      Task_Agent review "Say whether the draft is ready." {
        Read draft
        Produce ready: true_or_false "Whether it is ready."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Next_Step check
        }

        Task_Agent check "Say whether the draft is ready now." {
          Read draft
          Produce ready: true_or_false "Whether it is ready."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 6 steps"

  @AVL-013
  Scenario: An Until on an answer a step of a Loop nested in the body produces validates
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        Loop twice 2 Times {
          Task_Agent improve "Improve the draft and say whether it is ready." {
            Read draft
            Produce draft: string "The improved draft."
            Produce ready: true_or_false "Whether it is ready."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 3 steps"

  @AVL-014
  Scenario: A For Over a list only a step after the loop produces is unavailable_key, on the loop's line
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        inbox: string "The inbox, as text."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step split
      }

      Task_Agent split "Split the inbox into tickets." {
        Read inbox
        Produce tickets: list "The tickets."
        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unavailable_key: tickets is the list of For each but not every path to the loop produces it"
    And the output does not contain "unknown_key"

  @AVL-015
  Scenario: A Loop Over a list that only one arm of a Route produces before the loop is unavailable_key
    Given a procedure folder "digest" with procedure.aip:
      """
      Procedure digest "Fold the notes into a summary."

      Start "Input." {
        text: string "The text."
        split: true_or_false "Whether to split the text into notes."
        Next_Step by_split
      }

      Route by_split "Split only when asked." {
        Read split
        true -> cut
        false -> fold
      }

      Task_Agent cut "Cut the text into notes." {
        Read text
        Produce notes: list "The notes."
        Next_Step fold
      }

      Loop fold Over notes As note, At_Most 5 {
        Task_Agent add "Add this note to the summary: {note}" {
          Read text, note
          Produce text: string "The summary so far."
          Continue
        }

        Next_Step end
      }

      End "The summary." {
        Read text
      }
      """
    When I run "aipr validate digest"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error unavailable_key: notes is the list of Loop fold but not every path to the loop produces it"

  @AVL-016
  Scenario: A Loop Over a list only a step of its own body produces is unavailable_key: the list is read before the first pass
    Given a procedure folder "digest" with procedure.aip:
      """
      Procedure digest "Fold the notes into a summary."

      Start "Input." {
        text: string "The text."
        Next_Step fold
      }

      Loop fold Over notes As note, At_Most 5 {
        Task_Agent add "Add this note to the summary and list the notes left: {note}" {
          Read text, note
          Produce text: string "The summary so far."
          Produce notes: list "The notes left."
          Continue
        }

        Next_Step end
      }

      End "The summary." {
        Read text
      }
      """
    When I run "aipr validate digest"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unavailable_key: notes is the list of Loop fold but not every path to the loop produces it"

  @AVL-017
  Scenario: A For Over a list only a pass of an earlier For produces is unavailable_key: the pass's keys are gone when that loop exits
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to the follow-ups of every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5 {
        Task_Agent expand "List the follow-ups of this ticket: {ticket}" {
          Read ticket
          Produce followups: list "The follow-ups."
          Continue
        }

        Next_Step again
      }

      For again Over followups As followup, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this follow-up: {followup}" {
          Read followup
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
    And the output contains the line "procedure.aip:18: error unavailable_key: followups is the list of For again but not every path to the loop produces it"

  @AVL-018
  Scenario: A For Over the Into list of a For that runs later is unavailable_key, not unknown_key
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Shout the replies, then write them."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step loud
      }

      For loud Over replies As reply, At_Most 5, Collect shout Into shouts {
        Task_Agent shout "Write this reply in capitals: {reply}" {
          Read reply
          Produce shout: string "The reply in capitals."
          Continue
        }

        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect answer Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce answer: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The shouts." {
        Read shouts
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unavailable_key: replies is the list of For loud but not every path to the loop produces it"
    And the output does not contain "unknown_key"

  @AVL-019
  Scenario: A For Over its own Into list is unavailable_key: the list exists once the loop has exited
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every reply."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over replies As ticket, At_Most 5, Collect reply Into replies {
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
    And the output contains the line "procedure.aip:8: error unavailable_key: replies is the list of For each but not every path to the loop produces it"
    And the output does not contain "unknown_key"

  @AVL-020
  Scenario: A For Over the Into list of a For that only one arm of a Route runs is unavailable_key
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, if asked, and shout the replies."

      Start "Input." {
        tickets: list "The tickets."
        answer: true_or_false "Whether to answer the tickets."
        Next_Step by_answer
      }

      Route by_answer "Answer only when asked." {
        Read answer
        true -> each
        false -> loud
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
    Then the exit code is 1
    And the output contains the line "procedure.aip:25: error unavailable_key: replies is the list of For loud but not every path to the loop produces it"

  @AVL-021
  Scenario: A For Over the Into list of a For nested in another For is unavailable_key after the outer For: its pass kept nothing
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket of every queue, and shout the replies."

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
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error unavailable_key: replies is the list of For loud but not every path to the loop produces it"

  @AVL-022
  Scenario: A list a Loop before the loop wrote, or the enclosing body before the nested loop, is available to an Over
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Split the inbox twice over, then reply to every ticket, in rounds."

      Start "Input." {
        inbox: string "The inbox, as text."
        Next_Step refine
      }

      Loop refine 2 Times {
        Task_Agent split "Split the inbox into tickets." {
          Read inbox
          Produce tickets: list "The tickets."
          Continue
        }

        Next_Step rounds
      }

      Loop rounds 2 Times {
        Task_Agent pick "Pick the tickets that still matter." {
          Read tickets
          Produce urgent: list "The urgent tickets."
          Next_Step each
        }

        For each Over urgent As ticket, At_Most 5, Collect reply Into replies {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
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
    Then the exit code is 0
    And the output contains "ok batch: 5 steps"

  @AVL-023
  Scenario: A list a For collected is available to the steps of the loops that run after it
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, review the replies until they pass, then file each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step review
      }

      Loop review Until passed, At_Most 2 {
        Task_Agent check "Check these replies: {replies}" {
          Read replies
          Produce passed: true_or_false "Whether every ticket was answered."
          Continue
        }

        Next_Step file
      }

      For file Over tickets As ticket, At_Most 3 {
        Task_Agent store "File this ticket with the replies sent: {ticket}" {
          Read ticket, replies
          Produce filed: string "Where it was filed."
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
    And the output contains "ok batch: 5 steps"
