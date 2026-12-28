"""The tables of the example articles of the R package, built in Python.

tools/make_examples.R stores the data and R's files in tests/examples/.
"""

import json
from pathlib import Path

import pandas as pd

import tabular_report as tr

HERE = Path(__file__).parent / "examples"
ARMS = {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}
ALL = {**ARMS, "Total": "Total"}
N = {"placebo": 86, "drug_50": 96, "drug_100": 72}
N_ALL = {**N, "Total": 254}
SAFETY = "Safety Population"

EXAMPLES = {}


def example(function):
    name = function.__name__.replace("_", "-")
    data = json.loads((HERE / name / "data.json").read_text("utf-8"))
    # pandas makes columns of numbers out of empty lists.
    kind = None if any(data.values()) else str
    EXAMPLES[name] = lambda: function(pd.DataFrame(data, dtype=kind))
    return function


def in_pairs(*names):
    """Two columns for each arm: {'placebo_n': 'n (%)', 'placebo_e': 'E', ...}."""
    return {f"{arm}_{key}": label for arm in ARMS for key, label in names}


def over(names, extra=("N=86", "N=96", "N=72")):
    return {
        f"{label}\n{n}": [f"{arm}_{key}" for key in names]
        for (arm, label), n in zip(ARMS.items(), extra, strict=True)
    }


@example
def ae_events(data):
    pairs = in_pairs(("n", "n (%)"), ("e", "E"))
    return (
        tr.Report(
            data, columns={"term": "System organ class\n  Preferred term", **pairs}
        )
        .title(
            "Table 14.3.3", "Subjects with Adverse Events and Number of Events", SAFETY
        )
        .footnote("n = subjects with at least one event. E = number of events.")
        .style(columns="term", indent_by="level")
        .style(columns=list(pairs), align="decimal")
        .spanners(over(["n", "e"]))
    )


@example
def ae_exposure_adjusted(data):
    pairs = in_pairs(("n", "n"), ("rate", "Rate"))
    return (
        tr.Report(
            data, columns={"term": "System organ class\n  Preferred term", **pairs}
        )
        .title("Table 14.3.4", "Exposure-Adjusted Rates of Adverse Events", SAFETY)
        .footnote(
            "PY = patient-years of exposure.",
            "Rate = 100 x subjects with the event / patient-years.",
        )
        .style(columns="term", indent_by="level")
        .style(columns=list(pairs), align="decimal")
        .spanners(
            over(["n", "rate"], ("N=86, PY=34.8", "N=96, PY=22.6", "N=72, PY=22.1"))
        )
    )


@example
def ae_overview(data):
    return (
        tr.Report(data, columns={"stat_label": "Subjects with", **ALL})
        .title("Table 14.3.1", "Overview of Treatment-Emergent Adverse Events", SAFETY)
        .footnote("TEAE = treatment-emergent adverse event.")
        .big_n(N_ALL)
    )


@example
def ae_severity(data):
    cells = in_pairs(("mild", "Mild"), ("moderate", "Moderate"), ("severe", "Severe"))
    return (
        tr.Report(
            data, columns={"term": "System organ class\n  Preferred term", **cells}
        )
        .title(
            "Table 14.3.2",
            "Adverse Events by System Organ Class, Preferred Term and Worst Severity",
            SAFETY,
        )
        .style(columns="term", indent_by="level")
        .style(columns=list(cells), align="decimal")
        .spanners(over(["mild", "moderate", "severe"]))
        .page(orientation="landscape", font_size=8)
    )


@example
def ae_soc_pt(data):
    return (
        tr.Report(data, columns={"term": "System Organ Class\n  Preferred Term", **ALL})
        .title(
            "Table 14.3.2",
            "Adverse Events by System Organ Class and Preferred Term",
            SAFETY,
        )
        .footnote("A subject is counted once in each row.")
        .big_n(N_ALL)
        .style(columns="term", indent_by="indent_level")
        .style(rows={"row_type": "soc"}, bold=True)
        .page(keep_together="soc", continuation="(continued)")
    )


