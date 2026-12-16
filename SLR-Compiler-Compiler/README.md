# SLR(1) Compiler-Compiler

This is a project for the **Compilation Techniques** course.

A **compiler-compiler** (also called a **parser generator**) is a program that **makes parsers**.
You give it a **grammar**, and it gives you back a **parser** for that grammar.
Famous examples are *yacc* and *bison*.

This one builds **SLR(1)** parsers. SLR(1) is a kind of **LR** parsing: it reads the input from left to right
and builds the tree from the bottom up (from the leaves to the root).


## How it works

```
 grammar file ──► 1. read the grammar
                  2. make a lexer from the token patterns
                  3. compute FIRST and FOLLOW sets
                  4. build the LR(0) automaton (the states)
                  5. build the SLR(1) parse table, and report conflicts
                                │
 input text ────────────────────┴──► 6. parse with the table ──► parse tree
```

1. **Read the grammar:** read the token patterns and the rules from a text file.
2. **Lexer:** use the token patterns (regular expressions) to split input text into tokens.
3. **FIRST and FOLLOW:** for each rule, work out which tokens can start it and which tokens can come after it.
4. **LR(0) automaton:** build all the "states" the parser can be in, and the arrows between them.
5. **SLR(1) table:** turn the automaton into a table that says what to do (shift, reduce, accept or error)
   for every state and every token. FOLLOW sets are used to decide when to reduce.
   If a cell needs two actions at once, that is a **conflict**, and the grammar is not SLR(1).
   The tool then **suggests how to fix the grammar** (see below).
6. **Parse:** use the table and a stack to read the input and build the parse tree.


## Grammar file format

Grammar files are plain text. See the `grammars/` folder for examples.

```
# Lines starting with # are comments

# Tokens:  NAME = regular expression
id  = [a-zA-Z_][a-zA-Z0-9_]*
num = [0-9]+

# Rules:  Left -> choice | choice | ...
E -> E "+" T | T
T -> T "*" F | F
F -> "(" E ")" | id | num
```

- A line with `=` defines a **token** using a regular expression.
- A line with `->` defines a **rule**. Use `|` to separate the choices.
- Text in quotes, like `"+"`, is an exact symbol. It becomes a token automatically.
- Write `epsilon` for an empty choice (the rule can be nothing).
- The left side of the **first rule** is the **start symbol**.
- Spaces in the input are skipped automatically.
- Left recursion (like `E -> E "+" T`) is **allowed**. LR parsers handle it without any rewriting.
- A token pattern can't contain `->`, because that line would be read as a rule.


## Size limits

A very big grammar would make a very big parse table, so the tool refuses it with a clear message.

| Limit | Value |
|---|---|
| Rules (each choice after `\|` counts as one) | 50 |
| Symbols on the right side of one rule | 10 |
| LR(0) states | 300 |

You can change these numbers in `limits.py`.


## Example grammars

| File | What it shows | Result |
|---|---|---|
| `grammars/expr.txt` | Maths expressions. It is **not LR(0)**, but FOLLOW sets fix the conflict. | SLR(1), 13 states |
| `grammars/list.txt` | Lists like `[a, b, c]`. Shows how to use `epsilon`. | SLR(1), 10 states |
| `grammars/mini_lang.txt` | A small programming language with about 50 rules. Tests the size limit. | SLR(1), 82 states |
| `grammars/not_slr.txt` | A classic textbook grammar (assignments with pointers). | shift/reduce conflict |
| `grammars/dangling_else.txt` | The "dangling else" problem. The grammar is ambiguous. | shift/reduce conflict |
| `grammars/ambiguous.txt` | Expressions with no operator precedence. The grammar is ambiguous. | shift/reduce conflicts |
| `grammars/reduce_reduce.txt` | Two rule names with the same right side. | reduce/reduce conflict |


## Suggestions

If a grammar has conflicts, `suggest.py` looks for a way to rewrite the rules. It knows five common causes:

| Cause | Example | Fix |
|---|---|---|
| A useless rule | `A -> x \| x` | Remove it |
| Operators without priority | `E -> E "+" E \| E "*" E` | One level for each priority |
| Dangling else | `grammars/dangling_else.txt` | Split the rule in `Matched` and `Unmatched` |
| Twins | `A -> id` and `B -> id` | Keep only one of them |
| Decided too early | `R -> L` | Remove `R`, and write what it is made of in the other rules |

Every fix is tested by building the new grammar. It is only used if there are fewer conflicts than before.
It does not know a fix for every grammar. Then it says so, and gives some tips.

Always read the suggestion before you use it: it makes the grammar SLR(1), but only you know
what your language should **mean** (for example, which operator goes first).


## Tests

Run them from this folder after changing anything:

```
python -m unittest -v
```

They check every grammar in `grammars/`, some correct and wrong inputs, mistakes in grammar files,
the size limits and the suggestions.
If you add a grammar, add it to `EXPECTED` in `test_slr.py`.


## Progress

- [x] Project set up
- [x] Step 1: read the grammar file (`grammar.py`). Try it: `python grammar.py grammars/expr.txt`
- [x] Step 2: lexer from token patterns (`lexer.py`). Try it: `python lexer.py grammars/expr.txt "2 + 3 * (x + 1)"`
- [x] Step 3: FIRST and FOLLOW sets (`first_follow.py`). Try it: `python first_follow.py grammars/expr.txt`
- [x] Step 4: LR(0) automaton
- [x] Step 5: SLR(1) table and conflict detection
- [x] Step 6: parse input and build the parse tree (`parser.py`). Try it: `python parser.py grammars/expr.txt "2 + 3 * x"`
- [x] `main.py`: run everything from the command line. Try it: `python main.py grammars/expr.txt "2 + 3 * x"`
  (leave out the input text to only build the parser: `python main.py grammars/not_slr.txt`)
- [x] Step 7: write the parser to its own file, which runs without this project (`generate.py`).
  Try it: `python generate.py grammars/expr.txt expr_parser.py`, then `python expr_parser.py "2 + 3 * x"`
- [x] Automated tests (`test_slr.py`)
- [x] Very long inputs: the parse tree is printed without recursion
- [ ] Report and demo video
- [x] Extra: a window (a small IDE) to edit the grammar and see the errors, sets, states, table and tree (`ide.py`).
  Try it: `python ide.py`
- [x] Extra: suggestions to fix a grammar with conflicts (`suggest.py`). Try it: `python suggest.py grammars/ambiguous.txt`
- [ ] Extra (if there is time): LR(1)
