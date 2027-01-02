"""What the language reference of aipr make says of judging and of going over a list."""

REFUND_EXAMPLE = """\
Procedure refund_request "Pay, refuse or hand over a refund request."
  Use_When "A customer asks for money back."

Start "The request and the refund policy." {
  request: string "The text of the request."
  policy: string "The text of the refund policy."
  Next_Step judge
}

Decide judge "Judge the request." {
  Read request
  Answer_Questions {
    outcome: choice [pay, refuse] "What does this policy say of the request? {policy}"
      pay: "The policy names this case as one that is refunded."
      refuse: "The policy excludes it, or does not name it."
    mood: score [calm, annoyed, furious] "How upset is the customer?"
  }
  Produce verdict
  Next_Step by_outcome
}

Route by_outcome "A person sees what is not clear." {
  Read verdict.outcome
  Confidence_Below 0.6 -> brief
  pay -> accept
  refuse -> explain
}

Task_Agent brief "Write a note for the person who decides this refund: {request}" {
  Read request, verdict
  Produce note: string "What the person has to decide."
  Next_Step end
}

Task_Agent accept "Tell the customer that the refund is paid: {request}" {
  Read request
  Produce answer: string "The answer to the customer."
  Next_Step end
}

Task_Agent explain "Refuse this refund: {request} Say why. Customer mood: {verdict.mood.value}" {
  Read request, policy, verdict.mood
  Produce answer: string "The answer to the customer."
  Next_Step end
}

End "The verdict, with the answer or the note." {
  Read verdict, answer, note
}"""

REVIEWS_EXAMPLE = """\
Procedure review_answers "Judge each answer, then fix a summary until every check on it holds."

Start "The answers to review." {
  answers: list "The text of each answer."
  Next_Step each_answer
}

For each_answer Over answers As answer, At_Most 50, Collect verdict Into verdicts {
  Decide judge "Judge the answer." {
    Read answer
    Answer_Questions {
      polite: true_or_false "Is the answer polite?"
      tone: choice [warm, neutral, cold] "How does the answer sound?"
    }
    Produce verdict
    Continue
  }

  Next_Step all_answers
}

Aggregate all_answers "Whether every answer is polite and whether any is cold." {
  Read verdicts
  Aggregations {
    all_polite: All verdicts.polite
    any_cold: Any verdicts.tone == cold
  }
  Produce review
  Next_Step write
}

Task_Agent write "Write a summary of these answers and of their review." {
  Read answers, review
  Produce summary: string "The summary."
  Next_Step polish
}

Loop polish Until checks.all_hold, At_Most 3, Else_Exit {
  Decide check "Check the summary." {
    Read summary
    Answer_Questions {
      short: true_or_false "Is it at most three sentences?"
      clear: true_or_false "Would someone who saw no answer understand it?"
    }
    Produce found
    Next_Step combine
  }

  Aggregate combine "Whether both checks hold." {
    Read found
    Aggregations {
      all_hold: All found
    }
    Produce checks
    Next_Step fix
  }

  Task_Agent fix "Rewrite this summary so that every check holds: {summary}" {
    Read summary, found
    Produce summary: string "The rewritten summary."
    Continue
  }

  Next_Step end
}

End "The review, the summary and whether its last checks held." {
  Read review, summary, checks
}"""

FOLD_BLOCK = """\
Loop chapter_by_chapter Over chapters As chapter, At_Most 100 {
  Task_Agent add "Bring this chapter into the summary. Summary: {summary} Chapter: {chapter}" {
    Read summary, chapter
    Produce summary: string "The summary so far."
    Continue
  }

  Next_Step end
}"""

