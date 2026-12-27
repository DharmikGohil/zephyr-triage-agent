"""Build every data file from a git clone of Zephyr. No GitHub API and no hand labelling.

Where the ground truth comes from:
1. Release notes 2.6 to 3.3 list the issues each release fixed, with their titles.
2. Commit messages say which issue they fix ("Fixes #12345").
3. The files that commit changed are matched against MAINTAINERS.yml, which gives area labels.

So an issue's label is the area whose code had to change to fix it.

    uv run python scripts/build_corpus.py --zephyr ../../zephyr
"""

import argparse
import json
import re
import subprocess
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from rdflib import OWL, RDF, RDFS, Graph, Literal, Namespace, URIRef

RELEASES = ("2.6", "2.7", "3.0", "3.1", "3.2", "3.3")
DOC_FOLDERS = ("services", "kernel", "hardware", "build", "develop")
MAX_FILES_PER_FIX = 40  # bigger commits are tree-wide changes and say nothing about the area
SUPPORT_FOLDERS = ("tests/", "samples/", "doc/", "boards/")
IGNORED_AREAS = {"area: MAINTAINER File"}
TRAIN_SHARE, DEV_SHARE = 0.6, 0.2
FIXES = re.compile(
    r"(?:fix(?:e[sd])?|close[sd]?|resolve[sd]?):?\s+(?:zephyrproject-rtos/zephyr)?#(\d+)", re.I
)
RELEASE_ISSUE = re.compile(r"^\* :github:`(\d+)` - (.*(?:\n  +.*)*)", re.M)
Z = Namespace("https://github.com/DharmikGohil/zephyr-triage-agent/ontology#")


@dataclass
class Area:
    name: str
    labels: list[str]
    files: list[re.Pattern[str]]
    excluded: list[re.Pattern[str]]
    regexes: list[re.Pattern[str]]
    paths: list[str]

    def covers(self, path: str) -> bool:
        included = any(p.match(path) for p in self.files) or any(
            p.search(path) for p in self.regexes
        )
        return included and not any(p.match(path) for p in self.excluded)


@dataclass
class Commit:
    sha: str
    message: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)


def path_pattern(glob: str) -> re.Pattern[str]:
    """MAINTAINERS.yml rule: a trailing slash covers a whole folder, otherwise match exactly."""
    body = re.escape(glob).replace(r"\*", "[^/]*")
    return re.compile(body if glob.endswith("/") else body + r"\Z")


def load_areas(zephyr: Path) -> list[Area]:
    raw: dict[str, Any] = yaml.safe_load((zephyr / "MAINTAINERS.yml").read_text())
    return [
        Area(
            name=name,
            labels=entry.get("labels", []),
            files=[path_pattern(g) for g in entry.get("files", [])],
            excluded=[path_pattern(g) for g in entry.get("files-exclude", [])],
            regexes=[re.compile(r) for r in entry.get("files-regex", [])],
            paths=entry.get("files", []),
        )
        for name, entry in raw.items()
        if entry.get("labels")
    ]


def git(zephyr: Path, *args: str) -> str:
    command = ["git", "-C", str(zephyr), *args]
    result = subprocess.run(command, check=True, capture_output=True, errors="replace")
    return result.stdout


def read_commits(zephyr: Path, ref: str) -> Iterable[Commit]:
    log = git(
        zephyr, "log", ref, "--no-merges", "--since=2020-06-01", "--until=2023-06-01",
        "--name-only", "--format=@@%H%n%B%n@@FILES",
    )  # fmt: skip
    commit: Commit | None = None
    in_files = False
    for line in log.splitlines():
        if re.fullmatch(r"@@[0-9a-f]{40}", line):
            if commit:
                yield commit
            commit, in_files = Commit(line[2:]), False
        elif line == "@@FILES":
            in_files = True
        elif commit and line:
            (commit.files if in_files else commit.message).append(line)
    if commit:
        yield commit


def current_path(path: str) -> str:
    """Public headers moved from include/ to include/zephyr/ in release 3.1."""
    return re.sub(r"^include/(?!zephyr/)", "include/zephyr/", path)


def labels_for(files: list[str], areas: list[Area]) -> list[str]:
    """Labels of the changed files, most-changed first. Tests and boards count only alone."""
    core = [f for f in files if not f.startswith(SUPPORT_FOLDERS)] or files
    counts: Counter[str] = Counter()
    for path in core:
        counts.update({label for a in areas if a.covers(current_path(path)) for label in a.labels})
    return [label for label, _ in counts.most_common()]


