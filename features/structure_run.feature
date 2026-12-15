Feature: A run begins at Start, wherever it is written
  The order of the steps in the file carries no meaning: every step names its
  successor, and the one Start is where the procedure begins (AIP 0.9 spec,
  section 2.1, "Flow" and "Steps"). A procedure without Start does not compile
  (section 2.2, table of codes, missing_start), and nothing that does not
  compile runs (section 4, "Running").

  @SRU-001
  Scenario: A procedure whose Start is written last runs from Start
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      End "The greeting." {
        Read greeting
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }
      """
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Hello, Ada!"}
      """
    And I have run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    When I trace that run
    Then the exit code is 0
    And the output lists the steps "start, hello, end" in that order

  @SRU-002
  Scenario: A procedure without Start does not run
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Say hello."

      Task_Agent greet "Say hello." {
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a test agent that answers step "greet" with:
      """
      {"greeting": "Hello!"}
      """
    When I run the procedure "hello" with inputs:
      """
      {}
      """
    Then the exit code is 1
    And the output contains "error missing_start: the procedure has no Start"
    And the test agent was called 0 times for step "greet"