JUDGING_REFERENCE = "\n\n".join(
    (
        "Judging. Two more kinds of step judge and write no text: Decide and Aggregate.",
        "Which kind. Use a Decide when every possible answer can be listed beforehand and what "
        "it needs is in the keys it reads: to classify, to score, to check against a rule. A "
        "decision model answers it, with a measured confidence; it opens no file and uses no "
        "tool. Use a Task_Agent to write, to extract a value, to look something up or to work "
        "something out in steps. Use an Execute for what code can tell for sure: a length, a "
        "sum, a format. When a judgement decides where the run goes, make it a step of its own,"
        " and write in the steps after it. A Task_Agent that produces a choice, as in the "
        "second procedure, is for a judgement that needs to look things up.",
        "- Decide takes Read, Answer_Questions, Produce and Next_Step. Read names what is "
        "judged. Answer_Questions { ... } holds one question per line, with no comma after it: "
        '<name>: <type> "<question>", of type true_or_false, choice [<label>, <label>] or score'
        ' [<lowest>, <next>, <highest>]. Under a question, a line <label>: "<text>" says when '
        "that label is the answer. A {key} in a question brings in a rule or a policy. Ask "
        "everything about the same text in one Decide. Produce <key> has no type: it names one "
        "key that holds every answer, each read as <key>.<question>.",
        "Reading an answer. Read verdict.mood gives the step the whole answer under its last "
        'word, so a script finds state["mood"]["value"]; Read verdict gives all of them, '
        'state["verdict"]["mood"]["value"]. A prompt writes the plain value, '
        "{verdict.mood.value}. Two reads of one step may not end in the same word. A Route "
        "reads one answer, <key>.<question>, never its .value, and has one branch for each "
        "label of that question.",
        "Confidence_Below <n> -> <step> is one more line of a Route: it goes there when the "
        "confidence of the answer, from 0 to 1, is below n or there is none. Only an answer of "
        "a Decide has one for sure; on an answer of a Task_Agent, an input or an aggregation it"
        " is an error. Use it where a wrong branch costs more than a look by a person.",
        "- Aggregate takes Read, Aggregations, Produce and Next_Step. It is the only way to "
        "combine answers: a Route and an Until read one. Aggregations { ... } holds one per "
        "line, with no comma after it: <name>: All <source>, Any <source> or None <source>. The"
        " source is <list>.<question>, for a list a For collected from a Decide, one answer "
        "<key>.<question>, or the key of a whole decision whose questions are all "
        "true_or_false; the key before the dot is in Read. A choice or a score needs a "
        "comparison after the source, == <label> or != <label>. With Probability_Above <p> at "
        "the end asks for a sure answer: one not above p counts against the aggregation. "
        "Produce <key> has no type, and each <key>.<name> is a true_or_false that a Route or an"
        " Until reads.",
        "An Until may read <key>.<question> or <key>.<name> of an aggregation too. The check goes "
        "first inside the loop, also when it is a Decide and an Aggregate: a loop that is not "
        "inside another Loop needs none before it.",
        "The same for each thing of a list. For <name> Over <list> As <item>, At_Most <n>, "
        "Collect <key> Into <new list> { <steps> Next_Step <step> } runs its block once for "
        "each item. Each pass stands alone: it reads the item and what was there before the "
        "loop, and what it writes is gone after it, but for the one key that Collect names, "
        "gathered in the order of the items. To keep several answers of an item, collect the "
        "key of a Decide. The steps of the block end the pass with Continue, and the last line "
        "of the block is Next_Step <step>. The step before it goes to it by the <name> after "
        "For.",
        "One thing built up over a list. Loop <name> Over <list> As <item>, At_Most <n> { "
        "<steps> Next_Step <step> } also takes one item per pass, but each pass reads what the "
        "one before it wrote, and there is no Collect: a step before the loop writes the first "
        "value of the key, a step of the block reads it with the item and produces it again, "
        "and after the loop it holds the last value:",
        FOLD_BLOCK,
        "In both, a list longer than At_Most fails the run: make it large enough.",
        "A loop may be inside another, and its last line may then be Continue. A Loop Until inside "
        "another Loop still has its answer of the outer pass before: when that answer already "
        "meets the Until, the inner loop runs no pass and checks nothing. So in the outer block a "
        "step before the inner loop makes the check too, and writes the answer that the Until "
        "reads. Inside a For there is no need: each of its passes starts without that answer.",
        "<loop>.index, read only inside the loop, is the number of the pass from 0; "
        "<loop>.iterations, read only after it, is how many ran.",
        "Also. score is a type wherever choice is, its labels from lowest to highest. Under the"
        ' Procedure line, Use_When "..." and Do_Not_Use_When "..." say when the procedure '
        "applies. Write no step that waits for a person or asks for approval: whoever runs the "
        "procedure can have a person answer any Task_Agent. Do not write aipr.toml: whoever "
        "runs the procedure sets the decision model.",
        "A fourth procedure that validates judges, then branches on a sure answer:",
        REFUND_EXAMPLE,
        "A fifth procedure that validates judges each thing of a list, combines the answers, "
        "and repeats a check and its fix until every check holds:",
        REVIEWS_EXAMPLE,
    )
)
