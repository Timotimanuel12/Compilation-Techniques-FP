# test_slr.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  AUTOMATED TESTS
#
#  Run them after changing anything, from this folder:
#      python -m unittest -v
#
#  They only use unittest, which comes with Python.
# ══════════════════════════════════════════════════════════════════════════════

import io
import os
import unittest
from contextlib import redirect_stdout

from grammar import read_grammar, grammar_from_text, GrammarError
from lexer import tokenize, LexError
from builder import build
from limits import LimitError
from parser import parse, print_tree, ParseError
from suggest import suggest


GRAMMARS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'grammars')

# file name -> (number of LR(0) states, conflicts as (token, kind))
EXPECTED = {
    'expr.txt':          (13, []),
    'list.txt':          (10, []),
    'mini_lang.txt':     (82, []),
    'not_slr.txt':       (10, [('"="', 'shift/reduce')]),
    'dangling_else.txt': ( 9, [('"else"', 'shift/reduce')]),
    'ambiguous.txt':     (11, [('"*"', 'shift/reduce'), ('"*"', 'shift/reduce'),
                               ('"+"', 'shift/reduce'), ('"+"', 'shift/reduce')]),
    'reduce_reduce.txt': ( 7, [('"x"', 'reduce/reduce')]),
}


def load(name):
    """Read an example grammar and build its table."""
    grammar = read_grammar(os.path.join(GRAMMARS, name))
    return grammar, build(grammar)


def parse_text(name, text):
    """Parse the text with an example grammar and return the tree."""
    grammar, built = load(name)
    tree, steps = parse(grammar, built.table, tokenize(grammar, text))
    return tree


def leaves(tree):
    """The token texts of the tree, from left to right."""
    result = []
    work = [tree]
    while work:
        node = work.pop()
        if node.text is not None:
            result.append(node.text)
        work.extend(reversed(node.children))
    return result


def printed(tree):
    """What print_tree shows, as a list of lines."""
    output = io.StringIO()
    with redirect_stdout(output):
        print_tree(tree)
    return output.getvalue().splitlines()


class TestExampleGrammars(unittest.TestCase):

    def test_every_grammar_file_is_tested(self):
        self.assertEqual(sorted(os.listdir(GRAMMARS)), sorted(EXPECTED))

    def test_states_and_conflicts(self):
        for name, (states, conflicts) in EXPECTED.items():
            with self.subTest(grammar=name):
                grammar, built = load(name)
                found = sorted((c.symbol, c.kind) for c in built.table.conflicts)
                self.assertEqual(len(built.states), states)
                self.assertEqual(found, sorted(conflicts))

    def test_first_and_follow(self):
        grammar, built = load('expr.txt')
        self.assertEqual(built.first['E'],  {'"("', 'id', 'num'})
        self.assertEqual(built.follow['E'], {'"+"', '")"', '$'})
        self.assertEqual(built.follow['T'], {'"+"', '"*"', '")"', '$'})


class TestGoodInput(unittest.TestCase):

    def test_expression(self):
        tree = parse_text('expr.txt', '2 + 3 * (x + 1)')
        self.assertEqual(tree.symbol, 'E')
        self.assertEqual(leaves(tree), ['2', '+', '3', '*', '(', 'x', '+', '1', ')'])

    def test_multiplication_is_lower_in_the_tree(self):
        tree = parse_text('expr.txt', '2 + 3 * x')
        self.assertEqual([child.symbol for child in tree.children], ['E', '"+"', 'T'])
        self.assertEqual(leaves(tree.children[2]), ['3', '*', 'x'])

    def test_lists(self):
        for text in ['[]', '[a]', '[a, b, c]']:
            with self.subTest(text=text):
                self.assertEqual(''.join(leaves(parse_text('list.txt', text))), text.replace(' ', ''))

    def test_small_program(self):
        program = 'var x = 1; while (x < 10) { x = x + 1; print(f(x, 2)); }'
        self.assertEqual(parse_text('mini_lang.txt', program).symbol, 'Program')

    def test_printed_tree(self):
        self.assertEqual(printed(parse_text('list.txt', '[a]')), [
            'List',
            '   "["',
            '   Items',
            '      id: a',
            '      More',
            '         epsilon',
            '   "]"',
        ])

    def test_very_long_input(self):
        # a left-recursive rule makes a tree as deep as the number of terms
        text = ' + '.join(['1'] * 2000)
        lines = printed(parse_text('expr.txt', text))
        self.assertEqual(sum(line.strip() == 'num: 1' for line in lines), 2000)


