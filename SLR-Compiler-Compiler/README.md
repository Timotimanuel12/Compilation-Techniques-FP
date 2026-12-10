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


## Example grammars

| File | What it shows |
|---|---|
| `grammars/expr.txt` | Maths expressions. It is **not LR(0)**, but it **is SLR(1)**: FOLLOW sets fix the conflict. |
| `grammars/list.txt` | Lists like `[a, b, c]`. Shows how to use `epsilon`. |
| `grammars/not_slr.txt` | A classic textbook grammar that is **not SLR(1)**. The tool should report a conflict. |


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
- [ ] Extra: `tkinter` window to show the sets, states, table and tree
- [ ] Extra (if there is time): LR(1)
