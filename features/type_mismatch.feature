Feature: Every declaration of a key agrees on its type
  "every declaration of a key agrees on its type" (AIP 0.9 spec, section 2.2,
  "The state contract"; section 2.1, "Read": "without a type it inherits the
  producer's, and every declaration of a key must agree on its type"), and the
  error is type_mismatch: "two declarations of a key disagree, two paths bring
  different types, or Over names something other than a list" (section 2.2, the
  table). The state is "a set of named, typed keys" (section 2.3), and the
  bundle holds "the state's data, one node per key ... with their types, and the
  labels of a choice or score" (section 3), so in aipr a
  name has one type in a file: every input of Start and every Produce that
  declares it says the same type, wherever they stand, also on two arms of a
  Route, in a loop body that rewrites the key, and in the passes of two loops.
  The type is the word, with the aliases folded (section 6, "Types": number for
  float, array for list), and for a choice or a score its labels, since the
  labels are the values the key can take and a Route after the two declarations
  must name every one: the levels of a score in the order written (section 2.4:
  "the levels counted from 0 in the order the question lists them"), the labels
  of a choice in any order, since the spec gives their order no meaning. The key of a Decide is a decision
  and the key of an Aggregate an aggregation; each question is declared by its
  Decide as <key>.<question>. The later declaration in the file is reported, and
  its message names both. A typed Read is a declaration of a key something else
  produces: it must say the type of what it reads, be it a key, a decision or one of its answers,
  the value of an answer, a collected list or the count of a loop, and it lists
  no labels. A second producer on one path is duplicate_producer, "without the
  type_mismatch that would follow" (section 2.2, "One mistake, one error").

  # A typed Read says the type of what it reads (section 2.1, "Read").
  @TYM-001
  Scenario: A Read that gives a key another type than its producer is type_mismatch
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name: integer "The name the greeting is for."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error type_mismatch: name is read as an integer in hello, but it is a string"

  @TYM-002
  Scenario: End is no exception: a Read of End that gives a key another type is type_mismatch
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting: integer "The greeting."
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error type_mismatch: greeting is read as an integer in end, but it is a string"

  @TYM-003
  Scenario: A decision read as a string is type_mismatch: the key of a Decide is a decision
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Judge every ticket and report."

      Start "Input." {
        tickets: list "The tickets."
        budget: float "The hours left."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step judge
      }

      Decide judge "Judge the replies." {
        Read replies
        Answer_Questions {
          polite: true_or_false "Is every reply polite?"
          tone: choice [warm, cold] "What is the tone of the replies?"
        }
        Produce verdict
        Next_Step report
      }

      Task_Agent report "Write a report of the replies." {
        Read verdict: string
        Produce summary: string "The report."
        Next_Step end
      }

      End "The report." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:30: error type_mismatch: verdict is read as a string in report, but it is a decision"

  @TYM-004
  Scenario: The answer of a question read as a boolean is type_mismatch: it is the answer, not its value
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Judge every ticket and report."

      Start "Input." {
        tickets: list "The tickets."
        budget: float "The hours left."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step judge
      }

      Decide judge "Judge the replies." {
        Read replies
        Answer_Questions {
          polite: true_or_false "Is every reply polite?"
          tone: choice [warm, cold] "What is the tone of the replies?"
        }
        Produce verdict
        Next_Step report
      }

      Task_Agent report "Write a report of the replies." {
        Read verdict.polite: boolean
        Produce summary: string "The report."
        Next_Step end
      }

      End "The report." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:30: error type_mismatch: verdict.polite is read as a boolean in report, but it is a true_or_false"

  @TYM-005
  Scenario: The value of an answer has the type of a plain value: of a choice, a string
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Judge every ticket and report."

      Start "Input." {
        tickets: list "The tickets."
        budget: float "The hours left."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step judge
      }

      Decide judge "Judge the replies." {
        Read replies
        Answer_Questions {
          polite: true_or_false "Is every reply polite?"
          tone: choice [warm, cold] "What is the tone of the replies?"
        }
        Produce verdict
        Next_Step report
      }

      Task_Agent report "Write a report of the replies." {
        Read verdict: decision, verdict.tone.value: boolean
        Produce summary: string "The report."
        Next_Step end
      }

      End "The report." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:30: error type_mismatch: verdict.tone.value is read as a boolean in report, but it is a string"

  @TYM-006
  Scenario: A collected list read as a string is type_mismatch: an Into list is a list
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Judge every ticket and report."

      Start "Input." {
        tickets: list "The tickets."
        budget: float "The hours left."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step judge
      }

      Decide judge "Judge the replies." {
        Read replies
        Answer_Questions {
          polite: true_or_false "Is every reply polite?"
          tone: choice [warm, cold] "What is the tone of the replies?"
        }
        Produce verdict
        Next_Step report
      }

      Task_Agent report "Write a report of the replies." {
        Read replies: string
        Produce summary: string "The report."
        Next_Step end
      }

      End "The report." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:30: error type_mismatch: replies is read as a string in report, but it is a list"

  @TYM-007
  Scenario: The count of a loop read as a string is type_mismatch: iterations is an integer
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Judge every ticket and report."

      Start "Input." {
        tickets: list "The tickets."
        budget: float "The hours left."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step judge
      }

      Decide judge "Judge the replies." {
        Read replies
        Answer_Questions {
          polite: true_or_false "Is every reply polite?"
          tone: choice [warm, cold] "What is the tone of the replies?"
        }
        Produce verdict
        Next_Step report
      }

      Task_Agent report "Write a report of the replies." {
        Read each.iterations: string
        Produce summary: string "The report."
        Next_Step end
      }

      End "The report." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:30: error type_mismatch: each.iterations is read as a string in report, but it is an integer"

  @TYM-008
  Scenario: A typed Read agrees with what it reads: aliases fold, each kind of key has its type, and the item of a list nothing collected takes any
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Judge every ticket and report."

      Start "Input." {
        tickets: list "The tickets."
        budget: float "The hours left."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket: string "The ticket."
          Produce reply: string "The reply."
          Continue
        }

        Next_Step judge
      }

      Decide judge "Judge the replies." {
        Read replies
        Answer_Questions {
          polite: true_or_false "Is every reply polite?"
          tone: choice [warm, cold] "What is the tone of the replies?"
        }
        Produce verdict
        Next_Step report
      }

      Task_Agent report "Write a report of the replies." {
        Read budget: number "The hours left.", replies: array, verdict: decision,
             verdict.polite: true_or_false, verdict.tone.value: string,
             verdict.tone.confidence: float, each.iterations: integer
        Produce summary: string "The report."
        Next_Step end
      }

      End "The report." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 0
    And the output contains "ok review: 5 steps"

  # Every declaration of a name agrees (section 2.2, "The state contract" and the row type_mismatch).
  @TYM-009
  Scenario: Two arms of a Route that produce one key with two types are type_mismatch on the later one
    Given a procedure folder "answer" with procedure.aip:
      """
      Procedure answer "Answer a message according to its tone."

      Start "Input." {
        message: string "The customer's message."
        tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        angry -> soothe
        calm  -> reply
      }

      Task_Agent soothe "Write a soothing reply to: {message}" {
        Read message
        Produce answer: string "The answer."
        Next_Step end
      }

      Task_Agent reply "Write a short reply to: {message}" {
        Read message
        Produce answer: integer "The answer."
        Next_Step end
      }

      End "The answer." {
        Read answer
      }
      """
    When I run "aipr validate answer"
    Then the exit code is 1
    And the output contains the line "procedure.aip:23: error type_mismatch: answer is produced as an integer in reply and as a string in soothe"

  @TYM-010
  Scenario: The labels are part of the type of a choice: two lists of labels are type_mismatch, and the Route after them is not judged
    Given a procedure folder "answer" with procedure.aip:
      """
      Procedure answer "Answer a message according to its tone."

      Start "Input." {
        message: string "The customer's message."
        tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        angry -> soothe
        calm  -> reply
      }

      Task_Agent soothe "Write a soothing reply to: {message}" {
        Read message
        Produce mood: choice [good, bad] "The mood of the answer."
        Next_Step by_mood
      }

      Task_Agent reply "Write a short reply to: {message}" {
        Read message
        Produce mood: choice [good, ugly] "The mood of the answer."
        Next_Step by_mood
      }

      Route by_mood "Branch on the mood of the answer." {
        Read mood
        good -> end
        bad  -> end
        ugly -> end
      }

      End "The answer." {
        Read mood
      }
      """
    When I run "aipr validate answer"
    Then the exit code is 1
    And the output contains the line "procedure.aip:23: error type_mismatch: mood is produced as a choice [good, ugly] in reply and as a choice [good, bad] in soothe"
    And the output does not contain "unknown_label"
    And the output does not contain "missing_branch"

  @TYM-011
  Scenario: The same levels in another order are another score
    Given a procedure folder "answer" with procedure.aip:
      """
      Procedure answer "Answer a message according to its tone."

      Start "Input." {
        message: string "The customer's message."
        tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        angry -> soothe
        calm  -> reply
      }

      Task_Agent soothe "Write a soothing reply to: {message}" {
        Read message
        Produce urgency: score [low, medium, high] "How urgent it is."
        Next_Step end
      }

      Task_Agent reply "Write a short reply to: {message}" {
        Read message
        Produce urgency: score [high, medium, low] "How urgent it is."
        Next_Step end
      }

      End "The answer." {
        Read urgency
      }
      """
    When I run "aipr validate answer"
    Then the exit code is 1
    And the output contains the line "procedure.aip:23: error type_mismatch: urgency is produced as a score [high, medium, low] in reply and as a score [low, medium, high] in soothe"

  @TYM-012
  Scenario: The labels of a choice are a set: the same labels in another order are the same choice
    Given a procedure folder "answer" with procedure.aip:
      """
      Procedure answer "Answer a message according to its tone."

      Start "Input." {
        message: string "The customer's message."
        tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        angry -> soothe
        calm  -> reply
      }

      Task_Agent soothe "Write a soothing reply to: {message}" {
        Read message
        Produce mood: choice [good, bad] "The mood of the answer."
        Next_Step end
      }

      Task_Agent reply "Write a short reply to: {message}" {
        Read message
        Produce mood: choice [bad, good] "The mood of the answer."
        Next_Step end
      }

      End "The answer." {
        Read mood
      }
      """
    When I run "aipr validate answer"
    Then the exit code is 0
    And the output contains "ok answer: 5 steps"

  @TYM-013
  Scenario: A key one arm produces as a string and the other as a decision is type_mismatch
    Given a procedure folder "answer" with procedure.aip:
      """
      Procedure answer "Answer a message according to its tone."

      Start "Input." {
        message: string "The customer's message."
        tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        angry -> guess
        calm  -> check
      }

      Task_Agent guess "Say in one word whether this message is polite: {message}" {
        Read message
        Produce verdict: string "The verdict."
        Next_Step end
      }

      Decide check "Check the message." {
        Read message
        Answer_Questions {
          polite: choice [yes, no] "Is the message polite?"
        }
        Produce verdict
        Next_Step end
      }

      End "The verdict." {
        Read verdict
      }
      """
    When I run "aipr validate answer"
    Then the exit code is 1
    And the output contains the line "procedure.aip:26: error type_mismatch: verdict is produced as a decision in check and as a string in guess"

  @TYM-014
  Scenario: A question two Decides ask with two types under one key is type_mismatch on the later question
    Given a procedure folder "answer" with procedure.aip:
      """
      Procedure answer "Answer a message according to its tone."

      Start "Input." {
        message: string "The customer's message."
        tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        angry -> judge
        calm  -> check
      }

      Decide judge "Judge the message." {
        Read message
        Answer_Questions {
          polite: true_or_false "Is the message polite?"
        }
        Produce verdict
        Next_Step end
      }

      Decide check "Check the message." {
        Read message
        Answer_Questions {
          polite: choice [yes, no] "Is the message polite?"
        }
        Produce verdict
        Next_Step end
      }

      End "The verdict." {
        Read verdict
      }
      """
    When I run "aipr validate answer"
    Then the exit code is 1
    And the output contains the line "procedure.aip:27: error type_mismatch: verdict.polite is produced as a choice [yes, no] in check and as a true_or_false in judge"

  @TYM-015
  Scenario: A loop body that rewrites an input declares it again, and with another type it is type_mismatch
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a text twice."

      Start "Input." {
        text: string "The text."
        Next_Step twice
      }

      Loop twice 2 Times {
        Task_Agent improve "Improve this text: {text}" {
          Read text
          Produce text: list "The text, as a list of sentences."
          Continue
        }

        Next_Step end
      }

      End "The text." {
        Read text
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error type_mismatch: text is produced as a list in improve and as a string in start"

  @TYM-016
  Scenario: A list on one arm and a string on the other is type_mismatch on the declaration, not on the Over that reads it
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Answer every part of a message."

      Start "Input." {
        message: string "The customer's message."
        tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        angry -> split
        calm  -> whole
      }

      Task_Agent split "Split this message into its complaints: {message}" {
        Read message
        Produce parts: list "The complaints."
        Next_Step each
      }

      Task_Agent whole "Rewrite this message as one request: {message}" {
        Read message
        Produce parts: string "The request."
        Next_Step each
      }

      For each Over parts As part, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this: {part}" {
          Read part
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
    And the output contains the line "procedure.aip:23: error type_mismatch: parts is produced as a string in whole and as a list in split"
    And the output does not contain "is the list of For each"

  @TYM-017
  Scenario: A name has one type in a file: the passes of two For loops that write it with two types are type_mismatch
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then count the words of every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect result Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce result: string "The reply."
          Continue
        }

        Next_Step again
      }

      For again Over tickets As ticket, At_Most 5, Collect result Into counts {
        Task_Agent count "Count the words of this ticket: {ticket}" {
          Read ticket
          Produce result: integer "The count."
          Continue
        }

        Next_Step end
      }

      End "The replies and the counts." {
        Read replies, counts
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error type_mismatch: result is produced as an integer in count and as a string in draft"

  # What stays as it is.
  @TYM-018
  Scenario: The passes of two For loops may write one name with one type
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket, then count the words of every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect result Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce result: string "The reply."
          Continue
        }

        Next_Step again
      }

      For again Over tickets As ticket, At_Most 5, Collect result Into counts {
        Task_Agent count "Count the words of this ticket: {ticket}" {
          Read ticket
          Produce result: string "The count, in words."
          Continue
        }

        Next_Step end
      }

      End "The replies and the counts." {
        Read replies, counts
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 4 steps"

  @TYM-019
  Scenario: Aliases are one type: float and number, list and array
    Given a procedure folder "answer" with procedure.aip:
      """
      Procedure answer "Answer a message according to its tone."

      Start "Input." {
        message: string "The customer's message."
        tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        angry -> soothe
        calm  -> reply
      }

      Task_Agent soothe "Write a soothing reply to: {message}" {
        Read message
        Produce answer: float "The answer, in hours.", notes: list "What to check."
        Next_Step end
      }

      Task_Agent reply "Write a short reply to: {message}" {
        Read message
        Produce answer: number "The answer, in hours.", notes: array "What to check."
        Next_Step end
      }

      End "The answer." {
        Read answer, notes
      }
      """
    When I run "aipr validate answer"
    Then the exit code is 0
    And the output contains "ok answer: 5 steps"

  @TYM-020
  Scenario: A second producer on one path is duplicate_producer, without the type_mismatch that would follow
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone by name."

      Start "Input." {
        name: string "The name to greet."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce name: integer "How long the name is."
        Next_Step end
      }

      End "The name." {
        Read name
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error duplicate_producer: name is produced in hello and already in start"
    And the output does not contain "type_mismatch"

  # A typed Read against a confidence and an aggregation (section 2.1, "Read").
  @TYM-021
  Scenario: The confidence of an answer read as an integer is type_mismatch: a confidence is a float
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Judge every ticket and report."

      Start "Input." {
        tickets: list "The tickets."
        budget: float "The hours left."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step judge
      }

      Decide judge "Judge the replies." {
        Read replies
        Answer_Questions {
          polite: true_or_false "Is every reply polite?"
          tone: choice [warm, cold] "What is the tone of the replies?"
        }
        Produce verdict
        Next_Step report
      }

      Task_Agent report "Write a report of the replies." {
        Read verdict.tone.confidence: integer
        Produce summary: string "The report."
        Next_Step end
      }

      End "The report." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:30: error type_mismatch: verdict.tone.confidence is read as an integer in report, but it is a float"

  @TYM-022
  Scenario: An aggregation read as a decision is type_mismatch: the key of an Aggregate is an aggregation
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Judge a reply and report."

      Start "Input." {
        reply: string "The reply."
        Next_Step judge
      }

      Decide judge "Judge the reply." {
        Read reply
        Answer_Questions {
          polite: true_or_false "Is the reply polite?"
          clear: true_or_false "Is the reply clear?"
        }
        Produce verdict
        Next_Step sum_up
      }

      Aggregate sum_up "Whether the reply passes every check." {
        Read verdict
        Aggregations {
          all_hold: All verdict
        }
        Produce checks
        Next_Step report
      }

      Task_Agent report "Write a report of the checks." {
        Read checks.all_hold: true_or_false, checks: decision
        Produce summary: string "The report."
        Next_Step end
      }

      End "The report." {
        Read summary
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:28: error type_mismatch: checks is read as a decision in report, but it is an aggregation"
