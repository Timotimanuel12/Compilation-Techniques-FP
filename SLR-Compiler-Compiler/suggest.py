# suggest.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  SUGGEST HOW TO FIX A GRAMMAR WITH CONFLICTS
#
#      python suggest.py grammars/ambiguous.txt
#
#  We know five common causes of conflicts, and how to rewrite the rules for each:
#
#      1. useless rules     A -> x | x             remove the double one
#      2. operators         E -> E "+" E           one level for each priority
#      3. dangling else     S -> if S | if S else S     split S in Matched and Unmatched
#      4. twins             A -> id,  B -> id      keep only one of them
#      5. decided too early R -> L                 write L where R was
#
#  We never trust a fix: we BUILD the new grammar, and only keep the fix if there
#  are fewer conflicts than before. We repeat this until there are none left.
#
#  In this file the rules are a dictionary:   name -> list of choices
#      {'E': [['E', '"+"', 'E'], ['id']]}     means    E -> E "+" E | id
#  The first name is the start symbol.
# ══════════════════════════════════════════════════════════════════════════════

from grammar import read_grammar, grammar_from_text, is_name, GrammarError
from builder import build
from limits import MAX_RULES

# The normal order of the operators, from the weakest to the strongest
NORMAL_ORDER = [['"="'], ['"||"'], ['"&&"'], ['"=="', '"!="'], ['"<"', '">"', '"<="', '">="'],
                ['"+"', '"-"'], ['"*"', '"/"', '"%"'], ['"^"', '"**"']]

# These group from the right:  2 ^ 3 ^ 4  means  2 ^ (3 ^ 4)
FROM_THE_RIGHT = ['"="', '"^"', '"**"']


# ──────────────────────────────────────────────────────────────────────────────
#  Helpers
# ──────────────────────────────────────────────────────────────────────────────

def rules_as_dictionary(grammar):
    rules = {}
    for rule in grammar.rules[1:]:                      # skip rule 0 (E' -> E)
        rules.setdefault(rule.left, []).append(list(rule.right))
    return rules


def choice_text(choice):
    return ' '.join(choice) if choice else 'epsilon'


def rules_as_text(rules):
    """The rules the way we write them in a grammar file."""
    width = max(len(name) for name in rules)
    lines = []
    for name, choices in rules.items():
        lines.append(f'{name.ljust(width)} -> ' + ' | '.join(choice_text(choice) for choice in choices))
    return '\n'.join(lines)


def grammar_text(grammar, rules):
    """A whole grammar file: the named tokens of the old grammar, and the new rules."""
    lines = ['# Suggested by suggest.py']
    for name, pattern in grammar.tokens.items():
        if is_name(name):                               # "+" makes its own token, so skip it
            lines.append(f'{name} = {pattern}')
    return '\n'.join(lines) + '\n\n' + rules_as_text(rules) + '\n'


def new_name(grammar, rules, name):
    """Return the name, with a number behind it if it is already used."""
    number = 2
    result = name
    while result in rules or result in grammar.tokens:
        result = f'{name}{number}'
        number += 1
    return result


def replace_rules(rules, name, new_rules):
    """Put new_rules in the place of the rules for one name."""
    result = {}
    for old_name, choices in rules.items():
        if old_name == name:
            result.update(new_rules)
        else:
            result[old_name] = choices
    return result


def without_doubles(choices):
    result = []
    for choice in choices:
        if choice not in result:
            result.append(choice)
    return result


def put_in_place(rules, name):
    """
    Remove a rule, by writing its choices everywhere the name is used.
        S -> R "x"      R -> a | b      becomes      S -> a "x" | b "x"
    Returns None if that is not possible.
    """
    if name == list(rules)[0]:                          # the start symbol must stay
        return None
    if any(name in choice for choice in rules[name]):   # it uses itself: we would never finish
        return None

    result = {}
    for other, choices in rules.items():
        if other == name:
            continue
        result[other] = []
        for choice in choices:
            versions = [[]]
            for symbol in choice:
                options  = rules[name] if symbol == name else [[symbol]]
                versions = [version + option for version in versions for option in options]
                if len(versions) > MAX_RULES:
                    return None                         # the grammar would become too big
            result[other] += versions
    return result


# ──────────────────────────────────────────────────────────────────────────────
#  The fixes. Each one gets the rule that the parser wanted to reduce by.
#  It returns (new rules, explanation), or None if it does not fit this conflict.
# ──────────────────────────────────────────────────────────────────────────────

def fix_useless(grammar, rules, rule, reduced):
    """A -> x | x    (the same choice twice)    or    A -> A    (does nothing)"""
    choices = [choice for choice in without_doubles(rules[rule.left]) if choice != [rule.left]]
    if choices == [] or len(choices) == len(rules[rule.left]):
        return None
    return (replace_rules(rules, rule.left, {rule.left: choices}),
            f'{rule.left} has a choice that is there twice, or that does nothing ({rule.left} -> {rule.left}).\n'
            f'Fix: remove it.')


