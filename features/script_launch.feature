Feature: A script is launched with the interpreter of Requires, and a run bounds how long it may run
  An Execute launches its script with the interpreter from Requires (AIP 0.9
  spec, section 6, "Run_Script <path>: the script, launched with the
  interpreter from Requires"). The name of the file says nothing about how it
  is launched: under Requires python a script is handed to Python whatever its
  extension, so `Run_Script scripts/weigh.sh` validates, and runs when the file
  holds Python (aipr runs Python scripts only: another interpreter in Requires
  is unsupported, features/requires.feature).
  A runtime bounds how long one script may run and fails the step past it
  with timeout (runtime.md, "Steps", Execute). aipr's bound is 60 seconds and
  is not configurable; a scenario shortens it, so a script that would take 30
  seconds is stopped after 0.2. The step fails with the code
  timeout, "<script> did not finish in <n> seconds"; the failure in the run
  file keeps the script and the seconds, the line of the trace says
  attempts=1, nothing the step would have written is in the state, and the run
  exits with code 2. Before, the code was script_failed and the reason said
  the script did not print a JSON object.

  Background:
    Given a procedure folder "parcel" with procedure.aip:
      """
      Procedure parcel "Weigh a parcel."
        Requires python 3.10

      Start "Input." {
        parcel: string "The parcel."
        Next_Step weigh
      }

      Execute weigh "Put the parcel on the scale." {
        Read parcel
        Run_Script scripts/weigh.py
        Produce grams: integer "What it weighs."
        Next_Step end
      }

      End "The weight." {
        Read grams
      }
      """

  @SCL-001
  Scenario: A script that runs past its time fails the step with timeout, and the failure keeps the script and the seconds
    Given a script may run for 0.2 seconds
    And a file "parcel/scripts/weigh.py" with:
      """
      import time

      time.sleep(30)
      """
    When I run the procedure "parcel" with inputs:
      """
      {"parcel": "P-7"}
      """
    Then the exit code is 2
    And the output is a JSON object whose "done" is false
    And its "failed_step" is "weigh"
    And its "code" is "timeout"
    And its "reason" is "scripts/weigh.py did not finish in 0.2 seconds"
    When I get the JSON trace of that run
    Then its "failure" is:
      """
      {"code": "timeout", "step": "weigh", "message": "scripts/weigh.py did not finish in 0.2 seconds", "script": "scripts/weigh.py", "seconds": 0.2}
      """
    And its "state" is:
      """
      {"parcel": "P-7"}
      """
    When I trace that run
    Then the output contains the line "weigh script failed attempts=1"

  @SCL-002
  Scenario: A script whose name does not end in .py is launched with Python all the same
    Given a procedure folder "scale" with procedure.aip:
      """
      Procedure scale "Weigh a parcel."
        Requires python 3.10

      Start "Input." {
        parcel: string "The parcel."
        Next_Step weigh
      }

      Execute weigh "Put the parcel on the scale." {
        Read parcel
        Run_Script scripts/weigh.sh
        Produce grams: integer "What it weighs."
        Next_Step end
      }

      End "The weight." {
        Read grams
      }
      """
    And a file "scale/scripts/weigh.sh" with:
      """
      import json
      import sys

      parcel = json.load(sys.stdin)["state"]["parcel"]
      print(json.dumps({"grams": 100 + len(parcel)}))
      """
    When I run the procedure "scale" with inputs:
      """
      {"parcel": "P-7"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"grams": 103}
      """
