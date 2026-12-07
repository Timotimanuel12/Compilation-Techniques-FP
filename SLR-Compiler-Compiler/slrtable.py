# table.py -- STEP 5: SLR(1) parse table + conflict detection
from automaton import item_str


def describe(a):
    if a[0] == 's':
        return f's{a[1]}'
    if a[0] == 'r':
        return f'r{a[1]}'
    return 'acc'


def build_table(g, states, trans, follow):
    """Returns (action, goto_table, conflicts).
    action[(state, terminal)] = ('s', n) | ('r', rule) | ('acc',)
    goto_table[(state, nonterminal)] = n"""
    nts = set(g.nonterminals) | {g.start + "'"}
    action, goto_t, conflicts = {}, {}, []

    def put(state, sym, act):
        old = action.get((state, sym))
        if old is None:
            action[(state, sym)] = act
        elif old != act:
            kind = 'shift/reduce' if 's' in (old[0], act[0]) else 'reduce/reduce'
            conflicts.append((state, sym, kind, old, act))

    for (st, sym), to in trans.items():
        if sym in nts:
            goto_t[(st, sym)] = to
        else:
            put(st, sym, ('s', to))

    for i, items in enumerate(states):
        for rn, dot in sorted(items):
            r = g.rules[rn]
            if dot == len(r.right):
                if rn == 0:
                    put(i, '$', ('acc',))
                else:
                    for t in sorted(follow[r.left]):
                        put(i, t, ('r', rn))
    return action, goto_t, conflicts


def format_conflict(g, states, c):
    state, sym, kind, a, b = c
    lines = [f'  {kind} conflict in state {state} on {sym}: {describe(a)} vs {describe(b)}']
    for it in sorted(states[state]):
        lines.append(f'      {item_str(g, it)}')
    return '\n'.join(lines)
