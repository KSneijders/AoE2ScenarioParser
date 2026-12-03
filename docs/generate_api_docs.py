"""
Generate API documentation using pdoc.

Usage:
    python generate_api_docs.py

Output is written to docs/api/ as a self-contained HTML site.
The docs/_sidebar.md is updated automatically with a single API Reference link.
"""

import html
import inspect
import re
import sys
from pathlib import Path
from textwrap import dedent
from typing import Dict, List, Tuple

import pdoc
import pdoc.doc
import pdoc.docstrings
import pdoc.render
from jinja2 import pass_context

ROOT       = Path(__file__).parent.parent
OUT_DIR    = ROOT / "docs" / "api"
SIDEBAR    = ROOT / "docs" / "_sidebar.md"
PDOC_THEME = ROOT / "docs" / "_assets" / "pdoc_theme"
DOCS_URL   = "https://ksneijders.github.io/AoE2ScenarioParser/"

# Markers used to locate the API section in the sidebar.
# The content between them is replaced on every run.
def discover_package(package: str) -> List[Tuple[str, str]]:
    """
    Auto-discover all public modules in a package and return (module_path, display_name) tuples.
    Display names are derived from the filename: snake_case -> TitleCase (e.g. action_type -> ActionType).
    """
    package_dir = ROOT / Path(package.replace(".", "/"))
    modules = []
    for f in sorted(package_dir.glob("*.py")):
        if f.stem.startswith("_"):
            continue
        module_path = f"{package}.{f.stem}"
        display_name = "".join(word.capitalize() for word in f.stem.split("_"))
        modules.append((module_path, display_name))
    return modules


# Markers used to locate the API section in the sidebar.
# The content between them is replaced on every run.
SIDEBAR_START = "<!-- API_START -->"
SIDEBAR_END   = "<!-- API_END -->"

# Modules grouped for display on the pdoc index page.
# Each entry: (module_path, display_name)
GROUPS = [
    ("Scenario", [
        ("AoE2ScenarioParser.scenarios.aoe2_scenario",                              "AoE2Scenario"),
        ("AoE2ScenarioParser.scenarios.aoe2_de_scenario",                           "AoE2DEScenario"),
        ("AoE2ScenarioParser.settings",                                             "Settings"),
    ]),
    ("Managers", [
        ("AoE2ScenarioParser.objects.managers.trigger_manager",                     "Trigger Manager"),
        ("AoE2ScenarioParser.objects.managers.unit_manager",                        "Unit Manager"),
        ("AoE2ScenarioParser.objects.managers.map_manager",                         "Map Manager"),
        ("AoE2ScenarioParser.objects.managers.player_manager",                      "Player Manager"),
        ("AoE2ScenarioParser.objects.managers.option_manager",                      "Option Manager"),
        ("AoE2ScenarioParser.objects.managers.xs_manager",                          "XS Manager"),
        ("AoE2ScenarioParser.objects.managers.message_manager",                     "Message Manager"),
    ]),
    ("Data Objects", [
        ("AoE2ScenarioParser.objects.data_objects.trigger",                         "Trigger"),
        ("AoE2ScenarioParser.objects.data_objects.effect",                          "Effect"),
        ("AoE2ScenarioParser.objects.data_objects.condition",                       "Condition"),
        ("AoE2ScenarioParser.objects.data_objects.variable",                        "Variable"),
        ("AoE2ScenarioParser.objects.data_objects.unit",                            "Unit"),
        ("AoE2ScenarioParser.objects.data_objects.terrain_tile",                    "Terrain Tile"),
        ("AoE2ScenarioParser.objects.data_objects.player.player",                   "Player"),
    ]),
    ("Support", [
        ("AoE2ScenarioParser.objects.support.area",                                 "Area / AreaAttr / AreaState"),
        ("AoE2ScenarioParser.objects.support.tile",                                 "Tile"),
        ("AoE2ScenarioParser.objects.support.trigger_select",                       "TriggerSelect"),
        ("AoE2ScenarioParser.objects.support.trigger_ce_lock",                      "TriggerCELock"),
        ("AoE2ScenarioParser.objects.support.new_effect",                           "NewEffect"),
        ("AoE2ScenarioParser.objects.support.new_condition",                        "NewCondition"),
        ("AoE2ScenarioParser.objects.support.xs_check",                             "XsCheck"),
    ]),
    ("Datasets", [
        ("AoE2ScenarioParser.datasets.units",                                       "UnitInfo"),
        ("AoE2ScenarioParser.datasets.buildings",                                   "BuildingInfo"),
        ("AoE2ScenarioParser.datasets.heroes",                                      "HeroInfo"),
        ("AoE2ScenarioParser.datasets.techs",                                       "TechInfo"),
        ("AoE2ScenarioParser.datasets.terrains",                                    "TerrainId"),
        ("AoE2ScenarioParser.datasets.projectiles",                                 "ProjectileInfo"),
        ("AoE2ScenarioParser.datasets.players",                                     "PlayerId / PlayerColorId / ColorId / AiType"),
        ("AoE2ScenarioParser.datasets.conditions",                                  "ConditionId"),
        ("AoE2ScenarioParser.datasets.effects",                                     "EffectId"),
        ("AoE2ScenarioParser.datasets.other",                                       "OtherInfo"),
        ("AoE2ScenarioParser.datasets.scenario_variant",                            "ScenarioVariant"),
        ("AoE2ScenarioParser.datasets.object_support",                              "Civilization / StartingAge"),
        ("AoE2ScenarioParser.datasets.support.info_dataset_base",                   "InfoDatasetBase"),
    ]),
    ("Datasets — Trigger Lists", discover_package("AoE2ScenarioParser.datasets.trigger_lists")),
]