class TestBadInput(unittest.TestCase):

    def test_syntax_errors(self):
        cases = [('expr.txt', '2 + * 3', "column 5: unexpected '*'"),
                 ('expr.txt', '2 +',     'unexpected end of the input'),
                 ('expr.txt', '',        'unexpected end of the input'),
                 ('expr.txt', '(2',      'unexpected end of the input'),
                 ('list.txt', '[a,]',    "unexpected ']'")]
        for name, text, message in cases:
            with self.subTest(text=text):
                with self.assertRaises(ParseError) as raised:
                    parse_text(name, text)
                self.assertIn(message, str(raised.exception))

    def test_unknown_character(self):
        with self.assertRaises(LexError):
            parse_text('expr.txt', '2 + ?')


class TestBadGrammar(unittest.TestCase):

    def test_mistakes_in_the_grammar_file(self):
        cases = ['',                        # no rules
                 'S -> x',                  # x is not a rule or a token
                 'S -> "a" |',              # empty choice
                 'S -> "a" epsilon',        # epsilon with other symbols
                 'num = [0-9\nS -> num',    # broken regular expression
                 'S "a"']                   # no '->' and no '='
        for text in cases:
            with self.subTest(grammar=text):
                with self.assertRaises(GrammarError):
                    grammar_from_text(text)

    def test_too_many_rules(self):
        text = 'S -> ' + ' | '.join(f'"t{i}"' for i in range(51))
        with self.assertRaises(LimitError):
            build(grammar_from_text(text))

    def test_right_side_too_long(self):
        with self.assertRaises(LimitError):
            build(grammar_from_text('S -> ' + '"a" ' * 11))

    def test_too_many_states(self):
        # 40 rules of 10 symbols, each starting differently: far more than 300 states
        text = '\n'.join(f'S -> "t{i}"' + ' "a"' * 9 for i in range(40))
        with self.assertRaises(LimitError):
            build(grammar_from_text(text))


class TestSuggestions(unittest.TestCase):

    def fixed(self, name):
        """Use the suggestion for an example grammar. Returns the new grammar and its table."""
        suggestion = suggest(*load(name))
        self.assertEqual(suggestion.conflicts_left, 0)
        grammar = grammar_from_text(suggestion.text)
        return grammar, build(grammar)

    def test_suggestions_remove_all_conflicts(self):
        examples = {'ambiguous.txt':     '(1 + 2) * x',
                    'dangling_else.txt': 'if a then if b then c else d',
                    'not_slr.txt':       '*p = q',
                    'reduce_reduce.txt': 'a x'}
        for name, text in examples.items():
            with self.subTest(grammar=name):
                grammar, built = self.fixed(name)
                self.assertEqual(built.table.conflicts, [])
                parse(grammar, built.table, tokenize(grammar, text))        # must not give an error

    def test_multiplication_goes_first(self):
        grammar, built = self.fixed('ambiguous.txt')
        tree, steps = parse(grammar, built.table, tokenize(grammar, '1 * 2 + 3 * 4'))
        self.assertEqual([''.join(leaves(child)) for child in tree.children], ['1*2', '+', '3*4'])

    def test_no_idea(self):
        # palindromes: no SLR(1) grammar exists for these
        grammar = grammar_from_text('S -> "a" S "a" | "b" S "b" | "a" | "b"')
        self.assertIsNone(suggest(grammar, build(grammar)).text)


if __name__ == '__main__':
    unittest.main()