def operator_levels(operators):
    """Put the operators in levels, from the weakest to the strongest."""
    symbols = []
    for choice in operators:
        symbol = choice_text(choice[1:-1][:1])          # E -> E "+" E: the symbol after the first E
        if symbol not in symbols:
            symbols.append(symbol)

    known = [symbol for level in NORMAL_ORDER for symbol in level]
    if all(symbol in known for symbol in symbols):
        levels = [[symbol for symbol in level if symbol in symbols] for level in NORMAL_ORDER]
        return [level for level in levels if level], 'the normal order in maths and programming'
    return [[symbol] for symbol in symbols], 'the order of your choices, so please check it'


def fix_operators(grammar, rules, rule, reduced):
    """E -> E "+" E | E "*" E | id    becomes    E -> E "+" E1 | E1    E1 -> E1 "*" E2 | E2    E2 -> id"""
    name = rule.left

    # Sometimes the operators have their own rule (E -> E Op E). Then write them in E first.
    for choice in rules[name]:
        if len(choice) == 3 and choice[0] == choice[2] == name != choice[1] and choice[1] in rules:
            rules = put_in_place(rules, choice[1])
            if rules is None:
                return None

    operators = [choice for choice in rules[name] if len(choice) >= 2 and choice[0] == choice[-1] == name]
    others    = [choice for choice in rules[name] if choice not in operators]
    if operators == [] or others == []:
        return None

    levels, reason = operator_levels(operators)

    # One name for each level, and one more for the other choices:  E, E1, E2
    names = [name]
    for number in range(1, len(levels) + 1):
        names.append(new_name(grammar, rules, f'{name}{number}'))

    new_rules = {}
    for i, level in enumerate(levels):
        this, stronger = names[i], names[i + 1]
        new_rules[this] = []
        for choice in operators:
            symbol = choice_text(choice[1:-1][:1])
            if symbol in level:
                if symbol in FROM_THE_RIGHT:
                    new_rules[this].append([stronger] + choice[1:-1] + [this])
                else:
                    new_rules[this].append([this] + choice[1:-1] + [stronger])
        new_rules[this].append([stronger])

    # The strongest level. An E at the edge (like "-" E) must be strong too. An E in the middle
    # (like "(" E ")") can stay: the brackets already show where it starts and ends.
    last = names[-1]
    new_rules[last] = []
    for choice in others:
        choice = list(choice)
        for edge in (0, -1):
            if choice and choice[edge] == name:
                choice[edge] = last
        new_rules[last].append(choice)

    # An example with the operators of this grammar:  (a + b) * c  or  a + (b * c)
    first, second = [' '.join(choice[1:-1]).replace('"', '') for choice in (operators[0], operators[-1])]
    explanation = (f'The rule  {name} -> {choice_text(operators[0])}  has {name} on both sides, so this can be grouped in two ways:\n'
                   f'    (a {first} b) {second} c    or    a {first} (b {second} c)\n')
    if len(levels) > 1:
        order = ',  then  '.join(' '.join(level) for level in levels)
        explanation += (f'Fix: make one level for each priority, from the weakest to the strongest:\n'
                        f'    {order}\n'
                        f'This is {reason}.')
    else:
        explanation += f'Fix: use another name, {names[1]}, on one side. Then there is only one way left.'
    return replace_rules(rules, name, new_rules), explanation


def fix_dangling_else(grammar, rules, rule, reduced):
    """S -> "if" id "then" S | "if" id "then" S "else" S | id"""
    if rule.right == []:
        return None
    name = rule.right[-1]                               # the S at the end
    if name not in rules:
        return None

    # Sometimes the if is in its own rule (Stmt -> IfStmt). Then write it in Stmt first.
    for choice in list(rules[name]):
        if len(choice) == 1 and choice[0] in rules and choice[0] != name:
            if any(c and c[-1] == name for c in rules[choice[0]]):
                rules = put_in_place(rules, choice[0])
                if rules is None:
                    return None

    # Find the long version (with else): it starts with the whole short version (without else)
    short = rule.right
    longs = [c for c in rules[name] if len(c) > len(short) + 1 and c[:len(short)] == short and c[-1] == name]
    if short not in rules[name] or len(longs) != 1:
        return None
    middle = longs[0][len(short):-1]                    # the "else"

    matched   = new_name(grammar, rules, 'Matched')
    unmatched = new_name(grammar, rules, 'Unmatched')
    start     = short[:-1]                              # "if" id "then"

    matched_choices   = [start + [matched] + middle + [matched]]
    unmatched_choices = [start + [name], start + [matched] + middle + [unmatched]]
    for choice in rules[name]:
        if choice == short or choice == longs[0]:
            continue
        if choice and choice[-1] == name:               # e.g.  while ... S   : S can be both kinds
            matched_choices.append(choice[:-1] + [matched])
            unmatched_choices.append(choice[:-1] + [unmatched])
        else:
            matched_choices.append(choice)

    new_rules = {name: [[matched], [unmatched]], matched: matched_choices, unmatched: unmatched_choices}
    word = choice_text(middle[:1])
    return (replace_rules(rules, name, new_rules),
            f'With two ifs and one {word}, the {word} could belong to both ifs (the "dangling else").\n'
            f'Fix: give every {word} to the closest if. {matched} = every if has its {word},\n'
            f'{unmatched} = some if has no {word}.')


