import argparse


class CLIHelpFormatter(argparse.HelpFormatter):
    def __init__(self, prog):
        super().__init__(prog, max_help_position=36, width=100)


def create_parser(description):
    parser = argparse.ArgumentParser(
        description=description,
        add_help=False,
        formatter_class=CLIHelpFormatter,
    )
    parser.add_argument("--help", action="help", help="display this help")
    return parser