@example
def ae_subgroup(data):
    counts = (14, 72, 8, 88, 11, 61)
    names = [f"{arm}_{age}" for arm in ARMS for age in ("lt65", "ge65")]
    labels = {
        name: ("< " if name.endswith("lt65") else "\u2265 ") + f"65 years\nN={n}"
        for name, n in zip(names, counts, strict=True)
    }
    return (
        tr.Report(data, columns={"category": "Category", **labels})
        .title("Table 14.3.5", "Adverse Events by Age Group", SAFETY)
        .style(columns=names, align="decimal")
        .spanners({ARMS[a]: [f"{a}_lt65", f"{a}_ge65"] for a in ARMS})
    )


@example
def change_from_baseline(data):
    pairs = in_pairs(("value", "Value"), ("change", "Change"))
    return (
        tr.Report(data, columns={"stat": "Visit\n  Statistic", **pairs})
        .title(
            "Table 14.3.10",
            "Alanine Aminotransferase (U/L): Value and Change from Baseline",
            SAFETY,
        )
        .style(columns=list(pairs), align="decimal")
        .spanners(over(["value", "change"]))
        .groups("visit")
        .page(orientation="landscape")
    )


@example
def coloured_cells(data):
    weeks = {f"wk{i}": f"Week {i}" for i in (2, 4, 8, 16, 24)}
    visits = ["base", *weeks]
    return (
        tr.Report(data, columns={"subject": "Subject", "base": "Baseline", **weeks})
        .title(
            "Listing 16.2.9",
            "Systolic Blood Pressure (mmHg) by Subject and Visit",
            SAFETY,
        )
        .footnote(
            "Red: 160 mmHg or higher. Grey: no measurement at the visit.",
            "Measured after lying down for 5 minutes.",
        )
        .style(columns=visits, align="center", width=0.95)
        .groups("arm")
        .style(cells=lambda df: df[visits] >= 160, color="firebrick", bold=True)
        .style(cells=lambda df: df[visits].isna(), background="#E3E3E3")
    )


@example
def deaths(data):
    return (
        tr.Report(data, columns={"row": "Category\n  Cause of death", **ALL})
        .title("Table 14.3.6", "Summary of Deaths", SAFETY)
        .style(columns="row", indent_by="level")
        .big_n(N_ALL)
        .style(columns=list(ALL), width=0.9)
    )


@example
def demographics(data):
    return (
        tr.Report(data, columns={"stat_label": "Parameter\n  Statistic", **ALL})
        .title("Table 14.1.1", "Demographic and Baseline Characteristics", SAFETY)
        .footnote("Percentages are based on the number of subjects in each arm.")
        .big_n(N_ALL)
        .groups("variable")
    )


@example
def deviations(data):
    return (
        tr.Report(data, columns={"row": "Category\n  Deviation", **ALL})
        .title("Table 14.1.5", "Major Protocol Deviations", SAFETY)
        .footnote("A subject can be counted in more than one row.")
        .big_n(N_ALL)
        .groups("type")
    )


@example
def disposition(data):
    labels = {arm: f"{label}\nn (%)" for arm, label in ARMS.items()}
    return (
        tr.Report(data, columns={"row": "Status\n  Reason", **labels})
        .title("Table 14.1.2", "Subject Disposition", "All Randomised Subjects")
        .style(columns="row", indent_by="level")
        .style(columns=list(ARMS), align="decimal")
    )


@example
def ecg(data):
    return (
        tr.Report(data, columns={"row": "Parameter\n  Category", **ARMS})
        .title("Table 14.3.11", "QTcF Interval by Category", SAFETY)
        .footnote("QTcF = QT interval corrected with the Fridericia formula.")
        .big_n(N)
        .groups("block")
    )


