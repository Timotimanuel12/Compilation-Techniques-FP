# generate.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  STEP 7 — WRITE THE PARSER TO ITS OWN FILE
#
#  main.py builds the parse table, uses it, and forgets it when the program ends.
#  This file SAVES it, as a new Python program that works without our project:
#
#      python generate.py grammars/expr.txt expr_parser.py      makes expr_parser.py
#      python expr_parser.py "2 + 3 * x"                        uses it
#
#  The new file has two parts:
#      1. the DATA         the tokens, the rules and the table (different for every grammar)
#      2. the FIXED CODE   the lexer, the parser and the tree  (always the same)
# ══════════════════════════════════════════════════════════════════════════════

import os
import sys

from grammar import read_grammar, GrammarError
from builder import build

# The first line of every file we make. We also use it to recognise our own files.
FIRST_LINE = '# THIS PARSER WAS MADE BY generate.py'


# ──────────────────────────────────────────────────────────────────────────────
#  The fixed code. It is just a long text: it does not run here, we only copy it
#  into the new file. It does the same as lexer.py and parser.py, but shorter.
# ──────────────────────────────────────────────────────────────────────────────
FIXED_CODE = r'''
# ---------- The code below is the same for every grammar ----------

import re
import sys


def error(text, pos, message):
    """Stop the program and say where the mistake is."""
    line   = text.count('\n', 0, pos) + 1
    column = pos - text.rfind('\n', 0, pos)
    sys.exit(f'Line {line}, column {column}: {message}')


def tokenize(text):
    """Cut the text into tokens. Each token is (kind, text, position)."""
    tokens = []
    pos    = 0
    while pos < len(text):
        if text[pos].isspace():
            pos += 1
            continue

        # The longest match wins. If it is a tie, an exact symbol like "if" wins.
        best_kind = None
        best_text = ''
        for kind, pattern in TOKENS.items():
            match = re.compile(pattern).match(text, pos)
            if match is None:
                continue
            found    = match.group()
            longer   = len(found) > len(best_text)
            tie_wins = len(found) == len(best_text) and kind.startswith('"')
            if longer or tie_wins:
                best_kind = kind
                best_text = found

        if best_text == '':
            error(text, pos, f"unexpected character '{text[pos]}'")
        tokens.append((best_kind, best_text, pos))
        pos += len(best_text)

    tokens.append(('$', '', pos))
    return tokens


def parse(text):
    """Parse the text and return the tree. Each node is (symbol, text, children)."""
    tokens = tokenize(text)
    states = [0]        # the stack of state numbers
    nodes  = []         # one tree node for each symbol on the stack
    i      = 0          # which token we are looking at

    while True:
        kind, token_text, pos = tokens[i]
        action = ACTION.get((states[-1], kind))

        if action is None:                              # empty cell: syntax error
            expected = [k for (state, k) in ACTION if state == states[-1]]
            found    = 'end of the input' if kind == '$' else f"'{token_text}'"
            error(text, pos, f'unexpected {found}. Expected one of: {"  ".join(expected)}')

        if action[0] == 's':                            # shift
            states.append(action[1])
            nodes.append((kind, token_text, []))
            i += 1

        elif action[0] == 'r':                          # reduce
            left, length = RULES[action[1]]
            children = []
            for _ in range(length):
                states.pop()
                children.insert(0, nodes.pop())
            nodes.append((left, None, children))
            states.append(GOTO[(states[-1], left)])

        else:                                           # accept
            return nodes[0]


def print_tree(root):
    """Print the tree. Each level is moved 3 spaces to the right."""
    work = [(root, 0)]                                  # (node, depth) still to print
    while work:
        (symbol, text, children), depth = work.pop()
        indent = '   ' * depth
        if text is None or symbol.startswith('"'):
            print(indent + symbol)
        else:
            print(indent + f'{symbol}: {text}')
        if text is None and children == []:
            print(indent + '   epsilon')
        for child in reversed(children):
            work.append((child, depth + 1))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Give the input text in quotes, like this:  python ' + sys.argv[0] + ' "..."')
    tree = parse(sys.argv[1])
    print_tree(tree)
    print()
    print('The input is correct!')
'''


def dict_text(name, dictionary):
    """A dictionary as Python code, with one entry per line."""
    lines = [f'{name} = {{']
    for key, value in dictionary.items():
        lines.append(f'    {key!r}: {value!r},')        # !r writes it the way Python code looks
    lines.append('}')
    return '\n'.join(lines)


def make_parser_code(grammar, table, grammar_name):
    """Return the whole text of the new parser file."""
    # For a reduce, the parser only needs the left side of the rule and how many symbols to pop
    rules = {}
    for rule in grammar.rules:
        rules[rule.number] = (rule.left, len(rule.right))

    # Each cell is a list of actions. There are no conflicts here, so take the only one.
    actions = {}
    for cell, cell_actions in sorted(table.action.items()):
        actions[cell] = cell_actions[0]

    parts = [
        FIRST_LINE,
        f'# Grammar: {grammar_name}',
        '# Do not change this file: change the grammar and run generate.py again.',
        '',
        '# token name -> its pattern',
        dict_text('TOKENS', grammar.tokens),
        '',
        '# rule number -> (left side, number of symbols on the right side)',
        dict_text('RULES', rules),
        '',
        '# (state, token) -> what to do:  s = shift,  r = reduce,  acc = accept',
        dict_text('ACTION', actions),
        '',
        '# (state, rule name) -> the next state, after a reduce',
        dict_text('GOTO', dict(sorted(table.goto.items()))),
    ]
    return '\n'.join(parts) + '\n' + FIXED_CODE


def is_safe_to_write(path):
    """True if the file does not exist yet, or if we made it ourselves before."""
    if not os.path.exists(path):
        return True
    with open(path, encoding='utf-8', errors='replace') as f:       # 'replace': it may not be a text file
        return f.readline().strip() == FIRST_LINE


def main():
    # Defaults, so the Run button in VS Code works without typing anything
    this_folder = os.path.dirname(os.path.abspath(__file__))
    if len(sys.argv) == 1:
        grammar_path = os.path.join(this_folder, 'grammars', 'expr.txt')
        output_path  = os.path.join(this_folder, 'expr_parser.py')
    elif len(sys.argv) == 3:
        grammar_path = sys.argv[1]
        output_path  = sys.argv[2]
    else:
        print('Usage: python generate.py grammars/expr.txt expr_parser.py')
        return

    grammar = read_grammar(grammar_path)
    built   = build(grammar)

    if built.table.conflicts:
        print('This grammar is not SLR(1), so no parser was made. To see the conflicts, run:')
        print(f'   python main.py {grammar_path}')
        return

    # Don't destroy a file that is not ours, e.g. parser.py
    if not is_safe_to_write(output_path):
        print(f'{output_path} already exists and was not made by generate.py. Choose another name.')
        return

    code = make_parser_code(grammar, built.table, os.path.basename(grammar_path))
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(code)

    print('Parser written to:', output_path)
    print(f'Try it:   python {output_path} "your input"')


if __name__ == '__main__':
    try:
        main()
    except FileNotFoundError as error:
        print("Can't find the file:", error.filename)
    except GrammarError as error:
        print('Grammar error:', error)
