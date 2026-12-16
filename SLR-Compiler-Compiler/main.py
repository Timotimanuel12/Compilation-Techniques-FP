# main.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  RUN EVERYTHING WITH ONE COMMAND
#
#      python main.py grammars/expr.txt "2 + 3 * x"
#
#  PART 1 - BUILD THE PARSER (from the grammar file)
#      1. the rules            (grammar.py)
#      2. FIRST and FOLLOW     (first_follow.py)
#      3. the LR(0) states     (automaton.py)
#      4. the SLR(1) table     (slrtable.py)
#         If there are conflicts: show them, and how to fix them (suggest.py)
#
#  PART 2 - USE THE PARSER (on the input text)
#      5. the tokens           (lexer.py)
#      6. the parse steps      (parser.py)
#      7. the parse tree       (parser.py)
#
#  Leave out the input text to only do part 1:
#      python main.py grammars/not_slr.txt
# ══════════════════════════════════════════════════════════════════════════════

import os
import sys

from grammar import read_grammar, GrammarError
from lexer import tokenize, LexError
from first_follow import nice
from automaton import item_text
from builder import build
from slrtable import action_text
from suggest import suggest, print_suggestion
from parser import parse, print_steps, print_tree, ParseError


def title(text):
    """Print a section title, e.g.   ===== 2. FIRST AND FOLLOW ====="""
    print()
    print('=' * 5, text, '=' * 5)
    print()


def print_first_follow(grammar, built):
    for nonterminal in grammar.nonterminals:
        print(f'FIRST({nonterminal})'.ljust(16), '=', nice(built.first[nonterminal], grammar))
    print()
    for nonterminal in grammar.nonterminals:
        print(f'FOLLOW({nonterminal})'.ljust(16), '=', nice(built.follow[nonterminal], grammar))


def print_states(grammar, built):
    """Every state: its items, and where each symbol takes us."""
    for number, state in enumerate(built.states):
        print(f'State {number}:')

        for item in sorted(state):
            print('    ', item_text(grammar, item))

        # The arrows going out of this state, e.g.   on id go to 5
        arrows = []
        for (from_state, symbol), to_state in built.transitions.items():
            if from_state == number:
                arrows.append(f'on {symbol} go to {to_state}')
        if arrows:
            print('     arrows: ', ',  '.join(arrows))
        print()


def print_table(grammar, built):
    """
    The table as a grid: one row per state.
        ACTION part: one column per terminal  (s5 = shift 5,  r2 = reduce rule 2,  acc = accept)
        GOTO part:   one column per non-terminal
    """
    columns = grammar.terminals + ['$'] + grammar.nonterminals

    # Make all the rows first (as text), so we know how wide each column must be
    rows = []
    for state in range(len(built.states)):
        row = [str(state)]
        for symbol in columns:
            if symbol in grammar.nonterminals:                      # GOTO part
                target = built.table.goto.get((state, symbol))
                row.append('' if target is None else str(target))
            else:                                                   # ACTION part
                actions = built.table.action.get((state, symbol), [])
                row.append('/'.join(action_text(a) for a in actions))   # two actions = conflict, e.g. s6/r5
        rows.append(row)

    header = ['state'] + columns

    # Each column is as wide as its longest text
    widths = []
    for column in range(len(header)):
        longest = len(header[column])
        for row in rows:
            longest = max(longest, len(row[column]))
        widths.append(longest)

    for row in [header] + rows:
        print('  '.join(row[column].ljust(widths[column]) for column in range(len(header))))

    print()
    print('s5 = shift and go to state 5,  r2 = reduce by rule 2,  acc = accept,  empty = syntax error')


def describe(grammar, action):
    """An action in words, e.g.  'shift, go to state 6'  or  'reduce by rule 5. R -> L'"""
    if action[0] == 's':
        return f'shift, go to state {action[1]}'
    if action[0] == 'r':
        return f'reduce by rule {grammar.rules[action[1]]}'
    return 'accept'


def print_conflicts(grammar, built):
    print('This grammar is NOT SLR(1). Some cells of the table need two actions:')
    print()
    for conflict in built.table.conflicts:
        print(f'State {conflict.state}, on {conflict.symbol}: {conflict.kind} conflict')
        for action in conflict.actions:
            print('    ', describe(grammar, action))
        print()


def main():
    # Defaults, so the Run button in VS Code works without typing anything
    this_folder = os.path.dirname(os.path.abspath(__file__))
    if len(sys.argv) > 1:
        grammar_path = sys.argv[1]
        text = sys.argv[2] if len(sys.argv) > 2 else None       # no input text = only part 1
    else:
        grammar_path = os.path.join(this_folder, 'grammars', 'expr.txt')
        text = '2 + 3 * x'

    # ── PART 1: BUILD THE PARSER ──────────────────────────────────────────────
    grammar = read_grammar(grammar_path)
    built   = build(grammar)                    # FIRST/FOLLOW, the states and the table

    title('1. THE GRAMMAR')
    grammar.show()

    title('2. FIRST AND FOLLOW')
    print_first_follow(grammar, built)

    title(f'3. THE LR(0) STATES ({len(built.states)} states)')
    print_states(grammar, built)

    title('4. THE SLR(1) PARSE TABLE')
    print_table(grammar, built)

    if built.table.conflicts:
        title('CONFLICTS')
        print_conflicts(grammar, built)
        title('SUGGESTION')
        print_suggestion(suggest(grammar, built))
        return                                  # no correct table, so we can't parse

    print()
    print('No conflicts: the grammar is SLR(1).')

    if text is None:
        return                                  # no input text given: we are done

    # ── PART 2: USE THE PARSER ────────────────────────────────────────────────
    title('5. THE TOKENS')
    tokens = tokenize(grammar, text)
    print('Input: ', text)
    print('Tokens:', '  '.join(str(token) for token in tokens))

    title('6. THE PARSE STEPS')
    tree, steps = parse(grammar, built.table, tokens)
    print_steps(steps)

    title('7. THE PARSE TREE')
    print_tree(tree)
    print()
    print('The input is correct!')


if __name__ == '__main__':
    try:
        main()
    except FileNotFoundError as error:
        print("Can't find the file:", error.filename)
    except GrammarError as error:
        print('Grammar error:', error)
    except LexError as error:
        print('Lexer error:', error)
    except ParseError as error:
        print('Syntax error:', error)
