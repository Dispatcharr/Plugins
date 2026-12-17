"""Runtime manifest discovery shared by validation and publishing."""

from __future__ import annotations

import json
import os
from typing import Any

from . import capabilities
from .core.version import higher_dispatcharr_version


def effective_min_dispatcharr_version(catalog: dict[str, Any], manifest: dict[str, Any] | None) -> str:
    """Combine the catalog, runtime schema and declared capability floors."""
    minimum = str(catalog.get("min_dispatcharr_version") or "")
    if manifest is None or not capabilities.manifest_version_is_valid(manifest):
        return minimum
    schema_minimum = capabilities.manifest_version_min_app_version(
        capabilities.parse_manifest_version(manifest)
    )
    minimum = higher_dispatcharr_version(minimum, schema_minimum) or ""
    declared = manifest.get("capabilities")
    if isinstance(declared, list):
        for value in declared:
            if isinstance(value, str):
                minimum = higher_dispatcharr_version(
                    minimum, capabilities.CAPABILITY_MIN_APP_VERSIONS.get(value)
                ) or ""
    # When frontend inference is enabled, apply its capability floor here too.
    # if isinstance(manifest.get("frontend"), dict) and frontend_contract_for_manifest_version(capabilities.parse_manifest_version(manifest)) is not None:
    #     minimum = higher_dispatcharr_version(minimum, capabilities.CAPABILITY_MIN_APP_VERSIONS.get("plugin_frontend")) or ""
    return minimum


def load(plugin_dir: str, catalog: dict[str, Any]) -> dict[str, Any] | None:
    """Return the release sidecar or a catalog with an explicit schema version.

    An external sidecar without a schema version represents legacy version 0.
    Local plugins use their catalog only when it declares ``manifest_version``.
    """
    if catalog.get("source_type") == "external":
        sidecar = os.path.join(plugin_dir, ".dispatcharr-runtime-manifest.json")
        try:
            with open(sidecar, encoding="utf-8") as fh:
                fetched = json.load(fh)
        except (OSError, json.JSONDecodeError):
            fetched = None
        if isinstance(fetched, dict):
            return fetched

    return catalog if "manifest_version" in catalog else None


def load_for_compatibility(plugin_dir: str, catalog: dict[str, Any]) -> dict[str, Any] | None:
    """Include local legacy manifests when checking capability version floors."""
    if catalog.get("source_type") != "external":
        return catalog
    return load(plugin_dir, catalog)
