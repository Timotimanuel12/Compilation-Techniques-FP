# builder.py -- runs steps 3, 4 and 5 for one grammar (used by main.py and suggest.py)

from first_follow import compute_first, compute_follow
from automaton import build_automaton
from slr_table import build_table
from limits import check_grammar_limits


class Built:
    """Everything we know about a grammar once its parse table is built."""
    def __init__(self, first, follow, states, transitions, table):
        self.first, self.follow = first, follow
        self.states, self.transitions = states, transitions
        self.table = table


def build(grammar):
    """Check the limits, then build FIRST/FOLLOW, the automaton and the table.
    Raises LimitError (a GrammarError) if the grammar is too big."""
    check_grammar_limits(grammar)
    first  = compute_first(grammar)
    follow = compute_follow(grammar, first)
    states, transitions = build_automaton(grammar)
    table  = build_table(grammar, states, transitions, follow)
    return Built(first, follow, states, transitions, table)
