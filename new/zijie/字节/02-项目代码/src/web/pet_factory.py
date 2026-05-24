"""
Stage-1 custom pet factory.

This module intentionally does not call any image generation model. It creates
a stable manifest that points at the bundled demo asset families, so the Web
and desktop clients can already consume a custom-pet asset pack.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from config import Config
from personality_presets import validate_personality


GENERATED_PETS_DIR = os.path.join(Config.BASE_DIR, "static", "generated_pets")


DEMO_ASSET_FAMILIES = {
    "greenie": {
        "displayName": "绿萝专属精灵",
        "base": "/static/images/pets/pet_pothos_happy.gif",
        "states": {
            "happy": "/static/images/pets/pet_pothos_happy.gif",
            "thirsty": "/static/images/pets/pet_pothos_sad.gif",
            "sick": "/static/images/pets/pet_pothos_sick.gif",
            "sleep": "/static/images/pets/pet_pothos_sleepy.gif",
            "dying": "/static/images/pets/pet_pothos_dying.gif",
        },
    },
    "succy": {
        "displayName": "多肉专属精灵",
        "base": "/static/images/pets/pet_succy_happy.gif",
        "states": {
            "happy": "/static/images/pets/pet_succy_happy.gif",
            "thirsty": "/static/images/pets/pet_succy_thirsty.gif",
            "sick": "/static/images/pets/pet_succy_sick.gif",
            "sleep": "/static/images/pets/pet_succy_sleepy.gif",
            "dying": "/static/images/pets/pet_succy_sad.gif",
        },
    },
}

PET_UUID_RE = re.compile(r"^pet_[0-9]{8}_[0-9a-f]{8}$")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _new_pet_uuid() -> str:
    date_part = datetime.now().strftime("%Y%m%d")
    random_part = uuid.uuid4().hex[:8]
    return f"pet_{date_part}_{random_part}"


def _normalize_plant_profile(plant_profile: dict[str, Any] | None) -> dict[str, Any]:
    raw = plant_profile or {}
    plant_name = (
        raw.get("plantName")
        or raw.get("plant_name")
        or raw.get("name")
        or "未知植物"
    )
    visible_traits = (
        raw.get("visibleTraits")
        or raw.get("observed_features")
        or raw.get("observedFeatures")
        or []
    )
    if isinstance(visible_traits, str):
        visible_traits = [visible_traits]

    return {
        "plantName": str(plant_name).strip() or "未知植物",
        "plantProfile": raw.get("plantProfile") or raw.get("plant_profile") or "",
        "confidence": raw.get("confidence"),
        "leafShape": raw.get("leafShape") or raw.get("leaf_shape") or "",
        "mainColor": raw.get("mainColor") or raw.get("main_color") or "",
        "potColor": raw.get("potColor") or raw.get("pot_color") or "",
        "visibleTraits": visible_traits,
        "likelyCandidates": raw.get("likelyCandidates") or raw.get("likely_candidates") or [],
        "uncertaintyReason": raw.get("uncertaintyReason") or raw.get("uncertainty_reason") or "",
    }


def _profile_search_text(profile_or_name: dict[str, Any] | str | None) -> str:
    if isinstance(profile_or_name, dict):
        parts: list[str] = []
        for key in ("plantName", "plant_name", "name", "plantProfile", "plant_profile", "leafShape", "leaf_shape"):
            value = profile_or_name.get(key)
            if value:
                parts.append(str(value))

        traits = profile_or_name.get("visibleTraits") or profile_or_name.get("observed_features") or []
        if isinstance(traits, str):
            parts.append(traits)
        else:
            parts.extend(str(item) for item in traits if item)

        candidates = profile_or_name.get("likelyCandidates") or profile_or_name.get("likely_candidates") or []
        for candidate in candidates if isinstance(candidates, list) else []:
            if isinstance(candidate, dict):
                parts.extend(str(candidate.get(key, "")) for key in ("name", "reason") if candidate.get(key))
            elif candidate:
                parts.append(str(candidate))
        return " ".join(parts)

    return str(profile_or_name or "")


def match_demo_asset_family(profile_or_name: dict[str, Any] | str | None) -> str:
    """Map demo asset families from plant name and visible botanical traits."""
    text = _profile_search_text(profile_or_name).lower()
    succy_keywords = (
        "多肉", "石莲", "拟石莲", "莲座", "景天", "玉露",
        "echeveria", "succulent",
    )
    greenie_keywords = ("绿萝", "pothos", "epipremnum")

    if any(keyword in text for keyword in succy_keywords):
        return "succy"
    if any(keyword in text for keyword in greenie_keywords):
        return "greenie"
    return "greenie"


def _normalize_main_color(value: str | None, warnings: list[str]) -> str | None:
    if not value:
        return None
    color = str(value).strip()
    if re.fullmatch(r"#?[0-9a-fA-F]{6}", color):
        return color if color.startswith("#") else f"#{color}"
    warnings.append("mainColor ignored because it is not a 6-digit hex color")
    return None


def _manifest_path(pet_uuid: str) -> str:
    return os.path.join(GENERATED_PETS_DIR, pet_uuid, "manifest.json")


def load_manifest(pet_uuid: str) -> dict[str, Any] | None:
    if not PET_UUID_RE.fullmatch(pet_uuid or ""):
        return None
    path = _manifest_path(pet_uuid)
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def create_pet_manifest(
    *,
    plant_profile: dict[str, Any] | None,
    pet_name: str,
    personality: str,
    main_color: str | None = None,
) -> dict[str, Any]:
    """
    Create a Stage-1 custom pet manifest and return both manifest and petData.
    """
    warnings: list[str] = []
    normalized_profile = _normalize_plant_profile(plant_profile)
    normalized_personality = validate_personality(personality)
    color_tweak = _normalize_main_color(
        main_color or normalized_profile.get("mainColor"),
        warnings,
    )

    asset_family = match_demo_asset_family(normalized_profile)
    family_assets = DEMO_ASSET_FAMILIES[asset_family]
    pet_uuid = _new_pet_uuid()
    manifest_url = f"/static/generated_pets/{pet_uuid}/manifest.json"
    created_at = _utc_now()

    manifest = {
        "schemaVersion": 1,
        "stage": "stage_1_demo_asset_reference",
        "petUuid": pet_uuid,
        "petName": pet_name,
        "personality": normalized_personality,
        "assetFamily": asset_family,
        "fallbackPetId": asset_family,
        "petType": family_assets["displayName"],
        "plantProfile": normalized_profile,
        "customization": {
            "mainColor": color_tweak,
        },
        "base": family_assets["base"],
        "states": family_assets["states"],
        "createdAt": created_at,
        "validation": {
            "ok": True,
            "warnings": warnings,
        },
    }

    pet_dir = os.path.dirname(_manifest_path(pet_uuid))
    os.makedirs(pet_dir, exist_ok=True)
    with open(_manifest_path(pet_uuid), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    pet_data = {
        "petId": pet_uuid,
        "petUuid": pet_uuid,
        "fallbackPetId": asset_family,
        "petName": pet_name,
        "personality": normalized_personality,
        "petType": family_assets["displayName"],
        "plantName": normalized_profile["plantName"],
        "plantProfile": normalized_profile,
        "petImage": family_assets["states"]["happy"],
        "lastWateredAt": None,
        "assetPack": {
            "status": "ready",
            "stage": "stage_1",
            "assetFamily": asset_family,
            "manifestUrl": manifest_url,
        },
    }

    return {
        "success": True,
        "petUuid": pet_uuid,
        "fallbackPetId": asset_family,
        "assetFamily": asset_family,
        "manifestUrl": manifest_url,
        "manifest": manifest,
        "petData": pet_data,
    }
