# parser.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  STEP 6 — THE PARSER
#
#  Uses the parse table (step 5) to read the tokens (step 2) and build the tree.
#
#  The parser keeps a STACK of state numbers. It looks at two things:
#      - the state on top of the stack
#      - the next token of the input
#  and asks the table what to do:
#      shift n     put the token on the stack and go to state n
#      reduce r    a rule is complete: take its right side OFF the stack,
#                  and put its left side ON the stack
#      accept      the whole input is correct: stop
#      (nothing)   syntax error
#
#  Try it:   python parser.py grammars/expr.txt "2 + 3 * x"
# ══════════════════════════════════════════════════════════════════════════════

from grammar import read_grammar, GrammarError
from lexer import tokenize, LexError
from builder import build


class ParseError(Exception):
    """The input does not follow the grammar, e.g.  2 + * 3"""
    pass


class Node:
    """One node of the parse tree."""
    def __init__(self, symbol, children, text=None):
        self.symbol   = symbol      # e.g. 'E', or 'num', or '"+"'
        self.children = children    # list of Nodes ([] for a token)
        self.text     = text        # only for a token: its text, e.g. '2'


def parse(grammar, table, tokens):
    """
    Parse the tokens with the table.
    Returns (tree, steps):
        tree:  the root Node of the parse tree
        steps: what happened, one tuple per step (stack, symbols, input, action), for printing
    """
    states = [0]        # the stack of state numbers (we start in state 0)
    nodes  = []         # one tree Node for each symbol on the stack
    steps  = []
    pos    = 0          # which token we are looking at

    while True:
        state  = states[-1]                     # the state on top of the stack
        token  = tokens[pos]                    # the next token
        action = table.get(state, token.kind)   # what does the table say?

        # Remember how things look right now, to print the steps later
        stack_text  = ' '.join(str(s) for s in states)
        symbol_text = ' '.join(node.symbol for node in nodes)
        input_text  = ' '.join(str(t) for t in tokens[pos:])

        # ── Empty cell: syntax error ──────────────────────────────────────────
        if action is None:
            expected = []
            for terminal in grammar.terminals + ['$']:
                if table.get(state, terminal) is not None:
                    expected.append(terminal)

            found = 'end of the input' if token.kind == '$' else f"'{token.text}'"
            raise ParseError(f'Line {token.line}, column {token.column}: unexpected {found}. '
                             f'Expected one of: {"  ".join(expected)}')

        # ── SHIFT: put the token on the stack, go to the new state ────────────
        if action[0] == 's':
            new_state = action[1]
            steps.append((stack_text, symbol_text, input_text, f'shift, go to state {new_state}'))

            states.append(new_state)
            nodes.append(Node(token.kind, [], token.text))      # a token is a leaf of the tree
            pos += 1                                            # move to the next token

        # ── REDUCE: replace the right side of a rule by its left side ─────────
        elif action[0] == 'r':
            rule = grammar.rules[action[1]]
            steps.append((stack_text, symbol_text, input_text, f'reduce by rule {rule}'))

            # Take one state and one node off the stack for every symbol on the right side.
            # They come off in reverse order, so put each one at the FRONT of the list.
            children = []
            for symbol in rule.right:
                states.pop()
                children.insert(0, nodes.pop())

            # The nodes we took off become the children of a new node for the left side
            nodes.append(Node(rule.left, children))

            # Where do we go now? Ask the GOTO part of the table.
            state_below = states[-1]
            states.append(table.goto[(state_below, rule.left)])

        # ── ACCEPT: the input is correct ──────────────────────────────────────
        else:
            steps.append((stack_text, symbol_text, input_text, 'accept'))
            return nodes[0], steps              # the only node left is the root of the tree


def print_steps(steps):
    """Print the steps as a table with four columns."""
    titles = ('STACK', 'SYMBOLS', 'INPUT', 'ACTION')

    # Each column is as wide as its longest text
    widths = []
    for column in range(4):
        longest = len(titles[column])
        for step in steps:
            longest = max(longest, len(step[column]))
        widths.append(longest)

    for row in [titles] + steps:
        print('  '.join(row[column].ljust(widths[column]) for column in range(4)))


def print_tree(root):
    """Print the tree. Each level is moved 3 spaces to the right."""
    # We keep our own list of nodes still to print, instead of letting the function
    # call itself: a long input makes a very deep tree, too deep for Python's recursion.
    work = [(root, 0)]                                  # (node, depth)

    while work:
        node, depth = work.pop()                        # take the LAST one added
        indent = '   ' * depth

        if node.text is not None:                       # a token (a leaf)
            if node.symbol.startswith('"'):
                print(indent + node.symbol)             # "+" is always +, no need to show the text
            else:
                print(indent + f'{node.symbol}: {node.text}')   # num: 2
        else:                                           # a rule name, with children under it
            print(indent + node.symbol)
            if node.children == []:
                print(indent + '   ' + 'epsilon')       # the rule matched nothing
            # Add the children back to front, so the first child is printed first
            for child in reversed(node.children):
                work.append((child, depth + 1))


# Run this file directly to try it:
#   python parser.py grammars/expr.txt "2 + 3 * x"
if __name__ == '__main__':
    import os
    import sys

    # Defaults, so the Run button in VS Code works without typing anything
    this_folder  = os.path.dirname(os.path.abspath(__file__))
    grammar_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(this_folder, 'grammars', 'expr.txt')
    text         = sys.argv[2] if len(sys.argv) > 2 else '2 + 3 * x'

    try:
        grammar = read_grammar(grammar_path)
        built   = build(grammar)                # steps 3, 4 and 5: FIRST/FOLLOW, the states, the table

        # A grammar with conflicts has no correct table, so we can't parse with it
        if built.table.conflicts:
            print('This grammar is not SLR(1), so it can not be parsed. Conflicts:')
            for conflict in built.table.conflicts:
                print(f'   state {conflict.state}, on {conflict.symbol}: {conflict.kind}')
            sys.exit()

        tokens      = tokenize(grammar, text)
        tree, steps = parse(grammar, built.table, tokens)

        print('Input:', text)
        print()
        print_steps(steps)
        print()
        print('Parse tree:')
        print_tree(tree)

    except FileNotFoundError:
        print("Can't find the file:", grammar_path)
    except GrammarError as error:
        print('Grammar error:', error)
    except LexError as error:
        print('Lexer error:', error)
    except ParseError as error:
        print('Syntax error:', error)
