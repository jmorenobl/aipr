Feature: Run For loops
  A For loop runs one pass per item of its list, in input order. Every pass
  starts from the state as it was before the loop and sees nothing another pass
  wrote. When the loop exits, what the passes wrote is gone, except the list
  Collect builds, which holds one value per pass, in input order.

  Background:
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, then summarize the replies."
        Requires python 3.10

      Start "Input." {
        tickets: list "The tickets."
        policy: string "The reply policy."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket, policy
          Produce reply: string "The reply."
          Continue
        }

        Next_Step summarize
      }

      Execute summarize "Summarize the replies." {
        Read replies, each.iterations
        Run_Script scripts/summarize.py
        Produce summary: string "The summary."
        Next_Step end
      }

      End "The replies and their summary." {
        Read summary, replies
      }
      """
    And the procedure "batch" has a script "scripts/summarize.py" that prints {"summary": "all answered"}
    And a procedure folder "annotate" with procedure.aip:
      """
      Procedure annotate "Extend the same starting note for each ticket."
        Requires python 3.10

      Start "Input." {
        tickets: list "The tickets."
        note: string "The starting note."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect note Into notes {
        Task_Agent extend "Extend this note for {ticket}: {note}" {
          Read ticket, note
          Produce note: string "The extended note."
          Continue
        }

        Next_Step end
      }

      End "The starting note and one note per ticket." {
        Read note, notes
      }
      """

  @FOR-020
  Scenario: A For loop runs one pass per item, in order, and Collect keeps one value per pass in that order
    Given a test agent that answers step "draft" first with:
      """
      {"reply": "reply one"}
      """
    And then with:
      """
      {"reply": "reply two"}
      """
    And then with:
      """
      {"reply": "reply three"}
      """
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["ticket one", "ticket two", "ticket three"], "policy": "Be brief."}
      """
    Then the exit code is 0
    And the test agent was called 3 times for step "draft"
    And the prompt the test agent received for step "draft" contains "Reply to this ticket: ticket one"
    And the second prompt for step "draft" contains "Reply to this ticket: ticket two"
    And the script "scripts/summarize.py" received a JSON object whose "state" is:
      """
      {"replies": ["reply one", "reply two", "reply three"], "iterations": 3}
      """

  @FOR-021
  Scenario: Every pass starts from the state before the loop, and the passes' writes are gone after it
    Given a test agent that answers step "extend" first with:
      """
      {"note": "start, then one"}
      """
    And then with:
      """
      {"note": "start, then two"}
      """
    When I run the procedure "annotate" with inputs:
      """
      {"tickets": ["one", "two"], "note": "start"}
      """
    Then the exit code is 0
    And the second prompt for step "extend" contains "Extend this note for two: start"
    And that prompt does not contain "start, then one"
    And the output is a JSON object whose "done" is true
    And its "result" is:
      """
      {"note": "start", "notes": ["start, then one", "start, then two"]}
      """

  @FOR-022
  Scenario: After a For loop the state has the collected list, and neither the item nor what the passes wrote
    Given a test agent that always answers step "draft" with:
      """
      {"reply": "done"}
      """
    And I have run the procedure "batch" with inputs:
      """
      {"tickets": ["ticket one", "ticket two"], "policy": "Be brief."}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And its "state" is:
      """
      {"tickets": ["ticket one", "ticket two"], "policy": "Be brief.", "replies": ["done", "done"], "summary": "all answered"}
      """

  @FOR-023
  Scenario: A For loop over an empty list runs no pass and collects an empty list
    When I run the procedure "batch" with inputs:
      """
      {"tickets": [], "policy": "Be brief."}
      """
    Then the exit code is 0
    And the test agent was never called
    And the script "scripts/summarize.py" received a JSON object whose "state" is:
      """
      {"replies": [], "iterations": 0}
      """

  @FOR-024
  Scenario: A For loop over a list longer than its cap fails the run before any pass
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["a", "b", "c", "d"], "policy": "Be brief."}
      """
    Then the exit code is 2
    And the test agent was never called
    And the output contains "loop_cap: each has 4 items, At_Most 3"
    And the output is a JSON object whose "done" is false
    And its "failed_step" is "each"

  @FOR-025
  Scenario: The agent in a For loop is told which pass it is on, and never that it is the last
    Given a test agent that always answers step "draft" with:
      """
      {"reply": "done"}
      """
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["ticket one", "ticket two"], "policy": "Be brief."}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "draft" contains "For each: pass 1 of 2"
    And that prompt does not contain "last pass"
    And the second prompt for step "draft" contains "For each: pass 2 of 2"
    And that prompt does not contain "last pass"
    And that prompt does not contain "Loop each"

  @FOR-026
  Scenario: The trace of a For loop shows each pass and that it ended when the items ran out
    Given a test agent that always answers step "draft" with:
      """
      {"reply": "done"}
      """
    And I have run the procedure "batch" with inputs:
      """
      {"tickets": ["ticket one", "ticket two"], "policy": "Be brief."}
      """
    When I trace that run
    Then the exit code is 0
    And the output lists the steps "start, draft, draft, summarize, end" in that order
    And the output contains the line "draft agent ok attempts=1 pass=1"
    And the output contains the line "draft agent ok attempts=1 pass=2"
    And the output contains the line "each loop ok iterations=2 reason=items"

  @FOR-027
  Scenario: A step of a pass reads what an earlier step of the same pass wrote, and Collect keeps that pass's value
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Find the topic of each ticket, then reply to it."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect topic Into topics {
        Task_Agent classify "Name the topic of this ticket: {ticket}" {
          Read ticket
          Produce topic: string "The topic."
          Next_Step draft
        }

        Task_Agent draft "Reply about {topic} to this ticket: {ticket}" {
          Read ticket, topic
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The topic of each ticket." {
        Read topics
      }
      """
    And a test agent that answers step "classify" first with:
      """
      {"topic": "billing"}
      """
    And then with:
      """
      {"topic": "refunds"}
      """
    And a test agent that always answers step "draft" with:
      """
      {"reply": "done"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"tickets": ["ticket one", "ticket two"]}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "draft" contains "Reply about billing to this ticket: ticket one"
    And the second prompt for step "draft" contains "Reply about refunds to this ticket: ticket two"
    And that prompt does not contain "billing"
    And the output is a JSON object whose "done" is true
    And its "result" is:
      """
      {"topics": ["billing", "refunds"]}
      """
