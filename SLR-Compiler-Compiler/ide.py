# ide.py
#
# ══════════════════════════════════════════════════════════════════════════════
#  THE WINDOW (a small IDE for grammars)
#
#      python ide.py
#
#  Left:    edit the grammar and the input text
#  Right:   the results (the sets, states, table, tokens, steps and the tree)
#  Bottom:  the problems. Click one to jump to it.
#
#  If the grammar has conflicts, the Suggestion tab says how to fix them, and the
#  "Use suggestion" button puts the new rules in the editor (Ctrl+Z to undo).
#
#  Everything is checked again shortly after you stop typing.
#
#  This file only SHOWS things. All the real work is done by the other files:
#      grammar_from_text, build, suggest, tokenize and parse.
#  It uses tkinter, which comes with Python.
# ══════════════════════════════════════════════════════════════════════════════

import io
import os
import re
import tkinter as tk
from contextlib import redirect_stdout
from tkinter import filedialog, font, messagebox, ttk

from grammar import grammar_from_text, GrammarError
from lexer import tokenize, LexError
from builder import build
from parser import parse, print_steps, ParseError
from main import print_first_follow, print_states, print_table, describe
from suggest import suggest, print_suggestion
from generate import make_parser_code, is_safe_to_write

GRAMMAR_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'grammars')

# The input text to start with, for each example grammar
EXAMPLE_INPUT = {
    'expr.txt':          '2 + 3 * x',
    'list.txt':          '[a, b, c]',
    'mini_lang.txt':     'var x = 1;\nif (x < 10) {\n    print(x);\n}',

    # These have conflicts, so this is only parsed after using the suggestion
    'ambiguous.txt':     '1 + 2 * 3',
    'dangling_else.txt': 'if a then if b then c else d',
    'not_slr.txt':       '*p = q',
    'reduce_reduce.txt': 'a x',
}

WAIT_MS    = 400        # check again this long after the last key press
MAX_TOKENS = 300        # a longer input would make the window slow (main.py has no limit)

TABS = ['Grammar', 'FIRST & FOLLOW', 'States', 'Table', 'Suggestion', 'Tokens', 'Steps']   # + the tree

BLUE, GREEN, RED, GREY = '#4C5BD4', '#1E8E4A', '#C62828', '#8A8FB0'


def printed(function, *arguments):
    """Run one of our print functions, and return what it printed as text."""
    output = io.StringIO()
    with redirect_stdout(output):
        function(*arguments)
    return output.getvalue()


# ──────────────────────────────────────────────────────────────────────────────
#  A text box with line numbers
# ──────────────────────────────────────────────────────────────────────────────

class Editor(ttk.Frame):
    def __init__(self, parent, title, code_font, height, on_change):
        super().__init__(parent)
        self.on_change = on_change

        ttk.Label(self, text=title, font=('Segoe UI', 10, 'bold')).pack(anchor='w', padx=6, pady=4)

        self.numbers = tk.Text(self, width=4, height=height, font=code_font, fg=GREY, bg='#F3F4FA',
                               relief='flat', state='disabled', takefocus=False)
        self.numbers.pack(side='left', fill='y')
        self.numbers.bind('<MouseWheel>', lambda event: 'break')      # only scroll together with the text
        self.scrollbar = ttk.Scrollbar(self, command=self.scroll)
        self.scrollbar.pack(side='right', fill='y')
        self.text = tk.Text(self, width=52, height=height, font=code_font, wrap='none', undo=True,
                            relief='flat', padx=6, yscrollcommand=self.scrolled)
        self.text.pack(side='left', fill='both', expand=True)

        self.text.tag_configure('error', background='#FFD6D6')
        self.text.bind('<<Modified>>', self.changed)

    def scroll(self, *arguments):
        self.text.yview(*arguments)

    def scrolled(self, first, last):
        """The text moved: move the scrollbar and the line numbers with it."""
        self.scrollbar.set(first, last)
        self.numbers.yview_moveto(first)

    def changed(self, event):
        if not self.text.edit_modified():
            return
        self.text.edit_modified(False)                  # so tkinter tells us about the next change too

        # Write the line numbers again
        count = self.get().count('\n') + 1
        self.numbers.config(state='normal')
        self.numbers.delete('1.0', 'end')
        self.numbers.insert('1.0', '\n'.join(str(n).rjust(3) for n in range(1, count + 1)))
        self.numbers.config(state='disabled')
        self.numbers.yview_moveto(self.text.yview()[0])

        self.on_change()

    def get(self):
        return self.text.get('1.0', 'end-1c')           # -1c: tkinter always adds one new line at the end

    def set(self, new_text):
        self.text.delete('1.0', 'end')
        self.text.insert('1.0', new_text)
        self.text.edit_reset()                          # Ctrl+Z must not go back to the previous file

    def replace(self, new_text):
        """Like set, but Ctrl+Z brings the old text back."""
        self.text.edit_separator()
        self.text.replace('1.0', 'end-1c', new_text)
        self.text.edit_separator()

    def mark_error(self, line):
        self.text.tag_add('error', f'{line}.0', f'{line + 1}.0')

    def jump_to(self, line, column):
        self.text.mark_set('insert', f'{line}.{column - 1}')
        self.text.see('insert')
        self.text.focus_set()


