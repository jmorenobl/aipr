Feature: Run a Route or an Until on the item of a collected list
  The item of a loop over an Into list holds one value of the collected key: an
  answer object, or a decision object with one answer per question (AIP 0.9
  spec, section 2.6, "For: independent passes"; section 2.4). A Route on it takes
  the branch of that pass's value. An Until on it is tested at the head of the
  loop, before the first pass (section 2.6, "Loop Until": "at the loop node,
  before every pass, the first included"): when the item's answer already holds,
  no pass runs, and when it does not, the body runs.

  @ITR-001
  Scenario: A Route on the item takes, in each pass, the branch of that pass's answer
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
    And a test agent that answers step "check" first with:
      """
      {"urgent": true}
      """
    And then with:
      """
      {"urgent": false}
      """
    And a test agent that answers step "alarm" with:
      """
      {"note": "ALARM"}
      """
    And a test agent that answers step "calm" with:
      """
      {"note": "all quiet"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"tickets": ["the site is down", "a typo in the footer"]}
      """
    Then the exit code is 0
    And the test agent was called 1 times for step "alarm"
    And the test agent was called 1 times for step "calm"
    And its "result" is:
      """
      {"notes": ["ALARM", "all quiet"]}
      """

  @ITR-002
  Scenario: An Until on the item ends at its head for an item that holds, and runs the body for one that does not
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Say which tickets are ready, then work on the ones that are not."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect ready Into flags {
        Task_Agent check "Is this ticket ready to close? {ticket}" {
          Read ticket
          Produce ready: true_or_false "Whether the ticket is ready to close."
          Continue
        }

        Next_Step again
      }

      For again Over flags As flag, At_Most 5 {
        Loop fix Until flag, At_Most 2, Else_Exit {
          Task_Agent work "Work on a ticket that is not ready." {
            Read flag
            Produce progress: string "What was done."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "Which tickets were ready." {
        Read flags
      }
      """
    And a test agent that answers step "check" first with:
      """
      {"ready": true}
      """
    And then with:
      """
      {"ready": false}
      """
    And a test agent that always answers step "work" with:
      """
      {"progress": "looked into it"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"tickets": ["a closed ticket", "an open ticket"]}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "work"
    And its "result" is:
      """
      {"flags": [{"value": true}, {"value": false}]}
      """
