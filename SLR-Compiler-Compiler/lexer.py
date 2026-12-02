# lexer.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  STEP 2 — THE LEXER
#
#  Cuts the input text into tokens, using the token patterns from the grammar.
#      "2 + x * 3"   →   num:2  "+"  id:x  "*"  num:3  $
#
#  Try it:   python lexer.py grammars/expr.txt "2 + 3 * (x + 1)"
# ══════════════════════════════════════════════════════════════════════════════

import re

from grammar import read_grammar, GrammarError


class LexError(Exception):
    """The input has a character that no token pattern matches, e.g. '$' in  2 + $"""
    pass


class Token:
    def __init__(self, kind, text, line, column):
        self.kind   = kind      # which terminal it is, e.g. 'num' or '"+"'  ('$' = end of input)
        self.text   = text      # the actual text from the input, e.g. '42'
        self.line   = line      # where it is in the input (for error messages)
        self.column = column

    def __repr__(self):
        # "+" is always the text +, so there is no need to show the text.
        # But for id or num, show WHICH one: id:x, num:42
        if self.kind.startswith('"') or self.kind == '$':
            return self.kind
        return f'{self.kind}:{self.text}'


def line_and_column(text, pos):
    """Turn a position in the text (0, 1, 2, ...) into a line and column, both starting at 1."""
    line   = text.count('\n', 0, pos) + 1           # count the new lines before pos
    column = pos - text.rfind('\n', 0, pos)         # distance from the last new line
    return line, column


def tokenize(grammar, text):
    """Cut the text into a list of Tokens. The last token is always $ (end of input)."""

    # Turn each pattern into a ready-to-use regex once, instead of again for every token
    patterns = {}
    for kind, pattern in grammar.tokens.items():
        patterns[kind] = re.compile(pattern)

    tokens = []
    pos    = 0                  # where we are in the text

    while pos < len(text):

        # Skip spaces, tabs and new lines
        if text[pos].isspace():
            pos += 1
            continue

        # Try EVERY token pattern at this position, and keep the LONGEST match.
        # If two matches are equally long, an exact symbol like "if" wins over
        # a general pattern like id.
        best_kind = None
        best_text = ''

        for kind, regex in patterns.items():
            match = regex.match(text, pos)          # does this pattern match, starting at pos?
            if match is None:
                continue
            found = match.group()                   # the text it matched

            longer   = len(found) > len(best_text)
            tie_wins = len(found) == len(best_text) and kind.startswith('"')
            if longer or tie_wins:
                best_kind = kind
                best_text = found

        # No pattern matched here: this character is not allowed
        if best_kind is None:
            line, column = line_and_column(text, pos)
            raise LexError(f"Line {line}, column {column}: unexpected character '{text[pos]}'")

        line, column = line_and_column(text, pos)
        tokens.append(Token(best_kind, best_text, line, column))
        pos += len(best_text)                       # jump past the token we just found

    # Add the end marker $, so the parser knows the input is finished
    line, column = line_and_column(text, pos)
    tokens.append(Token('$', '', line, column))
    return tokens


# Run this file directly to try it:
#   python lexer.py grammars/expr.txt "2 + 3 * (x + 1)"
if __name__ == '__main__':
    import os
    import sys

    # Defaults, so the Run button in VS Code works without typing anything
    this_folder = os.path.dirname(os.path.abspath(__file__))
    grammar_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(this_folder, 'grammars', 'expr.txt')
    text         = sys.argv[2] if len(sys.argv) > 2 else '2 + 3 * (x + 1)'

    try:
        grammar = read_grammar(grammar_path)
        tokens  = tokenize(grammar, text)
        print('Input: ', text)
        print('Tokens:', '  '.join(str(token) for token in tokens))
    except FileNotFoundError:
        print("Can't find the file:", grammar_path)
    except GrammarError as error:
        print('Grammar error:', error)
    except LexError as error:
        print('Lexer error:', error)