def fix_twins(grammar, rules, rule, reduced):
    """A -> id    and    B -> id"""
    for other in reduced:
        if other.left == rule.left or other.left not in rules or rules[other.left] != rules[rule.left]:
            continue
        keep, remove = [name for name in rules if name in (rule.left, other.left)]      # keep the first one

        result = {}
        for name, choices in rules.items():
            if name != remove:
                new_choices  = [[keep if symbol == remove else symbol for symbol in choice] for choice in choices]
                result[name] = without_doubles(new_choices)
        return (result,
                f'{keep} and {remove} are made of exactly the same things, so nobody can tell them apart.\n'
                f'Fix: use {keep} everywhere, and remove {remove}.')
    return None


def fix_too_early(grammar, rules, rule, reduced):
    """R -> L"""
    result = put_in_place(rules, rule.left)
    if result is None:
        return None
    return (result,
            f'The parser must decide too early if it has a complete {rule.left}.\n'
            f'Fix: remove {rule.left}, and write what it is made of in the other rules. Now there is nothing to decide.')


# The order is important: fix_too_early fits almost everything, so it is the last one to try
FIXES = [fix_useless, fix_operators, fix_dangling_else, fix_twins, fix_too_early]


# ──────────────────────────────────────────────────────────────────────────────
#  Trying the fixes
# ──────────────────────────────────────────────────────────────────────────────

class Suggestion:
    def __init__(self):
        self.steps          = []        # the explanation of every fix we used
        self.text           = None      # the new grammar, as the text of a grammar file (None = no idea)
        self.rules          = None      # only its rules, for printing
        self.conflicts_left = 0


def rules_to_reduce(grammar, built):
    """All the rules that the parser wanted to reduce by, in the cells with a conflict."""
    result = []
    for conflict in built.table.conflicts:
        for action in conflict.actions:
            if action[0] == 'r' and grammar.rules[action[1]] not in result:
                result.append(grammar.rules[action[1]])
    return result


def find_better(grammar, built):
    """Try every fix. Return the first one that gives fewer conflicts, or None."""
    rules   = rules_as_dictionary(grammar)
    reduced = rules_to_reduce(grammar, built)

    for fix in FIXES:
        for rule in reduced:
            answer = fix(grammar, rules, rule, reduced)
            if answer is None:
                continue
            new_rules, explanation = answer
            text = grammar_text(grammar, new_rules)
            try:
                new_grammar = grammar_from_text(text)
                new_built   = build(new_grammar)
            except GrammarError:                        # e.g. the new grammar is too big
                continue
            if len(new_built.table.conflicts) < len(built.table.conflicts):
                return new_grammar, new_built, new_rules, text, explanation
    return None


def suggest(grammar, built):
    """Look for a better grammar. Every round has fewer conflicts, so this always stops."""
    suggestion = Suggestion()
    while built.table.conflicts:
        better = find_better(grammar, built)
        if better is None:
            break
        grammar, built, suggestion.rules, suggestion.text, explanation = better
        suggestion.steps.append(explanation)

    suggestion.conflicts_left = len(built.table.conflicts)
    return suggestion


def print_tips():
    print('Things you can try yourself:')
    print('  - Look at the state with the conflict: which two rules are fighting?')
    print('  - Can one sentence have two meanings? Then change the rules so that only one is left.')
    print('  - Add a symbol that shows where something ends, like  ";"  or  "end"  or  "}".')


def print_suggestion(suggestion):
    if suggestion.text is None:
        print("I don't know an automatic fix for this grammar.")
        print_tips()
        return

    for number, step in enumerate(suggestion.steps, start=1):
        print(f'{number}. ' + step.replace('\n', '\n   '))
        print()
    print('The new rules:')
    print()
    for line in rules_as_text(suggestion.rules).split('\n'):
        print('   ' + line)
    print()
    if suggestion.conflicts_left == 0:
        print('I built this grammar to check it: it is SLR(1), with no conflicts.')
    else:
        print(f'This is better, but not finished: {suggestion.conflicts_left} conflict(s) left.')
        print_tips()


# Run this file directly to try it:   python suggest.py grammars/ambiguous.txt
if __name__ == '__main__':
    import os
    import sys

    this_folder  = os.path.dirname(os.path.abspath(__file__))
    grammar_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(this_folder, 'grammars', 'ambiguous.txt')

    try:
        grammar = read_grammar(grammar_path)
        built   = build(grammar)
        if built.table.conflicts:
            print_suggestion(suggest(grammar, built))
        else:
            print('This grammar is SLR(1) already, so there is nothing to fix.')
    except FileNotFoundError:
        print("Can't find the file:", grammar_path)
    except GrammarError as error:
        print('Grammar error:', error)