def module_to_path(module: str) -> str:
    """Convert a dotted module name to its pdoc HTML path."""
    return module.replace(".", "/") + ".html"


def generate_index_template():
    """Write a custom index.html.jinja2 to the theme folder with grouped module links."""
    lines = [
        '{% extends "default/index.html.jinja2" %}',
        '{% block content %}',
        '    {{ super() | safe }}',
        '    <main class="pdoc">',
        '        <h1>AoE2ScenarioParser — API Reference</h1>',
        '        <p>',
        '            This is the API reference documentation for',
        '            <a href="https://github.com/KSneijders/AoE2ScenarioParser">AoE2ScenarioParser</a>,',
        '            a Python library for reading and editing Age of Empires II scenario files.',
        '        </p>',
        '        <p>',
        '            Use the sidebar to browse all available modules and classes.',
        '            On mobile, tap the <strong>&#9776; menu icon</strong> (top-right) to open the sidebar.',
        '        </p>',
        '        <p>',
        '            Looking for guides and tutorials instead? Visit the',
        '            <a href="../">main documentation</a>.',
        '        </p>',
        '    </main>',
        '{% endblock %}',
        '{% block nav %}',
        '<h2>API Reference</h2>',
        '<ul>',
    ]

    for group_name, modules in GROUPS:
        lines.append(f'  <li><strong>{group_name}</strong>')
        lines.append('    <ul>')
        for module, display in modules:
            href = module_to_path(module)
            lines.append(f'      <li><a href="{href}">{display}</a></li>')
        lines.append('    </ul>')
        lines.append('  </li>')

    lines += [
        '</ul>',
        '<footer><a href="../">← Back to AoE2ScenarioParser Docs</a></footer>',
        '{% endblock %}',
    ]

    template_path = PDOC_THEME / "index.html.jinja2"
    template_path.write_text("\n".join(lines), encoding="utf-8")


# --- Argument tables ---------------------------------------------------------------------------------------------
# pdoc renders a Google-style "Args:" section as a bullet list. The `docstring_to_markdown` filter below (used by the
# docstring macro in module.html.jinja2) replaces that section with a Name | Type | Description table first.
# The types are taken from the function signature.

ARGS_SECTION = re.compile(r"^(?:Args|Arguments|Parameters|Params):\n((?:\n|[ \t]+.+\n?)+)", re.MULTILINE)


