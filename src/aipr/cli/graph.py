"""aipr graph: print the flow graph of a procedure folder."""

import argparse
import json
from pathlib import Path

from aipr.cli.exits import EXIT_OK
from aipr.cli.options import Command
from aipr.loading.loader import load_folder
from aipr.views.graph import graph_data, render_mermaid_graph, render_text_graph


def _configure(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("folder", type=Path)
    parser.add_argument("--format", choices=["text", "mermaid", "json"], default="text")


def _execute(args: argparse.Namespace) -> int:
    procedure, config = load_folder(args.folder)
    if args.format == "json":
        print(json.dumps(graph_data(procedure, config)))
    elif args.format == "mermaid":
        print(render_mermaid_graph(procedure))
    else:
        print(render_text_graph(procedure))
    return EXIT_OK


COMMAND = Command("print the flow graph of a procedure folder", _configure, _execute)
