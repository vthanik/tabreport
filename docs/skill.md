# Use with an AI assistant

An AI assistant such as Claude Code, Codex, Cursor or GitHub Copilot can write the program for you. This package is
new, so an assistant does not know it well and guesses names that do not exist. The **skill** of `tabreport` corrects
that.

- **Assistant**: a program that you ask in plain words, and that writes and runs code.
- **Skill**: a folder of text files that the assistant reads when it needs them. It says which method does what, and
  has programs to start from. We run all its programs in our tests.
- **Prompt**: the message that you type.

## Install the skill

You do this once. Choose the line for your assistant.

**Claude Code.** Type this in Claude Code:

```text
/plugin install tabreport --marketplace vthanik/tabreport
```

To calculate the numbers as well, install the skill of `tabsummary` too:

```text
/plugin install tabsummary --marketplace vthanik/tabsummary
```

**Codex, Cursor, GitHub Copilot and others.** Type this in a terminal, in the folder of your project. It needs
[Node.js](https://nodejs.org), and asks which assistant you use:

```sh
npx skills add vthanik/tabreport
```

**Claude.ai and the Claude app.** Download [tabreport-skill.zip](tabreport-skill.zip), and add the file as a skill in the
settings of Claude.

**Any other assistant.** Give it this address, and ask it to read the file first:

```text
https://raw.githubusercontent.com/vthanik/tabreport/main/skills/tabreport/SKILL.md
```

## Ask for a page

You do not need to name the skill. The assistant finds it by itself when you ask for a table. Copy a prompt, and
change the parts in `<angle brackets>`.

### Say which data and which file

```text
Use tabreport to print the data frame <summary> as a table.
Save it as <table.docx>.
The title is <"Table 14.1.1", "Demographics", "Safety Population">.
```

### Say how the pages look

```text
Use A4 portrait with margins of <0.75 inch>.
Put <"Study ABC-123"> at the top left and the page number at the top right.
Keep the rows of one <system organ class> on one page.
```

### Describe the mistake that you see

Name the page and the place. "It looks wrong" leaves the assistant guessing:

```text
On page <2>, the heading <"Nervous system disorders"> is missing above its rows.
Repeat it with the word <"(cont.)">.
```

### Ask it to look at the pages

A program can run without an error and still give an ugly page:

```text
Make a picture of each page of <table.pdf> and look at it.
Is a column cut off, or a heading alone at the end of a page?
```

## Make it the rule in a project

Put these lines in the file `AGENTS.md` of your project, or in `CLAUDE.md` for Claude Code. Then the assistant uses
the package without being asked:

```text
Save tables and figures with tabreport.
Read the tabreport skill before you write the code.
tabreport does not calculate: use tabsummary for counts, means and tests.
```

## What the skill does with your data

The skill holds only text and programs to copy. It runs nothing by itself and sends nothing. `tabreport` makes the
files on your computer.

**The assistant is a different matter.** What it reads, such as a printed table or the first rows of a file, goes to
the company that runs it. Ask in your organisation what is allowed before you use it with patient data.

## Without the skill

An assistant that can read the web finds all pages of this website in one list,
[llms.txt](https://vthanik.github.io/tabreport/llms.txt). Give it this address together with your question.

## Read the skill

The files are on GitHub: [SKILL.md](https://github.com/vthanik/tabreport/blob/main/skills/tabreport/SKILL.md) and
[pages](https://github.com/vthanik/tabreport/blob/main/skills/tabreport/references/pages.md). If an assistant still
writes something wrong, [open an issue](https://github.com/vthanik/tabreport/issues) with your prompt.