# ──────────────────────────────────────────────────────────────────────────────
#  The window
# ──────────────────────────────────────────────────────────────────────────────

class IDE:
    def __init__(self, window):
        self.window     = window
        self.path       = None      # the grammar file that is open (None = a new one)
        self.saved_text = ''        # the grammar as it is on the disk, to see if there are changes
        self.built      = None      # the last good parser (None if the grammar has a mistake)
        self.grammar    = None
        self.suggestion = None      # how to fix the conflicts (None if there are no conflicts)
        self.problems   = []        # one (kind, line, column) for every line in the problems list
        self.timer      = None

        self.code_font = font.Font(family='Consolas', size=11)
        window.geometry('1200x650')
        try:
            window.state('zoomed')      # start as big as the screen (only works on Windows)
        except tk.TclError:
            pass
        window.protocol('WM_DELETE_WINDOW', self.close)

        self.make_toolbar()
        self.make_panes()
        self.make_shortcuts()
        self.open_file(os.path.join(GRAMMAR_FOLDER, 'expr.txt'))

    # ── Building the window ───────────────────────────────────────────────────

    def make_toolbar(self):
        bar = ttk.Frame(self.window, padding=6)
        bar.pack(fill='x')

        ttk.Label(bar, text='Grammar:').pack(side='left')
        self.file_box = ttk.Combobox(bar, state='readonly', width=22)
        self.file_box.pack(side='left', padx=6)
        self.file_box.bind('<<ComboboxSelected>>', self.choose_file)

        for text, command in [('New', self.new), ('Open...', self.open), ('Save', self.save),
                              ('Save as...', self.save_as), ('Run (F5)', self.check),
                              ('Make parser file...', self.make_parser)]:
            ttk.Button(bar, text=text, command=command).pack(side='left', padx=2)

        self.suggestion_button = ttk.Button(bar, text='Use suggestion', command=self.use_suggestion, state='disabled')
        self.suggestion_button.pack(side='left', padx=2)

        ttk.Button(bar, text='A+', width=4, command=lambda: self.zoom(1)).pack(side='right')
        ttk.Button(bar, text='A-', width=4, command=lambda: self.zoom(-1)).pack(side='right')

    def make_panes(self):
        self.status = tk.Label(self.window, anchor='w', fg='white', font=('Segoe UI', 10, 'bold'), padx=10, pady=4)
        self.status.pack(side='bottom', fill='x')

        # The user can drag the borders between the panes
        rows = ttk.PanedWindow(self.window, orient='vertical')
        rows.pack(fill='both', expand=True)
        columns = ttk.PanedWindow(rows, orient='horizontal')
        rows.add(columns, weight=5)
        left = ttk.PanedWindow(columns, orient='vertical')
        columns.add(left, weight=2)

        self.grammar_editor = Editor(left, 'Grammar', self.code_font, 16, self.text_changed)
        self.input_editor   = Editor(left, 'Input text', self.code_font, 5, self.text_changed)
        left.add(self.grammar_editor, weight=3)
        left.add(self.input_editor, weight=1)
        self.grammar_editor.text.tag_configure('comment', foreground=GREY)
        self.grammar_editor.text.tag_configure('quoted', foreground=GREEN)
        self.grammar_editor.text.tag_configure('arrow', foreground=RED)
        self.grammar_editor.text.tag_configure('name', foreground=BLUE)

        # The tabs with the results
        self.tabs = ttk.Notebook(columns)
        columns.add(self.tabs, weight=3)
        self.pages = {}                                 # tab name -> its text box
        for name in TABS:
            self.pages[name] = self.make_page(name)
        self.make_tree_page()

        # The problems
        bottom = ttk.Frame(rows)
        rows.add(bottom, weight=1)
        ttk.Label(bottom, text='Problems (click one to jump to it)',
                  font=('Segoe UI', 10, 'bold')).pack(anchor='w', padx=6, pady=4)
        self.problem_list = tk.Listbox(bottom, height=5, font=self.code_font, relief='flat',
                                       selectbackground='#E3E7FF', selectforeground=RED, activestyle='none', exportselection=False)
        self.problem_list.pack(fill='both', expand=True, padx=6, pady=(0, 4))
        self.problem_list.bind('<<ListboxSelect>>', self.problem_clicked)

    def add_scrollbars(self, frame, widget):
        """Put a widget in a frame, with a scrollbar below and on the right."""
        down   = ttk.Scrollbar(frame, orient='vertical', command=widget.yview)
        across = ttk.Scrollbar(frame, orient='horizontal', command=widget.xview)
        widget.config(yscrollcommand=down.set, xscrollcommand=across.set)
        down.pack(side='right', fill='y')
        across.pack(side='bottom', fill='x')
        widget.pack(fill='both', expand=True)

    def make_page(self, name):
        frame = ttk.Frame(self.tabs)
        page  = tk.Text(frame, font=self.code_font, wrap='none', relief='flat', padx=10, pady=8, state='disabled')
        page.tag_configure('conflict', foreground='white', background=RED)
        self.add_scrollbars(frame, page)
        self.tabs.add(frame, text=name)
        return page

    def make_tree_page(self):
        frame = ttk.Frame(self.tabs)
        self.canvas = tk.Canvas(frame, bg='white', highlightthickness=0)
        self.add_scrollbars(frame, self.canvas)
        self.tabs.add(frame, text='Parse tree')

    def make_shortcuts(self):
        shortcuts = {'<F5>': self.check, '<Control-s>': self.save, '<Control-o>': self.open, '<Control-n>': self.new}
        for key, command in shortcuts.items():
            def run(event, command=command):
                command()
                return 'break'                          # tkinter must not ALSO do its own thing with this key
            self.window.bind(key, run)
            self.grammar_editor.text.bind(key, run)
            self.input_editor.text.bind(key, run)

    def zoom(self, change):
        size = self.code_font.cget('size') + change
        if 8 <= size <= 24:
            self.code_font.config(size=size)            # every text box uses this font, so they all change
            self.check()                                # draw the tree again in the new size

    # ── Files ─────────────────────────────────────────────────────────────────

    def has_changes(self):
        return self.grammar_editor.get() != self.saved_text

    def may_lose_changes(self):
        """If the grammar is not saved, ask what to do. False means: stay here."""
        if not self.has_changes():
            return True
        answer = messagebox.askyesnocancel('Not saved', 'Save the changes to this grammar first?')
        if answer is None:                              # Cancel
            return False
        if answer:                                      # Yes
            return self.save()
        return True                                     # No: throw the changes away

    def show_file_name(self):
        name = os.path.basename(self.path) if self.path else 'new grammar'
        star = '*' if self.has_changes() else ''
        self.window.title(f'{star}{name} - SLR(1) Compiler-Compiler')
        self.file_box.set(name)

    def show_grammar(self, path, text, input_text):
        self.path       = path
        self.saved_text = text
        self.grammar_editor.set(text)
        self.input_editor.set(input_text)
        self.file_box.config(values=sorted(n for n in os.listdir(GRAMMAR_FOLDER) if n.endswith('.txt')))
        self.check()

    def open_file(self, path):
        try:
            with open(path, encoding='utf-8') as f:
                text = f.read()
        except (OSError, UnicodeDecodeError) as error:
            messagebox.showerror('Can not open the file', str(error))
            return
        self.show_grammar(path, text, EXAMPLE_INPUT.get(os.path.basename(path), ''))

    def choose_file(self, event):
        name = self.file_box.get()
        if self.may_lose_changes():
            self.open_file(os.path.join(GRAMMAR_FOLDER, name))
        self.show_file_name()                           # if the user said Cancel, show the old name again

    def new(self):
        if self.may_lose_changes():
            self.show_grammar(None, '# Tokens:  NAME = regular expression\nid = [a-z]+\n\n# Rules\nS -> id\n', 'hello')

    def open(self):
        if self.may_lose_changes():
            path = filedialog.askopenfilename(initialdir=GRAMMAR_FOLDER, filetypes=[('Grammar', '*.txt')])
            if path:
                self.open_file(path)

    def save(self):
        """Returns True if the grammar was saved."""
        if self.path is None:
            return self.save_as()
        return self.write_grammar(self.path)

    def save_as(self):
        path = filedialog.asksaveasfilename(initialdir=GRAMMAR_FOLDER, defaultextension='.txt',
                                            filetypes=[('Grammar', '*.txt')])
        if not path:
            return False
        return self.write_grammar(path)

    def write_grammar(self, path):
        text = self.grammar_editor.get()
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
        except OSError as error:
            messagebox.showerror('Can not save the file', str(error))
            return False
        self.path       = path
        self.saved_text = text
        self.file_box.config(values=sorted(n for n in os.listdir(GRAMMAR_FOLDER) if n.endswith('.txt')))
        self.show_file_name()
        return True

    def make_parser(self):
        """Write the parser to its own file (see generate.py)."""
        self.check()
        if self.built is None or self.built.table.conflicts:
            messagebox.showerror('No parser', 'Fix the problems in the grammar first.')
            return
        name = os.path.splitext(os.path.basename(self.path or 'new.txt'))[0]
        path = filedialog.asksaveasfilename(initialfile=f'{name}_parser.py', defaultextension='.py',
                                            filetypes=[('Python', '*.py')])
        if not path:
            return
        try:
            if not is_safe_to_write(path):
                messagebox.showerror('Choose another name', 'That file was not made by this tool, so it is not replaced.')
                return
            with open(path, 'w', encoding='utf-8') as f:
                f.write(make_parser_code(self.grammar, self.built.table, f'{name}.txt'))
        except OSError as error:
            messagebox.showerror('Can not save the file', str(error))
            return
        messagebox.showinfo('Done', f'Parser written to:\n{path}\n\nTry it:\npython {os.path.basename(path)} "your input"')

    def close(self):
        if self.may_lose_changes():
            self.window.destroy()

    # ── Checking everything ───────────────────────────────────────────────────

    def text_changed(self):
        """Called after every change. Wait until the user stops typing, then check."""
        self.show_file_name()
        if self.timer is not None:
            self.window.after_cancel(self.timer)
        self.timer = self.window.after(WAIT_MS, self.check)

    def check(self):
        """Do all the steps again, and show the results and the problems."""
        if self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer = None

        self.show_file_name()
        self.color_grammar()
        self.grammar_editor.text.tag_remove('error', '1.0', 'end')
        self.input_editor.text.tag_remove('error', '1.0', 'end')
        self.problem_list.delete(0, 'end')
        self.problems   = []
        self.built      = None
        self.suggestion = None
        self.suggestion_button.config(state='disabled')

        # ── PART 1: build the parser from the grammar ─────────────────────────
        try:
            self.grammar = grammar_from_text(self.grammar_editor.get())
            self.built   = build(self.grammar)
        except GrammarError as error:
            self.add_error('Grammar', str(error), self.grammar_editor)
            for name in TABS:
                self.show(name, 'Fix the grammar first (see Problems).')
            self.show_tree(None, 'Fix the grammar first (see Problems).')
            self.set_status('The grammar has a mistake', RED)
            return

        grammar, built = self.grammar, self.built
        self.show('Grammar', printed(grammar.show))
        self.show('FIRST & FOLLOW', printed(print_first_follow, grammar, built))
        self.show('States', printed(print_states, grammar, built))
        self.show('Table', printed(print_table, grammar, built))

        if built.table.conflicts:
            self.show_conflicts()
            self.show_suggestion()
            return
        self.show('Suggestion', 'No conflicts, so there is nothing to fix.')

        # ── PART 2: use the parser on the input text ──────────────────────────
        summary = f'The grammar is SLR(1), {len(built.states)} states'
        message = self.check_input()
        if message is None:
            self.set_status(f'{summary}.  The input is correct!', GREEN)
        else:
            self.show('Steps', message)
            self.show_tree(None, message)
            self.set_status(f'{summary}.  {message}', RED if self.problems else BLUE)

    def check_input(self):
        """Parse the input text and show the result. Returns None, or a message if there is no tree."""
        text = self.input_editor.get()
        self.show('Tokens', '')
        if text.strip() == '':
            return 'Type some input text to parse it.'
        try:
            tokens = tokenize(self.grammar, text)
            self.show('Tokens', '\n'.join(str(token) for token in tokens))
            if len(tokens) > MAX_TOKENS:
                return f'The input is too long for this window (more than {MAX_TOKENS} tokens). Use main.py.'
            tree, steps = parse(self.grammar, self.built.table, tokens)
        except (LexError, ParseError) as error:
            self.add_error('Input', str(error), self.input_editor)
            return 'The input has a mistake (see Problems).'

        self.show('Steps', printed(print_steps, steps))
        self.show_tree(tree)
        return None

    # ── Showing the results ───────────────────────────────────────────────────

    def set_status(self, text, color):
        self.status.config(text=text, bg=color)

    def show(self, name, text):
        """Put new text in one of the tabs, without losing the place the user scrolled to."""
        page = self.pages[name]
        top  = page.yview()[0]
        page.config(state='normal')
        page.delete('1.0', 'end')
        page.insert('1.0', text)
        page.config(state='disabled')
        page.yview_moveto(top)

    def color_grammar(self):
        """Give the parts of the grammar a color."""
        text = self.grammar_editor.text
        for tag in ('comment', 'quoted', 'arrow', 'name'):
            text.tag_remove(tag, '1.0', 'end')

        for number, line in enumerate(self.grammar_editor.get().split('\n'), start=1):
            if line.strip().startswith('#'):
                text.tag_add('comment', f'{number}.0', f'{number}.end')
                continue
            patterns = [('name', r'^\s*\w+'), ('arrow', r'->|\||=')]
            if '->' in line:
                patterns.append(('quoted', r'"[^"]*"'))
            else:
                patterns[1] = ('arrow', r'^\s*\w+\s*(=)')       # only the first =, not one in the pattern
            for tag, pattern in patterns:
                for match in re.finditer(pattern, line):
                    start, end = match.span(match.lastindex or 0)
                    text.tag_add(tag, f'{number}.{start}', f'{number}.{end}')
            text.tag_raise('quoted')                            # "|" in quotes is a symbol, not an arrow

    def add_problem(self, text, kind, line=None, column=1):
        self.problem_list.insert('end', ' ' + text)
        self.problem_list.itemconfig('end', foreground=RED)
        self.problems.append((kind, line, column))

    def add_error(self, kind, message, editor):
        """Our error messages start with 'Line 3' or 'Line 3, column 5': use that to mark the line."""
        place = re.match(r'Line (\d+)(?:, column (\d+))?', message)
        if place is None:
            self.add_problem(f'{kind}: {message}', kind)
            return
        line   = int(place.group(1))
        column = int(place.group(2) or 1)
        editor.mark_error(line)
        self.add_problem(f'{kind}: {message}', kind, line, column)

    def show_conflicts(self):
        conflicts = self.built.table.conflicts
        for conflict in conflicts:
            actions = '   OR   '.join(describe(self.grammar, action) for action in conflict.actions)
            self.add_problem(f'State {conflict.state}, on {conflict.symbol}: {conflict.kind} conflict:   {actions}',
                             'State', conflict.state)

            # Make the title of that state red in the States tab
            start = self.pages['States'].search(f'State {conflict.state}:', '1.0')
            self.pages['States'].tag_add('conflict', start, f'{start} lineend')

        # Make the cells with two actions red in the Table tab, e.g.  s6/r5
        page   = self.pages['Table']
        action = r'(?:s\d+|r\d+|acc)'
        for number, line in enumerate(page.get('1.0', 'end').split('\n'), start=1):
            for match in re.finditer(rf'\b{action}(?:/{action})+', line):
                page.tag_add('conflict', f'{number}.{match.start()}', f'{number}.{match.end()}')

        message = 'The grammar has conflicts, so it can not parse any input.'
        for name in ('Tokens', 'Steps'):
            self.show(name, message)
        self.show_tree(None, message)

    def show_suggestion(self):
        """Look for a way to fix the conflicts (see suggest.py)."""
        self.suggestion = suggest(self.grammar, self.built)
        self.show('Suggestion', printed(print_suggestion, self.suggestion))

        status = f'The grammar is NOT SLR(1): {len(self.built.table.conflicts)} conflict(s).'
        if self.suggestion.text is not None:
            self.suggestion_button.config(state='normal')
            status += '  I have an idea to fix it: see the Suggestion tab.'
        self.set_status(status, RED)

    def use_suggestion(self):
        """Put the new grammar in the editor. The file does not change until the user saves it."""
        self.check()                                            # the user may have typed something just now
        if self.suggestion is not None and self.suggestion.text is not None:
            self.grammar_editor.replace(self.suggestion.text)
            self.check()

    def problem_clicked(self, event):
        selected = self.problem_list.curselection()
        if not selected:
            return
        kind, line, column = self.problems[selected[0]]
        if kind == 'State':                                     # a conflict: here "line" is the state number
            page = self.pages['States']
            self.tabs.select(TABS.index('States'))
            page.yview(page.search(f'State {line}:', '1.0'))
        elif line is not None:
            editor = self.grammar_editor if kind == 'Grammar' else self.input_editor
            editor.jump_to(line, column)

    # ── Drawing the tree ──────────────────────────────────────────────────────

    def show_tree(self, tree, message=''):
        self.canvas.delete('all')
        if tree is None:
            self.canvas.create_text(12, 10, text=message, anchor='nw', font=self.code_font)
        else:
            try:
                widths = {}
                self.measure(tree, widths)
                self.draw(tree, widths, 20, 30)
                self.canvas.tag_lower('line')                   # the lines go behind the boxes
            except RecursionError:
                self.canvas.delete('all')
                self.canvas.create_text(12, 10, text='This tree is too deep to draw. Use main.py.', anchor='nw',
                                        font=self.code_font)
        left, top, right, bottom = self.canvas.bbox('all') or (0, 0, 0, 0)
        self.canvas.config(scrollregion=(0, 0, right + 20, bottom + 20))

    def label(self, node):
        if node.text is None:
            return node.symbol if node.children else f'{node.symbol}\n(epsilon)'
        return node.symbol if node.symbol.startswith('"') else f'{node.symbol}\n{node.text}'

    def measure(self, node, widths):
        """How much space does each node need? Its own label, or all its children next to each other."""
        own      = max(self.code_font.measure(line) for line in self.label(node).split('\n')) + 34
        children = sum(self.measure(child, widths) for child in node.children)
        widths[node] = max(own, children)
        return widths[node]

    def draw(self, node, widths, left, y):
        """Draw a node in the middle of its space, and its children below it. Returns the middle."""
        line_height = self.code_font.metrics('linespace')
        middle      = left + widths[node] / 2

        # The children together can be smaller than the label above them: then start further to the right
        child_left = left + (widths[node] - sum(widths[child] for child in node.children)) / 2
        for child in node.children:
            child_middle = self.draw(child, widths, child_left, y + line_height * 3)
            self.canvas.create_line(middle, y, child_middle, y + line_height * 3, fill='#B9C0EA', width=2, tags='line')
            child_left += widths[child]

        text = self.canvas.create_text(middle, y, text=self.label(node), font=self.code_font, fill='white',
                                       justify='center')
        x1, y1, x2, y2 = self.canvas.bbox(text)
        box = self.canvas.create_rectangle(x1 - 8, y1 - 4, x2 + 8, y2 + 4, width=0,
                                           fill=BLUE if node.text is None else GREEN)
        self.canvas.tag_lower(box, text)
        return middle


if __name__ == '__main__':
    # On Windows, ask for sharp text (without this, the window is blurry on some screens)
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (ImportError, AttributeError, OSError):
        pass                                                    # not Windows: nothing to do

    window = tk.Tk()
    ttk.Style().configure('TNotebook.Tab', padding=(10, 4))      # a bit more space in the tabs
    IDE(window)
    window.mainloop()
