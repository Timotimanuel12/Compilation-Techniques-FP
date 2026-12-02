# first_follow.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  STEP 3 — FIRST AND FOLLOW SETS
#
#  FIRST(X)  = the tokens that can come at the START of X
#  FOLLOW(X) = the tokens that can come right AFTER X
#
#  For expr.txt:
#      FIRST(E)  = { "(", id, num }      an E always starts with ( or a name or a number
#      FOLLOW(E) = { "+", ")", $ }       after an E there can only be +, ) or the end
#
#  The SLR(1) table (step 5) uses FOLLOW to decide when to reduce.
#
#  Try it:   python first_follow.py grammars/expr.txt
# ══════════════════════════════════════════════════════════════════════════════

from grammar import read_grammar, GrammarError

EPSILON = 'epsilon'     # "nothing": in FIRST(X), it means X can be empty
END     = '$'           # the end of the input (the lexer adds it as the last token)


def first_of_sequence(symbols, first, grammar):
    """
    FIRST of a list of symbols, e.g. the right side of a rule.
        FIRST of ['T', '"*"', 'F']  =  FIRST(T)
    Go from left to right, and stop at the first symbol that can't be empty.
    """
    result = set()

    for symbol in symbols:
        # A terminal (token) is its own first. It can't be empty, so stop here.
        if symbol not in grammar.nonterminals:
            result.add(symbol)
            return result

        # A non-terminal: everything that can start it, can start the list
        result.update(first[symbol] - {EPSILON})

        # If this symbol can't be empty, the symbols after it can never come first
        if EPSILON not in first[symbol]:
            return result

    # We got to the end: every symbol can be empty (or the list was empty),
    # so the whole list can be empty
    result.add(EPSILON)
    return result


def compute_first(grammar):
    """Work out FIRST for every non-terminal."""
    # Start with an empty set for each non-terminal
    first = {}
    for nonterminal in grammar.nonterminals:
        first[nonterminal] = set()

    # Keep going over all the rules until nothing new is found.
    # (One rule can depend on another, e.g. FIRST(E) needs FIRST(T),
    #  so one pass is not always enough.)
    changed = True
    while changed:
        changed = False

        for rule in grammar.rules[1:]:              # skip rule 0 (E' -> E), it is not needed
            # Whatever can start the right side, can start the left side
            new = first_of_sequence(rule.right, first, grammar)

            before = len(first[rule.left])
            first[rule.left].update(new)
            if len(first[rule.left]) > before:      # did the set grow?
                changed = True

    return first


def compute_follow(grammar, first):
    """Work out FOLLOW for every non-terminal."""
    # Start with an empty set for each non-terminal
    follow = {}
    for nonterminal in grammar.nonterminals:
        follow[nonterminal] = set()

    # The start symbol is the whole input, so the end of input ($) comes after it
    follow[grammar.start].add(END)

    # Keep going over all the rules until nothing new is found
    changed = True
    while changed:
        changed = False

        for rule in grammar.rules[1:]:
            # Look at every non-terminal on the right side of the rule
            for i in range(len(rule.right)):
                symbol = rule.right[i]
                if symbol not in grammar.nonterminals:
                    continue                        # FOLLOW is only for non-terminals

                # What comes AFTER this symbol in the rule?
                rest       = rule.right[i + 1:]
                rest_first = first_of_sequence(rest, first, grammar)

                before = len(follow[symbol])

                # 1. Whatever can START the rest, can FOLLOW this symbol
                follow[symbol].update(rest_first - {EPSILON})

                # 2. If the rest can be empty (or there is no rest), then whatever
                #    follows the LEFT side of the rule can also follow this symbol
                if EPSILON in rest_first:
                    follow[symbol].update(follow[rule.left])

                if len(follow[symbol]) > before:    # did the set grow?
                    changed = True

    return follow


def nice(symbols, grammar):
    """Show a set in a fixed, readable order, e.g.  { "+", ")", $ }"""
    order = grammar.terminals + [EPSILON, END]
    return '{ ' + ', '.join(s for s in order if s in symbols) + ' }'


# Run this file directly to see the sets:   python first_follow.py grammars/expr.txt
if __name__ == '__main__':
    import os
    import sys

    this_folder  = os.path.dirname(os.path.abspath(__file__))
    grammar_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(this_folder, 'grammars', 'expr.txt')

    try:
        grammar = read_grammar(grammar_path)
    except FileNotFoundError:
        print("Can't find the file:", grammar_path)
        sys.exit()
    except GrammarError as error:
        print('Grammar error:', error)
        sys.exit()

    first  = compute_first(grammar)
    follow = compute_follow(grammar, first)

    print('Rules:')
    for rule in grammar.rules[1:]:
        print('  ', rule)
    print()
    for nonterminal in grammar.nonterminals:
        print(f'FIRST({nonterminal})'.ljust(14), '=', nice(first[nonterminal], grammar))
    print()
    for nonterminal in grammar.nonterminals:
        print(f'FOLLOW({nonterminal})'.ljust(14), '=', nice(follow[nonterminal], grammar))
