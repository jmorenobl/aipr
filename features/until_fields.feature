Feature: An Until on a field of a key that is no decision and no aggregate is refused
  The condition of a Loop Until is on one answer (AIP 0.9 spec, section 2.6,
  "Loop Until: a condition on one answer"). An Until on something that is not
  an answer is condition_on_plain_value, and a dotted path that names a field
  the key does not have is unknown_field (section 2.2, table of codes). The
  fields a path can name are a decision's questions, an aggregate's
  aggregations and the value and confidence of an answer (section 2.1, "A Read
  names a key or a field of one"). So `<key>.<field>` in an Until, on a key a
  Start, a Task_Agent or an Execute declares, is never an answer: through a
  list it is condition_on_plain_value, as through the Into list of a For
  (features/loop_lists.feature); the value or the confidence of an answer is a
  plain value, condition_on_plain_value; any other field is one the key does
  not have, unknown_field, in the words a Read of that path gets
  (features/answers.feature). On the line of the loop's header. Before, all of
  them validated and the condition never held.

  @UNF-001
  Scenario: An Until on a field of a list is condition_on_plain_value: through a list an Until is on no one answer
    Given a procedure folder "queue" with procedure.aip:
      """
      Procedure queue "Work on the tickets until they are ready."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step work
      }

      Loop work Until tickets.ready, At_Most 2, Else_Exit {
        Task_Agent sort "Sort the tickets: {tickets}" {
          Read tickets
          Produce note: string "What was done."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate queue"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error condition_on_plain_value: tickets.ready is the Until of Loop work but it is a plain value"

  @UNF-002
  Scenario: An Until on a field of a string is unknown_field: a string has no fields
    Given a procedure folder "queue" with procedure.aip:
      """
      Procedure queue "Work on a ticket until it is ready."

      Start "Input." {
        ticket: string "The ticket."
        Next_Step work
      }

      Loop work Until note.ready, At_Most 2, Else_Exit {
        Task_Agent sort "Work on the ticket: {ticket}" {
          Read ticket
          Produce note: string "What was done."
          Continue
        }

        Next_Step end
      }

      End "The ticket." {
        Read ticket
      }
      """
    When I run "aipr validate queue"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unknown_field: note is a string and has no field ready"

  @UNF-003
  Scenario: An Until on a field an answer does not have is unknown_field: its fields are value and confidence
    Given a procedure folder "queue" with procedure.aip:
      """
      Procedure queue "Work on a ticket until it is ready."

      Start "Input." {
        ticket: string "The ticket."
        Next_Step work
      }

      Loop work Until ready.checked, At_Most 2, Else_Exit {
        Task_Agent sort "Work on the ticket: {ticket}" {
          Read ticket
          Produce ready: true_or_false "Whether the ticket is ready."
          Continue
        }

        Next_Step end
      }

      End "The ticket." {
        Read ticket
      }
      """
    When I run "aipr validate queue"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unknown_field: ready is a true_or_false answer; its fields are value and confidence"

  @UNF-004
  Scenario: An Until on the value of an answer is condition_on_plain_value: the answer is the key itself
    Given a procedure folder "queue" with procedure.aip:
      """
      Procedure queue "Work on a ticket until it is ready."

      Start "Input." {
        ticket: string "The ticket."
        Next_Step work
      }

      Loop work Until ready.value, At_Most 2, Else_Exit {
        Task_Agent sort "Work on the ticket: {ticket}" {
          Read ticket
          Produce ready: true_or_false "Whether the ticket is ready."
          Continue
        }

        Next_Step end
      }

      End "The ticket." {
        Read ticket
      }
      """
    When I run "aipr validate queue"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error condition_on_plain_value: ready.value is the Until of Loop work but it is a plain value"