def build_issues(zephyr: Path, ref: str, areas: list[Area]) -> list[dict[str, Any]]:
    titles: dict[int, tuple[str, str]] = {}
    for release in RELEASES:
        notes = (zephyr / f"doc/releases/release-notes-{release}.rst").read_text()
        for number, title in RELEASE_ISSUE.findall(notes):
            titles[int(number)] = (" ".join(title.split()), release)
    fixes: dict[int, list[Commit]] = defaultdict(list)
    for commit in read_commits(zephyr, ref):
        for number in {int(n) for n in FIXES.findall("\n".join(commit.message))}:
            if number in titles:
                fixes[number].append(commit)

    issues = []
    for number in sorted(fixes):
        files = [f for c in fixes[number] for f in c.files]
        labels = labels_for(files, areas) if len(files) <= MAX_FILES_PER_FIX else []
        area_labels = [x for x in labels if x.startswith("area: ") and x not in IGNORED_AREAS]
        if not area_labels:
            continue
        title, release = titles[number]
        issues.append(
            {
                "number": number,
                "title": title,
                "release": release,
                "areas": area_labels,
                "platforms": [x for x in labels if x.startswith("platform: ")],
                "fixes": [{"sha": c.sha, "subject": c.message[0]} for c in fixes[number]],
            }
        )
    return issues


def build_docs(zephyr: Path, areas: list[Area]) -> list[dict[str, Any]]:
    docs = []
    for folder in DOC_FOLDERS:
        for path in sorted((zephyr / "doc" / folder).rglob("*.rst")):
            relative = str(path.relative_to(zephyr))
            text = path.read_text(errors="replace")
            heading = re.search(r"^(\S.*)\n[#*=\-~^]{3,}\s*$", text, re.M)
            page = relative.removeprefix("doc/").removesuffix(".rst")
            docs.append(
                {
                    "path": relative,
                    "title": heading.group(1).strip() if heading else path.stem,
                    "url": f"https://docs.zephyrproject.org/latest/{page}.html",
                    "areas": [x for x in labels_for([relative], areas) if x.startswith("area: ")],
                    "text": text,
                }
            )
    return docs


def node(kind: str, name: str) -> URIRef:
    return Z[f"{kind}_{re.sub(r'[^A-Za-z0-9]+', '_', name)}"]


class OntologyBuilder:
    """Board -> SoC -> series -> family, SoC -> platform label, and driver -> area label."""

    def __init__(self) -> None:
        self.graph = Graph()
        self.platform_labels: list[str] = []  # of the soc.yml being read
        self.graph.bind("z", Z)
        self._schema()

    def _schema(self) -> None:
        for name in ("Hardware", "Vendor", "Label", "Driver"):
            self.graph.add((Z[name], RDF.type, OWL.Class))
        for name in ("Board", "Soc", "Series", "Family"):
            self.graph.add((Z[name], RDF.type, OWL.Class))
            self.graph.add((Z[name], RDFS.subClassOf, Z.Hardware))
        self.graph.add((Z.partOf, RDF.type, OWL.TransitiveProperty))
        for name, domain, range_ in (
            ("hasSoc", "Board", "Soc"),
            ("partOf", "Hardware", "Hardware"),
            ("madeBy", "Hardware", "Vendor"),
            ("platformLabel", "Soc", "Label"),
            ("areaLabel", "Driver", "Label"),
        ):
            self.graph.add((Z[name], RDF.type, OWL.ObjectProperty))
            self.graph.add((Z[name], RDFS.domain, Z[domain]))
            self.graph.add((Z[name], RDFS.range, Z[range_]))

    def add(self, kind: str, name: str) -> URIRef:
        uri = node(kind, name)
        self.graph.add((uri, RDF.type, Z[kind]))
        self.graph.add((uri, RDFS.label, Literal(name)))
        return uri

    def add_socs(self, socs: list[dict[str, Any]], parent: URIRef | None, vendor: URIRef) -> None:
        for soc in socs:
            uri = self.add("Soc", soc["name"])
            self.graph.add((uri, Z.madeBy, vendor))
            for label in self.platform_labels:
                self.graph.add((uri, Z.platformLabel, self.add("Label", label)))
            if parent:
                self.graph.add((uri, Z.partOf, parent))

    def add_series(self, items: list[dict[str, Any]], parent: URIRef | None, v: URIRef) -> None:
        for item in items:
            uri = self.add("Series", item["name"])
            self.graph.add((uri, Z.madeBy, v))
            if parent:
                self.graph.add((uri, Z.partOf, parent))
            self.add_socs(item.get("socs", []), uri, v)


