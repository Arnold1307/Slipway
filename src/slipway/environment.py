"""Umgebungsdateien: der gewollte Zustand je Dienst und Umgebung."""

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ENVIRONMENTS = ("dev", "staging", "production")
ORDER = {"staging": "dev", "production": "staging"}
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
VERSION = re.compile(r"\d+\.\d+\.\d+")
SECRET_NAME = re.compile(r"PASSWORD|SECRET|TOKEN|PRIVATE_KEY|API_?KEY", re.IGNORECASE)
KNOWN = {"service", "version", "gate3_ref", "image", "artifact_digest", "config", "secrets", "flags", "health",
         "target", "tests", "spec"}
STAGES = {"staging": ["unit", "service", "contract"], "production": ["unit", "service", "contract", "e2e"]}


@dataclass(frozen=True)
class Environment:
    path: Path
    name: str
    service: str
    version: str
    image: str
    digest: str
    health: dict = field(default_factory=dict)
    target: dict = field(default_factory=dict)
    flags: str | None = None
    tests: list[str] = field(default_factory=list)
    gate3_ref: str | None = None
    spec: str | None = None

    @property
    def release_id(self) -> str:
        return f"{self.service}@{self.version}"

    @property
    def reference(self) -> str:
        return f"{self.image}@{self.digest}"


def load(path: Path) -> Environment:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: keine Umgebungsdatei")
    name, errors = path.parent.name, []
    if name not in ENVIRONMENTS:
        errors.append(f"Ordner muss eine Umgebung sein: {', '.join(ENVIRONMENTS)}")
    if unknown := set(data) - KNOWN:
        errors.append(f"unbekannt: {', '.join(sorted(unknown))}")
    errors += [f"{key} fehlt" for key in ("service", "version", "image", "artifact_digest") if not data.get(key)]
    if data.get("version") and not VERSION.fullmatch(str(data["version"])):
        errors.append("version muss MAJOR.MINOR.PATCH sein")
    if "gate3_ref" in data and (not isinstance(data["gate3_ref"], str) or not data["gate3_ref"].strip()):
        errors.append("gate3_ref muss ein nichtleerer SpecLab-Releaseverweis sein")
    if "spec" in data and (not isinstance(data["spec"], str) or not data["spec"].strip()):
        errors.append("spec muss der Pfad zur Spec mit den Akzeptanzkriterien sein")
    if data.get("artifact_digest") and not DIGEST.fullmatch(str(data["artifact_digest"])):
        errors.append("artifact_digest muss sha256: und 64 Hex-Zeichen haben")
    for key, value in (data.get("config") or {}).items():
        if SECRET_NAME.search(key) and value and not str(value).startswith("/run/secrets/"):
            errors.append(f"config.{key} sieht nach einem Geheimnis aus, gehört unter secrets")
    if errors:
        raise ValueError(f"{path}: {'; '.join(errors)}")
    return Environment(path, name, data["service"], str(data["version"]), data["image"], data["artifact_digest"],
                       data.get("health") or {}, data.get("target") or {}, data.get("flags"),
                       data.get("tests") or STAGES.get(name, []), data.get("gate3_ref"), data.get("spec"))


def update(path: Path, version: str, digest: str) -> None:
    """Ändert nur zwei Zeilen, damit Kommentare und Reihenfolge im PR stehen bleiben."""
    with path.open(encoding="utf-8", newline="") as stream:
        text = stream.read()
    for key, value in (("version", version), ("artifact_digest", digest)):
        text, count = re.subn(rf"^({key}:[ \t]*)[^\s#]+", rf"\g<1>{value}", text, flags=re.MULTILINE)
        if count != 1:
            raise ValueError(f"{path}: {key} steht {count}-mal in der Datei, erwartet genau 1")
    with path.open("w", encoding="utf-8", newline="") as stream:
        stream.write(text)


def promote(source: Path, target: Path) -> Environment:
    origin, goal = load(source), load(target)
    if origin.service != goal.service:
        raise ValueError(f"{origin.service} und {goal.service} sind verschiedene Dienste")
    if ORDER.get(goal.name) != origin.name:
        raise ValueError(f"Nach {goal.name} geht es nur aus {ORDER.get(goal.name, 'keiner Umgebung')}")
    update(target, origin.version, origin.digest)
    return load(target)