def format_type(annotation) -> str:
    """Format a type annotation without module prefixes, e.g. typing.List[foo.Trigger] -> List[Trigger]"""
    if not isinstance(annotation, str):
        annotation = inspect.formatannotation(annotation)
    return re.sub(r"\b[\w.]+\.(?=\w)", "", annotation)


def parameter_types(doc: pdoc.doc.Doc) -> Dict[str, str]:
    """The parameter types of a function (or of the __init__ of a class), by parameter name"""
    if isinstance(doc, pdoc.doc.Class):
        doc = doc.members.get("__init__")
    if not isinstance(doc, pdoc.doc.Function):
        return {}

    types = {}
    for parameter in doc.signature.parameters.values():
        if parameter.annotation is not inspect.Parameter.empty:
            types[parameter.name] = format_type(parameter.annotation)
    return types


def table_code(text: str) -> str:
    """
    Inline code for in a markdown table cell. A <code> tag with a class is used instead of backticks,
    because pdoc turns `name` into a link when a documented object with that name exists.
    """
    if not text:
        return ""
    text = html.escape(text, quote=False).replace("|", "\|")
    return f'<code class="nolink">{text}</code>'


def args_table(section: str, types: Dict[str, str]) -> str:
    """Convert the body of an "Args:" section into a markdown table"""
    # Each argument starts on a non-indented line, indented lines below it continue its description
    arguments = []
    for line in dedent(section).splitlines():
        if not line.strip():
            continue
        if line.startswith((" ", "\t")) and arguments:
            arguments[-1] += " " + line.strip()
        else:
            arguments.append(line.strip())

    rows = ["| Name | Type | Description |", "| --- | --- | --- |"]
    for argument in arguments:
        name, _, description = argument.partition(":")
        name = name.strip()
        type_ = types.get(name.lstrip("*"), "")
        description = description.strip().replace("|", "\|")
        rows.append(f"| {table_code(name)} | {table_code(type_)} | {description} |")

    return "\n###### Arguments:\n\n" + "\n".join(rows) + "\n\n"


@pass_context
def docstring_to_markdown(context, doc: pdoc.doc.Doc) -> str:
    """Replacement for pdoc's to_markdown filter that receives the documented object instead of only its docstring"""
    types = parameter_types(doc)
    docstring = ARGS_SECTION.sub(lambda match: args_table(match[1], types), doc.docstring)
    return pdoc.docstrings.convert(docstring, "google", context["module"].source_file)


pdoc.render.env.filters["docstring_to_markdown"] = docstring_to_markdown


def generate_docs() -> bool:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    generate_index_template()

    all_modules = [module for _, entries in GROUPS for module, _ in entries]

    # Make the package importable regardless of the working directory
    sys.path.insert(0, str(ROOT))

    print("Generating API docs with pdoc...")
    pdoc.render.configure(docformat="google", template_directory=PDOC_THEME)
    try:
        pdoc.pdoc(*all_modules, output_directory=OUT_DIR)
    except Exception as e:
        print(f"ERROR: pdoc failed: {e}")
        return False

    print(f"  -> {OUT_DIR.relative_to(ROOT)}")
    return True


def update_sidebar(success: bool):
    api_link = "api/index.html" if success else "#"
    api_block = "\n".join([
        SIDEBAR_START,
        "",
        f'- <a href="{api_link}" target="_blank">API Reference</a>',
        "",
        SIDEBAR_END,
    ])

    sidebar = SIDEBAR.read_text(encoding="utf-8")

    if SIDEBAR_START in sidebar and SIDEBAR_END in sidebar:
        before = sidebar[:sidebar.index(SIDEBAR_START)]
        after  = sidebar[sidebar.index(SIDEBAR_END) + len(SIDEBAR_END):]
        sidebar = before.rstrip() + "\n\n" + api_block + after
    else:
        sidebar = sidebar.rstrip() + "\n\n" + api_block + "\n"

    SIDEBAR.write_text(sidebar, encoding="utf-8")
    print("Sidebar updated.")


if __name__ == "__main__":
    success = generate_docs()
    update_sidebar(success)
    print("Done.")