@example
def enrolment(data):
    return (
        tr.Report(data, columns={"row": "Country\n  Site", **ALL})
        .title("Table 14.1.4", "Enrolment by Country and Site", SAFETY)
        .style(columns="row", indent_by="level")
        .big_n(N_ALL)
    )


@example
def estimates(data):
    labels = {
        "model": "Model",
        "estimate": "Estimate",
        "lower_ci": "Lower",
        "upper_ci": "Upper",
        "p_value": "p-value",
    }
    numbers = ["estimate", "lower_ci", "upper_ci"]
    return (
        tr.Report(data, columns=labels)
        .title("Table 14.2.3", "Treatment Difference by Model", "ITT Population")
        .footnote("CI = confidence interval. NE = not estimable.")
        .style(columns=numbers, format=".2f", missing="NE")
        .style(
            columns="p_value",
            format=lambda p: "<0.001" if p < 0.001 else f"{p:.3f}",
            align="decimal",
        )
        .spanners({"95% CI": ["lower_ci", "upper_ci"]})
    )


@example
def exposure(data):
    return (
        tr.Report(data, columns={"stat": "Parameter\n  Statistic", **ARMS})
        .title("Table 14.1.8", "Exposure to Study Drug", SAFETY)
        .big_n(N)
        .groups("variable")
    )


@example
def fonts_borders(data):
    return (
        tr.Report(data, columns={"stat_label": "Subjects with", **ALL})
        .title("Table 14.3.1", "Overview of Adverse Events", SAFETY)
        .style(columns=list(ALL), align="decimal", width=0.9)
        .page(font="Arial", font_size=10, lines="grid")
        .style(part="header", color="white", background="navy")
        .style(rows={"stat_label": "Any TEAE"}, bold=True)
        .style(
            rows={"stat_label": "Any Serious AE (SAE)"},
            columns="drug_50",
            color="firebrick",
            underline=True,
        )
        .style(columns="Total", background="#f2f2f2")
        .style(columns="Total", border_left="1pt double navy")
    )


@example
def footnotes_symbols(data):
    return (
        tr.Report(data, columns={"stat_label": "Parameter\n  Statistic", **ALL})
        .title(
            "Table 14.1.1",
            "Demographic and Baseline Characteristics",
            tr.markdown("*Safety Population*"),
        )
        .footnote(
            tr.markdown("Body mass index is given in kg/m^2^. Age is \u2265 50 years.")
        )
        .style(columns=list(ALL), align="decimal")
        .groups("variable")
        .footnote("All arms together.", columns="Total")
        .footnote(
            "SD = standard deviation.",
            rows={"stat_label": "Mean (SD)"},
            columns="stat_label",
        )
    )


def one_line(report):
    """A house style: one line under the column headers and nothing in bold."""
    return (
        report.page(
            lines={"top": None, "bottom": None},
            spacing={"footnote": (1, 0)},
            page_header={
                "left": ["Protocol: ABC-123", "Population: Safety"],
                "right": ["Page {page} of {npages}", "Data as of: 01JAN2026"],
            },
            page_footer={"left": "{program} {datetime}"},
        )
        .style(part="title", bold=False)
        .style(part="header", bold=False)
        .style(part="group", bold=False)
    )


@example
def header_line(data):
    return (
        tr.Report(data, columns={"stat_label": "", **ALL})
        .pipe(one_line)
        .title("Table 14.1.1", "Summary of Demographic Characteristics")
        .footnote(
            "Note: Percentages are based on the number of subjects in each arm.",
            "Note: SD = standard deviation.",
        )
        .big_n(N_ALL, text="(N={n})")
        .spanners({"Active treatment": ["drug_50", "drug_100"]})
        .groups("variable")
    )


@example
def lab_grade(data):
    return (
        tr.Report(data, columns={"grade": "Lab Test\n  Worst Grade", **ARMS})
        .title("Table 14.3.8", "Laboratory Results by Worst Grade", SAFETY)
        .big_n(N)
        .groups("test")
        .style(rows={"grade": "Any grade \u2265 1"}, bold=True)
    )


