"""
Validateur de scénario V2 (schéma JSON Draft 2020-12 + cohérence + règles de réalisation).

Utilisation en ligne de commande :
    python app/validator.py Json/schemas/exemple-scenario.json
    python app/validator.py Json/schemas/exemple-scenario.json --strict
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SCHEMA_PATH = Path(
    os.environ.get(
        "SCENARIO_SCHEMA_PATH",
        str(ROOT_DIR / "Json" / "schemas" / "scenario.schema.json"),
    )
)

CHAR_ID_RE = re.compile(r"^p([1-9]|1[0-2])$")
DIGIT_RE = re.compile(r"\d")

DEFAULT_CONFIG: dict[str, Any] = {
    "words_per_second": 4.0,
    "min_seconds": 65.0,
    "max_seconds": 120.0,
    "max_closeup_ratio": 0.15,
    "max_closeup_ratio_drama": 0.33,
    "drama_tones": ("horreur", "emotion", "heros_sombre"),
    "max_shock_faces": 2,
    "max_unique_locations": 5,
    "allow_consecutive_closeups": False,
    "supported_styles": ("3d_lowpoly",),
}

_SCHEMA_CACHE: dict[Path, Draft202012Validator] = {}


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.strip().lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _load_schema_validator(schema_path: Path) -> Draft202012Validator:
    resolved = schema_path.resolve()
    if resolved not in _SCHEMA_CACHE:
        if not resolved.exists():
            raise FileNotFoundError(f"Schéma introuvable : {resolved}")
        schema = json.loads(resolved.read_text(encoding="utf-8"))
        _SCHEMA_CACHE[resolved] = Draft202012Validator(schema)
    return _SCHEMA_CACHE[resolved]


def _format_json_path(path_parts: Any) -> str:
    if not path_parts:
        return "racine"
    out = ""
    for part in path_parts:
        if isinstance(part, int):
            out += f"[{part}]"
        else:
            out += f".{part}" if out else str(part)
    return out


def validate_scenario(
    scenario: dict[str, Any],
    *,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
    catalogue: dict[str, Any] | None = None,
    config: dict[str, Any] | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    """
    Valide un scénario V1 et renvoie :
      - valid: bool (False si erreurs bloquantes, ou si strict=True avec avertissements)
      - errors: list[str] (bloquantes : schéma JSON, IDs cassés, références invalides)
      - warnings: list[str] (règles de réalisation : durée, gros plans, chiffres, etc.)
      - stats: dict (métriques calculées avant rendu)
    """
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(scenario, dict):
        return {
            "valid": False,
            "errors": ["Le scénario doit être un objet JSON."],
            "warnings": [],
            "stats": {},
        }

    # 1. Validation stricte contre scenario.schema.json (Draft 2020-12)
    validator = _load_schema_validator(schema_path)
    schema_errors = sorted(validator.iter_errors(scenario), key=lambda e: list(e.path))
    for err in schema_errors:
        loc = _format_json_path(err.path)
        errors.append(f"[Schéma] {loc} : {err.message}")

    personnages = scenario.get("personnages") if isinstance(scenario.get("personnages"), list) else []
    scenes = scenario.get("scenes") if isinstance(scenario.get("scenes"), list) else []

    # 2. Cohérence des personnages & nouveaux objets
    char_ids: set[str] = set()
    heroes: list[str] = []
    for idx, p in enumerate(personnages):
        if not isinstance(p, dict):
            continue
        pid = p.get("id")
        if pid:
            if pid in char_ids:
                errors.append(f"[Personnages] ID dupliqué : '{pid}' (personnages[{idx}]).")
            char_ids.add(pid)
        if p.get("heros") is True:
            heroes.append(pid or f"personnages[{idx}]")

    if len(heroes) > 1:
        errors.append(f"[Personnages] Un seul héros récurrent autorisé (trouvés : {', '.join(heroes)}).")

    narrateur = scenario.get("narrateur")
    if isinstance(narrateur, dict) and narrateur.get("perso"):
        if narrateur["perso"] not in char_ids:
            errors.append(
                f"[Narrateur] Le personnage '{narrateur['perso']}' n'existe pas dans 'personnages'."
            )

    nouveaux_objets = scenario.get("nouveaux_objets") or []
    new_obj_ids: set[str] = set()
    for idx, obj in enumerate(nouveaux_objets):
        if not isinstance(obj, dict):
            continue
        oid = obj.get("id")
        if oid:
            if oid in new_obj_ids:
                errors.append(f"[Nouveaux objets] ID dupliqué : '{oid}' (nouveaux_objets[{idx}]).")
            new_obj_ids.add(oid)

    style = scenario.get("style")
    if style and style not in cfg["supported_styles"]:
        warnings.append(
            f"[Style] '{style}' n'est pas encore implémenté (disponible : {', '.join(cfg['supported_styles'])})."
        )

    # 3. Cohérence des scènes, caméra, actions et règles de réalisation
    total_words = 0
    total_beats = 0
    closeup_count = 0
    shock_count = 0
    unique_locations: set[str] = set()
    prev_plan: str | None = None

    for s_idx, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            continue

        lieu = scene.get("lieu")
        if lieu:
            unique_locations.add(lieu)

        has_crowd = isinstance(scene.get("foule"), dict)

        placement = scene.get("placement")
        if isinstance(placement, dict):
            for pid in placement:
                if pid not in char_ids:
                    errors.append(
                        f"[Scène {s_idx}] placement référence un personnage inconnu : '{pid}'."
                    )

        for o_idx, obj in enumerate(scene.get("objets") or []):
            if not isinstance(obj, dict):
                continue
            ou = obj.get("ou")
            if isinstance(ou, str) and CHAR_ID_RE.match(ou) and ou not in char_ids:
                errors.append(
                    f"[Scène {s_idx}] objets[{o_idx}].ou référence un personnage inconnu : '{ou}'."
                )

        temps_list = scene.get("temps") if isinstance(scene.get("temps"), list) else []
        for t_idx, beat in enumerate(temps_list):
            if not isinstance(beat, dict):
                continue
            total_beats += 1
            loc = f"scenes[{s_idx}].temps[{t_idx}]"

            parle = beat.get("parle")
            if isinstance(parle, str) and parle != "narrateur" and parle not in char_ids:
                errors.append(f"[{loc}] 'parle' référence un personnage inconnu : '{parle}'.")

            texte = beat.get("texte")
            if isinstance(texte, str):
                total_words += len(texte.split())
                if DIGIT_RE.search(texte):
                    warnings.append(
                        f"[{loc}] Chiffres détectés dans 'texte' (à écrire en lettres pour la voix et les sous-titres) : \"{texte}\"."
                    )

            cam = beat.get("camera")
            plan = cam.get("plan") if isinstance(cam, dict) else None
            if isinstance(cam, dict):
                cible = cam.get("cible")
                if isinstance(cible, str) and cible not in char_ids:
                    errors.append(f"[{loc}] camera.cible référence un personnage inconnu : '{cible}'.")
                if plan == "insert" and not cam.get("objet"):
                    errors.append(f"[{loc}] Un plan 'insert' doit préciser 'camera.objet'.")

            if plan == "gros_plan":
                closeup_count += 1
                if not cfg["allow_consecutive_closeups"] and prev_plan == "gros_plan":
                    warnings.append(f"[{loc}] Deux gros plans d'affilée (à éviter selon les règles).")
            prev_plan = plan

            for a_idx, act in enumerate(beat.get("actions") or []):
                if not isinstance(act, dict):
                    continue
                perso = act.get("perso")
                if perso == "foule":
                    if not has_crowd:
                        errors.append(
                            f"[{loc}].actions[{a_idx}] anime 'foule' mais la scène {s_idx} n'a pas de bloc 'foule'."
                        )
                elif isinstance(perso, str) and perso not in char_ids:
                    errors.append(
                        f"[{loc}].actions[{a_idx}].perso référence un personnage inconnu : '{perso}'."
                    )

                avec = act.get("avec")
                if isinstance(avec, str):
                    if avec not in char_ids:
                        errors.append(
                            f"[{loc}].actions[{a_idx}].avec référence un personnage inconnu : '{avec}'."
                        )
                    elif avec == perso:
                        warnings.append(
                            f"[{loc}].actions[{a_idx}] '{perso}' interagit avec lui-même ('avec')."
                        )

                expr = act.get("expression")
                if isinstance(expr, str) and _normalize(expr) == "choque":
                    shock_count += 1

            for e_idx, eff in enumerate(beat.get("effets") or []):
                if not isinstance(eff, dict):
                    continue
                sur = eff.get("sur")
                if isinstance(sur, str) and CHAR_ID_RE.match(sur) and sur not in char_ids:
                    errors.append(
                        f"[{loc}].effets[{e_idx}].sur référence un personnage inconnu : '{sur}'."
                    )

    # 4. Vérifications globales de réalisation
    estimated_seconds = round(total_words / cfg["words_per_second"], 1) if total_words else 0.0
    # Longueur BLOQUANTE : 65 à 120 s (soit 260 à 480 mots à 4 mots/s)
    min_words = int(cfg["min_seconds"] * cfg["words_per_second"])
    max_words = int(cfg["max_seconds"] * cfg["words_per_second"])
    if estimated_seconds < cfg["min_seconds"]:
        errors.append(
            f"[Durée] {total_words} mots (~{estimated_seconds} s) : trop court, minimum {cfg['min_seconds']:.0f} s ({min_words} mots)."
        )
    elif estimated_seconds > cfg["max_seconds"]:
        errors.append(
            f"[Durée] {total_words} mots (~{estimated_seconds} s) : trop long, maximum {cfg['max_seconds']:.0f} s ({max_words} mots)."
        )

    closeup_ratio = round(closeup_count / total_beats, 3) if total_beats else 0.0
    ton = scenario.get("ton")
    max_ratio = (
        cfg["max_closeup_ratio_drama"]
        if ton in cfg["drama_tones"]
        else cfg["max_closeup_ratio"]
    )
    if total_beats and closeup_ratio > max_ratio:
        warnings.append(
            f"[Caméra] Part de gros plans trop élevée : {closeup_ratio:.0%} ({closeup_count}/{total_beats}, max conseillé {max_ratio:.0%})."
        )

    if shock_count > cfg["max_shock_faces"]:
        warnings.append(
            f"[Visages] Trop d'expressions 'choque' : {shock_count} (max conseillé : {cfg['max_shock_faces']})."
        )

    if len(unique_locations) > cfg["max_unique_locations"]:
        warnings.append(
            f"[Lieux] {len(unique_locations)} lieux distincts (max conseillé : {cfg['max_unique_locations']} pour garder la cohérence)."
        )

    # 5. Vérification optionnelle contre catalogue.json
    if catalogue:
        _check_catalogue(scenario, catalogue, new_obj_ids, errors)

    is_valid = len(errors) == 0 and (not strict or len(warnings) == 0)
    return {
        "valid": is_valid,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "word_count": total_words,
            "estimated_seconds": estimated_seconds,
            "scene_count": len(scenes),
            "unique_locations": len(unique_locations),
            "beat_count": total_beats,
            "character_count": len(personnages),
            "closeup_ratio": closeup_ratio,
            "shock_count": shock_count,
        },
    }


def _check_catalogue(
    scenario: dict[str, Any],
    catalogue: dict[str, Any],
    new_obj_ids: set[str],
    errors: list[str],
) -> None:
    def check(section: str, value: str | None, context: str, extra: set[str] | None = None) -> None:
        if not value or section not in catalogue:
            return
        allowed = set(catalogue[section]) | (extra or set())
        if value not in allowed:
            errors.append(f"[Catalogue:{section}] '{value}' introuvable ({context}).")

    musique = scenario.get("musique")
    if musique and musique != "aucune":
        check("musiques", musique, "musique")

    narrateur = scenario.get("narrateur") or {}
    check("voix", narrateur.get("voix"), "narrateur.voix")

    for idx, p in enumerate(scenario.get("personnages") or []):
        check("personnages", p.get("modele"), f"personnages[{idx}].modele")
        check("voix", p.get("voix"), f"personnages[{idx}].voix")
        check("cheveux", p.get("cheveux"), f"personnages[{idx}].cheveux")
        check("tenues", p.get("tenue"), f"personnages[{idx}].tenue")

    for idx, obj in enumerate(scenario.get("nouveaux_objets") or []):
        check("objets", obj.get("remplacant"), f"nouveaux_objets[{idx}].remplacant")

    for s_idx, scene in enumerate(scenario.get("scenes") or []):
        check("lieux", scene.get("lieu"), f"scenes[{s_idx}].lieu")
        foule = scene.get("foule") or {}
        if foule.get("modele") and foule.get("modele") != "mixte":
            check("personnages", foule.get("modele"), f"scenes[{s_idx}].foule.modele")
        for o_idx, obj in enumerate(scene.get("objets") or []):
            check("objets", obj.get("id"), f"scenes[{s_idx}].objets[{o_idx}].id", extra=new_obj_ids)
        for t_idx, beat in enumerate(scene.get("temps") or []):
            loc = f"scenes[{s_idx}].temps[{t_idx}]"
            check("sons", beat.get("son"), f"{loc}.son")
            check("stickers", beat.get("sticker"), f"{loc}.sticker")
            for e_idx, eff in enumerate(beat.get("effets") or []):
                check("effets", eff.get("id"), f"{loc}.effets[{e_idx}].id")
            for a_idx, act in enumerate(beat.get("actions") or []):
                check("animations", act.get("anim"), f"{loc}.actions[{a_idx}].anim")
                check("expressions", act.get("expression"), f"{loc}.actions[{a_idx}].expression")
                check("objets", act.get("objet"), f"{loc}.actions[{a_idx}].objet", extra=new_obj_ids)


def main() -> None:
    parser = argparse.ArgumentParser(description="Valide un fichier scénario V1.")
    parser.add_argument("scenario_file", type=Path, help="Chemin vers le JSON du scénario.")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA_PATH, help="Chemin du schéma JSON.")
    parser.add_argument("--catalogue", type=Path, default=None, help="Chemin optionnel vers catalogue.json.")
    parser.add_argument("--strict", action="store_true", help="Échoue aussi sur les avertissements.")
    args = parser.parse_args()

    scenario = json.loads(args.scenario_file.read_text(encoding="utf-8"))
    catalogue = json.loads(args.catalogue.read_text(encoding="utf-8")) if args.catalogue else None
    result = validate_scenario(scenario, schema_path=args.schema, catalogue=catalogue, strict=args.strict)

    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["valid"] else 1)


if __name__ == "__main__":
    main()