def build_ontology(zephyr: Path, ref: str, areas: list[Area]) -> Graph:
    builder = OntologyBuilder()
    graph = builder.graph

    def vendor_of(path: Path, root: str) -> URIRef:
        name = path.relative_to(zephyr / root).parts[0]
        return builder.add("Vendor", name)

    for path in sorted((zephyr / "soc").rglob("soc.yml")):
        data = yaml.safe_load(path.read_text()) or {}
        vendor = vendor_of(path, "soc")
        labels = labels_for([str(path.relative_to(zephyr))], areas)
        builder.platform_labels = [x for x in labels if x.startswith("platform: ")]
        for family in data.get("family", []):
            uri = builder.add("Family", family["name"])
            graph.add((uri, Z.madeBy, vendor))
            builder.add_series(family.get("series", []), uri, vendor)
            builder.add_socs(family.get("socs", []), uri, vendor)
        builder.add_series(data.get("series", []), None, vendor)
        builder.add_socs(data.get("socs", []), None, vendor)

    for path in sorted((zephyr / "boards").rglob("board.yml")):
        data = yaml.safe_load(path.read_text()) or {}
        for board in data.get("boards", [data["board"]] if "board" in data else []):
            uri = builder.add("Board", board["name"])
            graph.add((uri, Z.madeBy, vendor_of(path, "boards")))
            for soc in board.get("socs", []):
                graph.add((uri, Z.hasSoc, builder.add("Soc", soc["name"])))

    for file in git(zephyr, "ls-tree", "-r", "--name-only", ref, "drivers/").splitlines():
        if not file.endswith(".c"):
            continue
        labels = [x for x in labels_for([file], areas) if x.startswith("area: ")]
        if labels:
            driver = builder.add("Driver", Path(file).stem)
            for label in labels:
                graph.add((driver, Z.areaLabel, builder.add("Label", label)))
    return graph


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print(f"{path}: {len(rows)} rows")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zephyr", type=Path, required=True)
    parser.add_argument("--ref", default="HEAD", help="commit whose history is read")
    parser.add_argument("--out", type=Path, default=Path("data"))
    args = parser.parse_args()

    areas = load_areas(args.zephyr)
    issues = build_issues(args.zephyr, args.ref, areas)
    # Split by age, never at random: the agent may only learn from issues older than the test.
    train_end = int(len(issues) * TRAIN_SHARE)
    dev_end = int(len(issues) * (TRAIN_SHARE + DEV_SHARE))
    write_jsonl(args.out / "corpus/issues.jsonl", issues[:train_end])
    write_jsonl(args.out / "golden/dev.jsonl", issues[train_end:dev_end])
    write_jsonl(args.out / "golden/test.jsonl", issues[dev_end:])
    write_jsonl(args.out / "corpus/docs.jsonl", build_docs(args.zephyr, areas))
    profiles: dict[str, dict[str, set[str]]] = defaultdict(lambda: {"names": set(), "paths": set()})
    for area in areas:
        for label in area.labels:
            if label.startswith("area: ") and label not in IGNORED_AREAS:
                profiles[label]["names"].add(area.name)
                profiles[label]["paths"].update(area.paths)
    write_jsonl(
        args.out / "corpus/areas.jsonl",
        [
            {"label": k, "names": sorted(v["names"]), "paths": sorted(v["paths"])}
            for k, v in sorted(profiles.items())
        ],
    )
    ontology = build_ontology(args.zephyr, args.ref, areas)
    path = args.out / "ontology/zephyr.ttl"
    path.parent.mkdir(parents=True, exist_ok=True)
    ontology.serialize(path, format="turtle")
    print(f"{path}: {len(ontology)} triples")
    source = {
        "repo": "zephyrproject-rtos/zephyr",
        "commit": git(args.zephyr, "rev-parse", args.ref),
    }
    (args.out / "SOURCE.json").write_text(json.dumps(source, indent=2).replace("\\n", "") + "\n")


if __name__ == "__main__":
    main()
