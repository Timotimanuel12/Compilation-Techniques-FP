# grammar.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  STEP 1 — READ THE GRAMMAR FILE
#
#  Turns the TEXT of a grammar file into DATA that the other steps can use:
#    - the token patterns     (id = [a-zA-Z_]... )
#    - the rules, numbered    (1. E -> E "+" T,  2. E -> T, ...)
#    - the start symbol, the non-terminals and the terminals
#
#  Try it:   python grammar.py grammars/expr.txt
# ══════════════════════════════════════════════════════════════════════════════

import re


class GrammarError(Exception):
    """A mistake in the grammar file, e.g. a rule without '->'."""
    pass


class Rule:
    """
    ONE choice of a grammar rule.
    The line  E -> E "+" T | T  becomes TWO Rules:
        1. E -> E "+" T
        2. E -> T
    """
    def __init__(self, number, left, right):
        self.number = number    # used by the parse table later: "reduce by rule 2"
        self.left   = left      # the name on the left of '->', e.g. 'E'
        self.right  = right     # the symbols on the right, e.g. ['E', '"+"', 'T']
                                # an empty list [] means epsilon (nothing)

    def __repr__(self):
        right = ' '.join(self.right) if self.right else 'epsilon'
        return f'{self.number}. {self.left} -> {right}'


class Grammar:
    def __init__(self):
        self.tokens       = {}      # token name → regular expression, e.g. 'num' → '[0-9]+'
        self.rules        = []      # list of Rule objects, numbered 0, 1, 2, ...
        self.start        = None    # the start symbol, e.g. 'E'
        self.nonterminals = []      # names on the left of '->', e.g. ['E', 'T', 'F']
        self.terminals    = []      # tokens used in the rules, e.g. ['"+"', 'id', 'num']

    def show(self):
        """Print the grammar in a readable way."""
        print('Start symbol: ', self.start)
        print('Non-terminals:', ', '.join(self.nonterminals))
        print('Terminals:    ', ', '.join(self.terminals))
        print()
        print('Token patterns:')
        for name, pattern in self.tokens.items():
            print(f'   {name:<8} {pattern}')
        print()
        print('Rules:')
        for rule in self.rules:
            print('  ', rule)


# ──────────────────────────────────────────────────────────────────────────────
#  Helpers
# ──────────────────────────────────────────────────────────────────────────────

def is_name(text):
    """A name is letters, digits and _, and does not start with a digit."""
    return re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', text) is not None


def split_choices(right, line_no):
    """
    Split the right side of a rule into its choices.
        'E "+" T | T'      →   [['E', '"+"', 'T'], ['T']]
        'id More | epsilon' →  [['id', 'More'], []]
    """
    # The symbols are either "quoted text" or any group of non-space characters
    symbols = re.findall(r'"[^"]*"|\S+', right)

    choices = [[]]
    for symbol in symbols:
        if symbol == '|':
            choices.append([])              # '|' starts a new choice
        else:
            choices[-1].append(symbol)

    for i in range(len(choices)):
        if choices[i] == []:
            raise GrammarError(f'Line {line_no}: a choice is empty (write epsilon for an empty choice)')
        if choices[i] == ['epsilon']:
            choices[i] = []                 # epsilon means "nothing", so: an empty list
        elif 'epsilon' in choices[i]:
            raise GrammarError(f'Line {line_no}: epsilon must be on its own in a choice')

    return choices


# ──────────────────────────────────────────────────────────────────────────────
#  Reading the grammar
# ──────────────────────────────────────────────────────────────────────────────

def read_grammar(path):
    """Read a grammar file and return a Grammar."""
    with open(path, encoding='utf-8') as f:
        return grammar_from_text(f.read())


def grammar_from_text(text):
    grammar   = Grammar()
    raw_rules = []          # (line number, left side, choices), numbered later

    # ── Part 1: go through the file line by line ──────────────────────────────
    for line_no, line in enumerate(text.splitlines(), start=1):
        line = line.strip()

        # Skip empty lines and comments
        if line == '' or line.startswith('#'):
            continue

        # A rule:   E -> E "+" T | T
        if '->' in line:
            left, right = line.split('->', 1)
            left = left.strip()
            if not is_name(left):
                raise GrammarError(f'Line {line_no}: the left side of "->" must be one name, not "{left}"')
            raw_rules.append((line_no, left, split_choices(right, line_no)))

        # A token:  num = [0-9]+
        elif '=' in line:
            name, pattern = line.split('=', 1)
            name, pattern = name.strip(), pattern.strip()
            if not is_name(name):
                raise GrammarError(f'Line {line_no}: a token name must be one word, not "{name}"')
            if pattern == '':
                raise GrammarError(f'Line {line_no}: the token "{name}" has no pattern')
            try:
                re.compile(pattern)         # check that it is a valid regular expression
            except re.error as e:
                raise GrammarError(f'Line {line_no}: the pattern for "{name}" is not valid ({e})')
            grammar.tokens[name] = pattern

        else:
            raise GrammarError(f'Line {line_no}: expected "->" (a rule) or "=" (a token)')

    if raw_rules == []:
        raise GrammarError('The grammar has no rules (lines with "->")')

    # ── Part 2: the non-terminals are the names on the left of '->' ──────────
    for line_no, left, choices in raw_rules:
        if left not in grammar.nonterminals:
            grammar.nonterminals.append(left)

    # The left side of the FIRST rule is the start symbol
    grammar.start = raw_rules[0][1]

    # ── Part 3: number the rules, one choice each ────────────────────────────
    # Rule 0 is an extra start rule, e.g.  E' -> E . When the parser uses it,
    # the whole input has been read correctly. Every LR parser adds this rule.
    grammar.rules.append(Rule(0, grammar.start + "'", [grammar.start]))

    for line_no, left, choices in raw_rules:
        for choice in choices:

            # Check every symbol: it must be a rule name or a token
            for symbol in choice:
                if symbol in grammar.nonterminals:
                    continue                                # a rule name: fine

                if symbol.startswith('"'):                  # an exact symbol like "+"
                    if len(symbol) < 3 or not symbol.endswith('"'):
                        raise GrammarError(f'Line {line_no}: bad quoted symbol {symbol}')
                    # It becomes a token automatically: "+" gets the pattern \+
                    grammar.tokens[symbol] = re.escape(symbol[1:-1])

                elif symbol not in grammar.tokens:
                    raise GrammarError(f'Line {line_no}: unknown symbol "{symbol}" '
                                       f'(it is not a rule or a token)')

                if symbol not in grammar.terminals:
                    grammar.terminals.append(symbol)

            grammar.rules.append(Rule(len(grammar.rules), left, choice))

    return grammar


# Run this file directly to see a grammar:   python grammar.py grammars/expr.txt
if __name__ == '__main__':
    import os
    import sys

    # Default: grammars/expr.txt in the same folder as this file,
    # so it works no matter which folder you run it from (e.g. VS Code's Run button)
    this_folder = os.path.dirname(os.path.abspath(__file__))
    default     = os.path.join(this_folder, 'grammars', 'expr.txt')

    path = sys.argv[1] if len(sys.argv) > 1 else default
    try:
        read_grammar(path).show()
    except FileNotFoundError:
        print("Can't find the file:", path)
    except GrammarError as error:
        print('Grammar error:', error)
