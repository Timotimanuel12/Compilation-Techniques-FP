# automaton.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  STEP 4 — THE LR(0) AUTOMATON
#
#  An ITEM is a rule with a dot showing how much of it the parser has seen:
#        E -> E . "+" T       "I have seen E, and now I expect + T"
#  Here an item is written as a pair (rule number, dot position).
#
#  A STATE is a set of items (the parser could be in any one of those situations).
#  We start from  E' -> . E  and keep following symbols until no new state appears.
#
#  The result is a list of states and the arrows between them.
# ══════════════════════════════════════════════════════════════════════════════

from limits import check_state_limit


def item_text(grammar, item):
    """An item as text:  E -> E . "+" T"""
    rule_number, dot = item
    rule  = grammar.rules[rule_number]
    right = list(rule.right)
    right.insert(dot, '.')
    return f"{rule.left} -> {' '.join(right)}"


def closure(grammar, items):
    """
    If the dot is in front of a non-terminal (E -> a . T b), the parser also
    expects to see T next, so add  T -> . (every choice of T)  to the state.
    Keep going until nothing new is added.
    """
    result = set(items)
    work   = list(items)

    while work:
        rule_number, dot = work.pop()
        right = grammar.rules[rule_number].right
        if dot < len(right) and right[dot] in grammar.nonterminals:
            for rule in grammar.rules:
                if rule.left == right[dot] and (rule.number, 0) not in result:
                    result.add((rule.number, 0))
                    work.append((rule.number, 0))

    return frozenset(result)


def goto(grammar, items, symbol):
    """Move the dot over `symbol` in every item that expects it. None if no item does."""
    moved = set()
    for rule_number, dot in items:
        right = grammar.rules[rule_number].right
        if dot < len(right) and right[dot] == symbol:
            moved.add((rule_number, dot + 1))
    return closure(grammar, moved) if moved else None


def build_automaton(grammar):
    """
    Returns (states, transitions)
        states:      list of states (each is a frozenset of items), state 0 is the start
        transitions: dict  (state number, symbol) -> state number
    """
    start  = closure(grammar, {(0, 0)})
    states = [start]
    number = {start: 0}             # state -> its number, to recognise a state we already have
    transitions = {}

    i = 0
    while i < len(states):
        # Which symbols come right after a dot in this state?
        symbols = []
        for rule_number, dot in sorted(states[i]):
            right = grammar.rules[rule_number].right
            if dot < len(right) and right[dot] not in symbols:
                symbols.append(right[dot])

        for symbol in symbols:
            target = goto(grammar, states[i], symbol)
            if target not in number:
                number[target] = len(states)
                states.append(target)
                check_state_limit(len(states))          # stop early if it gets too big
            transitions[(i, symbol)] = number[target]
        i += 1

    return states, transitions
