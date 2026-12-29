# API reference

Everything that the package can do, in the order in which you write a report. Each name opens
a page with its parameters and with examples that you can copy.

{{boxes}}

## The signs in the code

You do not need to know Python well. These are the only signs that you meet in the examples.

| You see | It means |
|---|---|
| `"Placebo"` | A text. It always stands in quotation marks |
| `["age", "sex"]` | A list. The order counts |
| `{"age": "Age, years"}` | A dictionary. On the left the name in your data, on the right what you want for it |
| `(font_size=9)` | A parameter with its value. A parameter that you leave out keeps its default |
| `.title("Table 1")` | A step. The dot joins it to the report before it |
| `True`, `False` | Yes and no, without quotation marks |
| `None` | Not given. The setting stays as it is |
| `# a note` | A note for people. Python does not read it |

## How a page is built

1. **The call**: all parameters with their defaults. You write only those that you want to change.
2. **Parameters**: what each one does, and which kind of value it takes.
3. **Returns**: what you get back.
4. **See also**: pages that go together with this one.
5. **Examples**: code to copy, and right below it what the code makes.