@example
def lab_marked(data):
    return (
        tr.Report(data, columns={"test": "Lab Test", "criterion": "Limit", **ARMS})
        .title("Table 14.3.9", "Marked Laboratory Abnormalities", SAFETY)
        .footnote(
            "Each cell shows subjects above the limit / subjects with a result "
            "after baseline.",
            "ULN = upper limit of normal.",
        )
        .style(columns=list(ARMS), align="center", width=0.9)
        .groups("test", display="column")
    )


@example
def lab_shift(data):
    kinds = {"low": "Low", "norm": "Normal", "high": "High"}
    labels = {f"{arm}_{key}": label for arm in "pd" for key, label in kinds.items()}
    return (
        tr.Report(data, columns={"base": "Lab Test\n  Baseline", **labels})
        .title(
            "Table 14.3.4",
            "Laboratory Shift from Baseline to Worst Value after Baseline",
            SAFETY,
        )
        .footnote(
            "Low, Normal and High refer to the normal range of the laboratory.",
            "Percentages are based on the subjects in the same baseline category.",
        )
        .style(columns=list(labels), align="decimal")
        .spanners(
            {
                "Placebo (N=86)": [f"p_{key}" for key in kinds],
                "Drug 100 (N=72)": [f"d_{key}" for key in kinds],
            }
        )
        .groups("param")
    )


@example
def listing(data):
    labels = {
        "subject": "Subject",
        "arm": "Arm",
        "term": "Preferred term",
        "start": "Start",
        "end": "End",
        "severity": "Severity",
        "related": "Related",
    }
    return (
        tr.Report(data, columns=labels)
        .title("Listing 16.2.7", "Adverse Events", SAFETY)
        .footnote("Sorted by subject and start date.")
        .style(columns="end", missing="Ongoing")
        .groups("subject", "arm", display="column")
        .page(orientation="landscape", full_width=True)
    )


@example
def medical_history(data):
    return (
        tr.Report(data, columns={"term": "System organ class\n  Preferred term", **ALL})
        .title("Table 14.1.6", "Medical History", SAFETY)
        .style(columns="term", indent_by="level")
        .big_n(N_ALL)
        .style(rows={"level": 0}, bold=True)
    )


@example
def medications(data):
    return (
        tr.Report(data, columns={"drug": "Drug class\n  Drug", **ALL})
        .title("Table 14.1.7", "Prior Medication by Drug Class", SAFETY)
        .footnote("The most frequent drugs of two classes are shown.")
        .style(columns="drug", indent_by="level")
        .big_n(N_ALL)
    )


@example
def no_data(data):
    return (
        tr.Report(data, columns={"stat_label": "Subjects with", **ALL})
        .title("Table 14.3.5", "Adverse Events Leading to Death", SAFETY)
        .style(columns=list(ARMS), width=0.9)
        .style(columns="stat_label", width=1.4)
        .page(empty_text="No subject had an event.")
    )


@example
def page_by(data):
    counts = {
        "F": {"placebo": 53, "drug_50": 55, "drug_100": 35, "Total": 143},
        "M": {"placebo": 33, "drug_50": 41, "drug_100": 37, "Total": 111},
    }
    return (
        tr.Report(data, columns={"stat_label": "Visit\n  Statistic", **ALL})
        .title("Table 14.3.7", "Systolic Blood Pressure by Sex", SAFETY)
        .groups("visit")
        .big_n({}, text="(N={n})")
        .split_by("sex", label="Sex: {sex}", big_n=counts)
    )


@example
def page_header(data):
    return (
        tr.Report(data, columns={"stat_label": "Subjects with", **ALL})
        .title("Table 14.3.1", "Overview of Adverse Events", SAFETY)
        .style(columns=list(ALL), align="decimal")
        .page(
            page_header={
                "left": "Protocol: ABC-123",
                "center": "Draft",
                "right": "Page {page} of {npages}",
            },
            page_footer={"left": "Program: t_ae.R", "right": "Data cut: 15JAN2026"},
        )
    )


