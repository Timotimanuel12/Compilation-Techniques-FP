# limits.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  LIMITS ON THE INPUT GRAMMAR
#
#  An SLR(1) parse table has one row per LR(0) STATE and one column per symbol:
#
#        table size  =  (number of states)  x  (terminals + non-terminals + 1)
#
#  The number of states grows with the size of the grammar, and for strange
#  grammars it can grow VERY fast (in the worst case exponentially). Without a
#  limit, one big grammar could make the program use all the memory and freeze.
#
#  So we refuse grammars that are too big, with a clear message, BEFORE the
#  table is built. Change the numbers here if you want other limits.
# ══════════════════════════════════════════════════════════════════════════════

from grammar import GrammarError

MAX_RULES      = 50     # rules after splitting "|" (so  E -> a | b  counts as 2). Rule 0 is not counted.
MAX_RHS_LENGTH = 10     # most symbols allowed on the right side of one rule
MAX_STATES     = 300    # safety net: stop building the automaton if it gets bigger than this


class LimitError(GrammarError):
    """The grammar is too big for this tool (it is a GrammarError, so main.py already catches it)."""
    pass


def check_grammar_limits(grammar):
    """Check the size of the grammar BEFORE building anything. Raises LimitError."""
    count = len(grammar.rules) - 1                      # do not count rule 0 (E' -> E)
    if count > MAX_RULES:
        raise LimitError(f'The grammar has {count} rules, but the limit is {MAX_RULES} '
                         f'(each choice after "|" counts as a rule). The parse table would become too big.')

    for rule in grammar.rules[1:]:
        if len(rule.right) > MAX_RHS_LENGTH:
            raise LimitError(f'Rule {rule.number} ({rule.left}) has {len(rule.right)} symbols on the right side, '
                             f'but the limit is {MAX_RHS_LENGTH}. Split it into two rules with a new non-terminal.')


def check_state_limit(number_of_states):
    """Called while the automaton is built, so a runaway grammar is stopped early."""
    if number_of_states > MAX_STATES:
        raise LimitError(f'The LR(0) automaton has more than {MAX_STATES} states, so the parse table would be '
                         f'too big. Try a smaller or simpler grammar.')
