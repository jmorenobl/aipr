"""The reference of the AIP language that aipr make hands its agent with every prompt."""

from aipr.clauses import STEP_ORDER

SUMMARISE_EXAMPLE = """\
Procedure summarise "Summarise a note in one sentence."

Start "The note to summarise." {
  note: string "The text of the note."
  Next_Step shorten
}

Task_Agent shorten "Summarise this note in one sentence and say what it is about: {note}" {
  Read note: string "The text to summarise."
  Produce summary: string "The note in one sentence.", topic: string "What the note is about."
  Next_Step end
}

End "The summary and its topic." {
  Read summary, topic
}"""

SORT_EXAMPLE = """\
Procedure sort_request "Answer a question, or file a complaint."
  Requires python 3.10

Start "The request as it arrived." {
  request: string "The text of the request."
  Next_Step sort
}

Task_Agent sort "Say what kind of request this is and whether it can wait: {request}" {
  Read request
  Produce kind: choice [question, complaint] "What the request is.",
          urgent: true_or_false "Whether it cannot wait."
  Next_Step by_kind
}

Route by_kind "A question gets an answer, a complaint is filed." {
  Read kind
  question -> answer
  complaint -> file
}

Task_Agent answer "Answer the question." {
  Read request
  Prompt assets/answer.md
  Use assets/tone.md, references/faq.md "Questions answered before."
  Produce reply: string "The answer to send."
  Next_Step end
}

Execute file "File the complaint." {
  Read request, urgent: true_or_false "Whether it goes to today's queue."
  Run_Script scripts/file.py
  Produce ticket: integer "The number of the ticket."
          queue: string "The queue the ticket went to."
  Next_Step end
}

End "The answer, or the ticket and its queue." {
  Read reply, ticket, queue
}"""

SORT_SCRIPT = """\
import json
import sys

payload = json.load(sys.stdin)
request = payload["state"]["request"]
urgent = payload["state"]["urgent"]["value"]
print(json.dumps({"ticket": len(request), "queue": "today" if urgent else "later"}))"""

EXAMPLES = (SUMMARISE_EXAMPLE, SORT_EXAMPLE)

LANGUAGE_REFERENCE = "\n\n".join(
    (
        "How to write an AIP procedure with the steps Start, Task_Agent, Execute, Route and End.",
        "The folder. procedure.aip holds the procedure. Scripts go under scripts/, assets under "
        "assets/, references under references/. Every file a step names must be among the files "
        "of your answer.",
        "The file. Line breaks and indentation carry no meaning. Name steps and keys with "
        "lowercase words and underscores, and write texts in double quotes. The file opens with "
        'its header: Procedure <name> "<description>". '
        "A procedure with an Execute step declares Requires python <version> in the header, "
        "under the Procedure line. "
        'Then come the steps, each written <Kind> <name> "<description>" { <clauses> }: one '
        "Start, one End and any number of the others. Start and End take no name, and a step "
        "goes to the End with Next_Step end.",
        f"The card. A step is a card: {STEP_ORDER}. A clause out of that order, or in a kind "
        "that does not take it, is a syntax_error. "
        "Start, Task_Agent and Execute each end with Next_Step <step>.",
        "- Start takes its inputs and Next_Step. "
        'An input is <key>: <type> "<description>"; inputs take no comma between them, '
        "and Start has no Read.",
        "- Task_Agent takes Read, Prompt, Use, Produce and Next_Step. "
        "Its description is the prompt the agent gets, and {key} in it is filled with the value "
        "of that key. Prompt <path> names a file, such as assets/answer.md, that is the prompt "
        "instead. Use <path>, <path> names the assets and references of the step: the text of an "
        "asset goes where the prompt writes {assets[<name>]}, the name of its file without the "
        'extension, and a reference, <path> "<description>", is named to the agent by its path '
        "and description.",
        "- Execute takes Read, Run_Script, Use, Produce and Next_Step. "
        "Run_Script <path> names its script, such as scripts/file.py, and is required.",
        "- Route takes Read and its branches. "
        "It reads one key, a choice or a true_or_false, and has "
        "one branch <value> -> <step> for each label of the choice, or one for true and one for "
        "false. Its branches say where it goes: it takes no Produce and no Next_Step.",
        "- End takes Read: the keys the procedure returns. It takes no Next_Step.",
        "Run_Script, Prompt and Next_Step are written once in a step; "
        "Read, Use and Produce may be written again.",
        "Read names the keys a step reads, separated by commas: Read <key>, <key>. "
        'A key may say the type it expects, Read <key>: <type> "<description>"; typed and plain '
        "keys mix in one Read, always with a comma between them, and the type is the one the key "
        "was produced with. A Read never lists labels.",
        "Produce names the keys a step writes, each with its type: "
        'Produce <key>: <type> "<description>". '
        "Several keys are separated by commas, or each further key is its own <key>: <type> line "
        "right after the Produce. A comma promises another key, so none follows the last.",
        "The types are string, integer, float, boolean, list, object, true_or_false and choice. "
        "A choice lists its labels where it is declared, at least two: "
        '<key>: choice [<label>, <label>] "<description>".',
        "The state. A step reads only keys that Start declares or a Produce wrote "
        "on every path to it, and {key} in a prompt is a read too; End alone may name a key that "
        "not every path writes. "
        "A key is produced once on a path: the branches of a Route may each produce it, a step "
        "and a later step may not, no step produces a key twice, and "
        "no step produces an input of Start. "
        "A name has one type in the file: every input and every Produce that declares it gives "
        "the same type and, for a choice, the same labels. Every step is reached from Start, and "
        "no step leads back to one that already ran: that is a cycle_without_loop.",
        "Scripts. A script is a Python file. Its standard input is one JSON object, "
        '{"state": {...}, "assets": {...}, "expects": {...}}: state holds the keys its step '
        "reads, assets the text of each asset the step names with Use, under that same name, and "
        "expects the type of each key the step produces. It "
        "prints one JSON object with the keys its step produces. "
        'A choice or true_or_false key it reads arrives as an object, {"value": ...}; one it '
        "produces is printed as the bare label, true or false.",
        "Two procedures that validate. The first has one agent step:",
        SUMMARISE_EXAMPLE,
        "The second branches on a choice, and one branch runs a script "
        "(the files it names under assets/ and references/ are not shown):",
        SORT_EXAMPLE,
        "Its script, scripts/file.py:",
        SORT_SCRIPT,
    )
)
