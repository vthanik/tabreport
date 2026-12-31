# Installation

tabreport is not on PyPI yet, so you install it from GitHub. You do this once for each project.

## Four words you will meet

| Term | Meaning |
|---|---|
| Terminal | The window where you type commands: Terminal on a Mac, PowerShell on Windows |
| pip | The program that installs Python packages. It comes with Python |
| Virtual environment | A folder with the packages of one project, so that projects do not disturb each other |
| Git | The program that fetches the package from GitHub |

## 1. Check what you have

Type both lines in a terminal. On Windows, write `py` instead of `python3`:

```bash
python3 --version
git --version
```

You need Python 3.11 or later, from [python.org](https://www.python.org/downloads/), and any version of Git, from
[git-scm.com](https://git-scm.com/downloads).

## 2. Install the package

=== "Mac and Linux"

    Go to the folder of your project, make a virtual environment and install the package in it:

    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    pip install git+https://github.com/vthanik/tabreport pandas
    ```

=== "Windows"

    Go to the folder of your project, make a virtual environment and install the package in it:

    ```powershell
    py -m venv .venv
    .venv\Scripts\activate
    pip install git+https://github.com/vthanik/tabreport pandas
    ```

=== "uv"

    In a project of [uv](https://docs.astral.sh/uv/):

    ```bash
    uv add git+https://github.com/vthanik/tabreport pandas
    ```

=== "Jupyter"

    Run this in a cell, then restart the kernel:

    ```text
    %pip install git+https://github.com/vthanik/tabreport pandas
    ```

If you work with Polars, write `polars` instead of `pandas`.

## 3. Check that it works

```python
import pandas as pd
import tabreport as tr

sales = pd.DataFrame({"product": ["Keyboard", "Mouse"], "units": [120, 310]})
tr.Report(sales).title("Sales")
```

If you see this table, everything works. In a script, save it instead: write `.save("sales.pdf")` at the end of the last
line.

## More packages for some tasks

| Task | Command |
|---|---|
| Print tables of [`great_tables`](great-tables.md) | `pip install "tabreport[great-tables] @ git+https://github.com/vthanik/tabreport"` |
| Save [a table as a picture](files.md#a-table-as-a-picture) | `pip install pypdfium2` |
| Save [a table in Excel](files.md#a-table-in-excel) | `pip install xlsxwriter` |
| Change a saved [Word file](files.md) in Python | `pip install python-docx` |

## Update to the newest version

The version number does not change with each update, so `pip install --upgrade` finds nothing new. This command always
fetches the newest version:

```bash
pip install --force-reinstall --no-deps git+https://github.com/vthanik/tabreport
```

With uv:

```bash
uv lock --upgrade-package tabreport
uv sync
```

The [list of changes](../changelog.md) shows what is new.

## If something goes wrong

| Message | What to do |
|---|---|
| `No matching distribution found for tabreport` | The package is not on PyPI. Use the command above, with the address of GitHub |
| `Cannot find command 'git'` | Install Git, then open a new terminal |
| `requires a different Python` | Your Python is older than 3.11. Install a newer one and make the virtual environment again |
| `No module named 'tabreport'` | The program runs with another Python than the one that has the package. Activate the virtual environment first. In Jupyter, install with `%pip` and restart the kernel |
| The command waits and then stops with a network error | A company network can block GitHub. Ask your IT department for access to `github.com` and `pypi.org`, and to `vthanik.github.io` for the example data |

Next: [your first report](start.md).