@example
def pk_parameters(data):
    arms = {"drug_50": "Drug 50", "drug_100": "Drug 100"}
    return (
        tr.Report(data, columns={"stat": "Parameter (unit)\n  Statistic", **arms})
        .title(
            "Table 14.4.1",
            "Summary of Pharmacokinetic Parameters",
            "Pharmacokinetic Population",
        )
        .footnote("CV% = geometric coefficient of variation.")
        .big_n({"drug_50": 24, "drug_100": 23})
        .groups("parameter")
        .style(columns="parameter", format=tr.markdown)
    )


@example
def populations(data):
    return (
        tr.Report(data, columns={"row": "Population\n  Reason for exclusion", **ALL})
        .title("Table 14.1.3", "Analysis Populations", "All Randomised Subjects")
        .footnote("Percentages are based on the number of randomised subjects.")
        .style(columns="row", indent_by="level")
        .style(columns=list(ALL), align="decimal")
        .style(rows={"level": 0}, bold=True)
    )


@example
def response(data):
    return (
        tr.Report(data, columns={"stat_label": "Response", **ARMS})
        .title(
            "Table 14.2.1",
            "Best Overall Response and Response Rates",
            "Efficacy Evaluable Population",
        )
        .big_n({"placebo": 86, "drug_50": 84, "drug_100": 84})
        .groups("group_label")
    )


@example
def spanning_headers(data):
    labels = {
        "stat_label": "Parameter\n  Statistic",
        "placebo": "Placebo",
        "drug_50": "50 mg",
        "drug_100": "100 mg",
        "Total": "Total",
    }
    return (
        tr.Report(data, columns=labels)
        .title("Table 14.1.1", "Demographics", SAFETY)
        .style(columns=list(ALL), align="decimal")
        .spanners({"Treatment": ["placebo", {"Active drug": ["drug_50", "drug_100"]}]})
        .groups("variable")
    )


@example
def spanning_headers_2(data):
    numbers = {"a1": "N=72", "p1": "N=86", "a2": "N=70", "p2": "N=84"}
    return (
        tr.Report(data, columns={"stat_label": "Statistic", **numbers})
        .title("Table 14.1.2", "Age by Study")
        .style(columns=list(numbers), align="decimal")
        .spanners(
            {
                "Study 1": {"Active": "a1", "Placebo": "p1"},
                "Study 2": {"Active": "a2", "Placebo": "p2"},
            }
        )
        .style(spanner="Study 1", color="navy")
        .style(spanner="Study 2", color="darkred")
        .style(spanner=["Active", "Placebo"], italic=True)
        .footnote("Dose reduced after week 4.", spanner="Active", columns="a2")
    )


@example
def time_to_event(data):
    labels = {"placebo": "Placebo\n(N=86)", "drug_100": "Drug 100\n(N=72)"}
    return (
        tr.Report(data, columns={"row": "Parameter\n  Statistic", **labels})
        .title("Table 14.2.2", "Time to First Event", "ITT Population")
        .footnote(
            "Medians are Kaplan-Meier estimates. NE = not estimable.",
            "The hazard ratio is shown with its 95% confidence interval.",
        )
        .style(columns=list(labels), align="center")
        .groups("block")
    )


@example
def vital_signs(data):
    return (
        tr.Report(
            data, columns={"stat_label": "Vital Test\n  Visit\n    Statistic", **ARMS}
        )
        .title("Table 14.3.6", "Vital Signs by Visit", SAFETY)
        .big_n(N)
        .groups("param", "visit")
        .page(keep_together="visit")
    )


@example
def wide_table(data):
    return (
        tr.Report(data, columns={"stat_label": "Parameter\n  Statistic", **ALL})
        .title("Table 14.1.1", "Demographics", SAFETY)
        .style(columns=list(ALL), align="decimal")
        .groups("variable")
        .page(panels=2, continuation="(continued)")
    )
