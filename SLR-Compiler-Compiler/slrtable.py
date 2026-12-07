# slr_table.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  STEP 5 — THE SLR(1) PARSE TABLE (and conflict detection)
#
#  For every state and every token the table says what to do:
#      shift n    read the token and go to state n
#      reduce r   a rule is complete: replace its right side by its left side
#      accept     the whole input is correct
#      (empty)    syntax error
#
#  Where do we put "reduce"?  In state i with a complete item  A -> ... .
#  we reduce ONLY on the tokens in FOLLOW(A). (This is what makes it SLR(1),
#  and not LR(0): LR(0) would reduce on every token.)
#
#  If one cell needs TWO actions, that is a CONFLICT: the grammar is not SLR(1).
# ══════════════════════════════════════════════════════════════════════════════

from automaton import item_text


def action_text(action):
    if action[0] == 's':
        return f's{action[1]}'
    if action[0] == 'r':
        return f'r{action[1]}'
    return 'acc'


class Conflict:
    def __init__(self, state, symbol, actions):
        self.state   = state
        self.symbol  = symbol
        self.actions = actions                      # two or more actions that want the same cell

    @property
    def kind(self):
        shifts  = [a for a in self.actions if a[0] == 's']
        reduces = [a for a in self.actions if a[0] in ('r', 'acc')]
        if shifts and len(reduces) == 1:
            return 'shift/reduce'
        if shifts:
            return 'shift/reduce/reduce'
        return 'reduce/reduce'


class ParseTable:
    def __init__(self):
        self.action    = {}     # (state, terminal)     -> list of actions (one, unless conflict)
        self.goto      = {}     # (state, non-terminal) -> state number
        self.conflicts = []     # list of Conflict

    def get(self, state, terminal):
        """The action to do, or None for a syntax error. Only meaningful if there are no conflicts."""
        actions = self.action.get((state, terminal))
        return actions[0] if actions else None


def build_table(grammar, states, transitions, follow):
    table = ParseTable()

    def add(state, terminal, action):
        cell = table.action.setdefault((state, terminal), [])
        if action not in cell:
            cell.append(action)

    # Arrows: a terminal arrow is a SHIFT, a non-terminal arrow goes in the GOTO part
    for (state, symbol), target in transitions.items():
        if symbol in grammar.nonterminals:
            table.goto[(state, symbol)] = target
        else:
            add(state, symbol, ('s', target))

    # Complete items: REDUCE on FOLLOW (or ACCEPT for rule 0)
    for i, items in enumerate(states):
        for rule_number, dot in sorted(items):
            rule = grammar.rules[rule_number]
            if dot < len(rule.right):
                continue
            if rule_number == 0:
                add(i, '$', ('acc',))
            else:
                for terminal in sorted(follow[rule.left]):
                    add(i, terminal, ('r', rule_number))

    # A cell with more than one action is a conflict
    for (state, symbol), actions in sorted(table.action.items()):
        if len(actions) > 1:
            table.conflicts.append(Conflict(state, symbol, actions))

    return table
