"""Title Swapper - a Dispatcharr plugin.

Replaces generic sports titles with the matchup. When a program's title is on
your list (e.g. "College Football"), the matchup is taken from its subtitle or
description and becomes the title: "Army Black Knights vs Virginia Tech Hokies".

Edits programs in place on your real EPG. It never creates EPG sources and
never touches channel assignments. Each changed program carries its original
text, and disabling or deleting the plugin puts it back.
"""
import copy
import json
import logging
import os
import re

# Refresh-triggered runs happen in Dispatcharr's Celery worker, which logs at
# WARNING by default, so the important lines below use warning().
logger = logging.getLogger("plugins.title_swapper")

# Key inside ProgramData.custom_properties holding the original values.
# Never rename this: older swaps could no longer be undone.
MARKER = "title_swapper"

BATCH_SIZE = 500
SAMPLE_COUNT = 5
SUGGEST_COUNT = 15
SUGGESTIONS = "_suggestions"  # saved with the settings, not shown as a field
TITLE_LIMIT = 255  # ProgramData.title max_length

DEFAULTS = {
    "titles": "College Football",
    "max_len": 80,
    "auto": True,
    "dry_run": True,
}

# plugin.json is the single place that defines the settings page and buttons.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "plugin.json"), encoding="utf-8") as _f:
    MANIFEST = json.load(_f)


def _truthy(value):
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def parse_titles(value):
    """Titles from the settings box: one per line, or separated by commas.

    A line in double quotes is kept whole, for the rare title containing a comma.
    """
    titles = []
    for line in str(value or "").splitlines():
        line = line.strip()
        if len(line) > 2 and line[0] == line[-1] == '"':
            titles.append(line[1:-1].strip())
        else:
            titles += [t.strip() for t in line.split(",")]
    return [t for t in titles if t]


def listed_titles(settings):
    """Every title to replace: typed in the box, plus picked from the suggestions."""
    titles = parse_titles(settings.get("titles"))
    seen = {t.lower() for t in titles}
    for title in settings.get("add_titles") or []:
        if title.strip().lower() not in seen:
            seen.add(title.strip().lower())
            titles.append(title.strip())
    return titles


def _plugin_key():
    try:
        from apps.plugins.context import current_plugin_key

        key = current_plugin_key()
        if key:
            return key
    except ImportError:
        pass
    # Same rule Dispatcharr uses: folder name, lowercased, spaces to underscores.
    folder = os.path.basename(os.path.dirname(os.path.abspath(__file__)))
    return folder.replace(" ", "_").lower()


def _refresh_guide_cache():
    """Drop the cached XMLTV output so players see the change right away."""
    try:
        from apps.output.streaming_chunk_cache import invalidate_epg_chunk_cache
    except ImportError:
        return  # older Dispatcharr: the cache simply expires on its own
    invalidate_epg_chunk_cache()


# "Army vs. Virginia Tech", "TCU at NC State", "Ohio State @ Michigan"
_MATCHUP = re.compile(r"\S\s+(?:vs?\.?|at|@)\s+\S", re.IGNORECASE)
_VERSUS = re.compile(r"\s(?:vs\.?|@)\s", re.IGNORECASE)
# "From Salem Stadium in Salem, Va." names a venue, not a matchup.
_VENUE = re.compile(r"^(?:live\s+)?(?:from|at)\s", re.IGNORECASE)

_VERBS = (
    r"takes? on|plays? against|plays? host to|plays?|faces? off (?:against|with)|faces?|"
    r"squares? off (?:against|with)|goes up against|go up against|lines? up against|"
    r"battles?|hosts?|visits?|meets?|clash(?:es)? with|challenges?|opposes?|"
    r"travels? to(?: face| play| take on)?"
)
_END = r"(?=\s+(?:in|at|from|on|during|for|to|as|with|when|while|after|inside)\b|\s*[,;:!?]|\.(?:\s|$)|\s*$)"
_TEAM = r"(?:No\. ?\d+ )?[A-Z0-9][^,;:!?]{1,58}?"
# "The Army Black Knights take on the Virginia Tech Hokies in the ..."
_SENTENCE = re.compile(rf"^(?:[Tt]he )?({_TEAM}) (?:{_VERBS}) (?:the )?({_TEAM}){_END}")
# "The Army Black Knights and the Virginia Tech Hokies meet in the ..."
_PAIR = re.compile(
    rf"^(?:[Tt]he )?({_TEAM}) and (?:the )?({_TEAM}) (?:meet|face off|square off|clash|battle|play)\b"
)
_RECORD = re.compile(r"\s*\(\d+-\d+(?:-\d+)?(?:,[^)]*)?\)")  # "(8-4)"


def find_matchup(sub_title, description):
    """Return (matchup, where it came from), or (None, None)."""
    sub = " ".join((sub_title or "").split())
    if _MATCHUP.search(sub) and not _VENUE.match(sub):
        return sub, "subtitle"
    # Drop win-loss records first: they sit between the team and the verb.
    desc = _RECORD.sub("", " ".join((description or "").split()))
    for pattern in (_SENTENCE, _PAIR):
        found = pattern.match(desc)
        if found:
            return f"{found[1].strip()} vs {found[2].strip()}", "description text"
    # A short description that is nothing but the matchup.
    if len(desc) <= 80 and _MATCHUP.search(desc) and not _VENUE.match(desc):
        return desc, "description"
    return None, None


def swap_one(prog, max_len):
    """Retitle one program in memory. Returns None, or the reason it was skipped."""
    title = prog.title
    new_title, origin = find_matchup(prog.sub_title, prog.description)
    if not new_title:
        return "no matchup found"
    if len(new_title) > max_len:
        return f"matchup over {max_len} characters"
    if new_title.lower() == title.strip().lower():
        return "matchup same as title"
    props = dict(prog.custom_properties or {})
    props[MARKER] = {
        "title": title,
        "sub_title": prog.sub_title,
        "description": prog.description,
        "swapped_title": new_title,
        "no_props": prog.custom_properties is None,
    }
    prog.title, prog.custom_properties = new_title, props
    # Keep "College Football" visible without losing any other information.
    if origin == "description":
        prog.description = title
    elif origin == "subtitle" or not prog.sub_title:
        prog.sub_title = title
    return None


def restore_one(prog):
    """Undo swap_one() in memory."""
    props = dict(prog.custom_properties or {})
    saved = props.pop(MARKER)
    # If something else has since changed the title, leave its text alone.
    if prog.title == saved["swapped_title"]:
        for field in ("title", "sub_title", "description"):
            if field in saved:
                setattr(prog, field, saved[field])
    prog.custom_properties = None if saved.get("no_props") and not props else props


def swap_all(settings, dry_run):
    from django.db import transaction
    from django.db.models import Q

    from apps.epg.models import ProgramData
    from apps.plugins.models import PluginConfig

    result = {"matching": 0, "swapped": 0, "skipped": {}, "samples": []}
    query = Q()
    for title in listed_titles(settings):
        query |= Q(title__iexact=title)
    if not query:
        return result
    max_len = min(int(settings["max_len"]), TITLE_LIMIT)

    with transaction.atomic():
        # Disable and delete hold this same row lock while they restore, so a
        # swap can never land after the restore. It also makes overlapping
        # refreshes take turns.
        cfg = PluginConfig.objects.select_for_update().filter(key=_plugin_key()).first()
        if cfg is None or not cfg.enabled:
            raise RuntimeError("Plugin is disabled or being removed; nothing was changed")

        changed, skip_samples = [], []
        for prog in ProgramData.objects.select_for_update().filter(query):
            result["matching"] += 1
            reason = swap_one(prog, max_len)
            if reason:
                result["skipped"][reason] = result["skipped"].get(reason, 0) + 1
                if len(skip_samples) < SAMPLE_COUNT:
                    skip_samples.append(f"SKIP ({reason}): subtitle={prog.sub_title!r} description={(prog.description or '')[:160]!r}")
                continue
            changed.append(prog)
            if len(result["samples"]) < SAMPLE_COUNT:
                result["samples"].append(f"SWAP: {prog.custom_properties[MARKER]['title']!r} -> {prog.title!r}")
        result["swapped"] = len(changed)
        result["samples"] += skip_samples

        if changed and not dry_run:
            ProgramData.objects.bulk_update(
                changed, ["title", "sub_title", "description", "custom_properties"], batch_size=BATCH_SIZE
            )
            transaction.on_commit(_refresh_guide_cache)
    return result


def _is_sport(custom_properties):
    """True or False from the guide's categories, or None when it gives none."""
    categories = (custom_properties or {}).get("categories") or []
    if not categories:
        return None
    return any(word in str(c).lower() for c in categories for word in ("sport", "deport"))


def suggest_titles(settings):
    """Sports titles not on the list whose subtitle names a matchup, most common first.

    Returns [{"title", "count", "example"}, ...].
    """
    from django.db.models import Q

    from apps.epg.models import ProgramData

    listed = {t.lower() for t in listed_titles(settings)}
    rows = (
        ProgramData.objects.exclude(custom_properties__has_key=MARKER)
        .filter(Q(sub_title__icontains=" vs ") | Q(sub_title__icontains=" vs. ") | Q(sub_title__contains=" @ ") | Q(sub_title__icontains=" at "))
        .order_by("start_time")
        .values_list("title", "sub_title", "custom_properties")
    )
    found = {}
    for title, sub_title, props in rows.iterator():
        title = title.strip()
        sport = _is_sport(props)
        if title.lower() in listed or sport is False:
            continue
        # "at" is common in ordinary episode names, so only trust it for known sports.
        if not sport and not _VERSUS.search(sub_title):
            continue
        entry = found.setdefault(title, {"title": title, "count": 0, "example": sub_title.strip()[:120]})
        entry["count"] += 1
    return sorted(found.values(), key=lambda e: (-e["count"], e["title"]))[:SUGGEST_COUNT]


def save_suggestions(found):
    """Keep the latest suggestions in the plugin's own settings for get_fields()."""
    from django.db import transaction

    from apps.plugins.models import PluginConfig

    with transaction.atomic():
        cfg = PluginConfig.objects.select_for_update().get(key=_plugin_key())
        cfg.settings = {**(cfg.settings or {}), SUGGESTIONS: found}
        cfg.save(update_fields=["settings", "updated_at"])


def add_picked_titles():
    """Move titles picked from the suggestions into the main list. Returns those added."""
    from django.db import transaction

    from apps.plugins.models import PluginConfig

    with transaction.atomic():
        cfg = PluginConfig.objects.select_for_update().get(key=_plugin_key())
        settings = {**DEFAULTS, **(cfg.settings or {})}
        picked = [t.strip() for t in settings.get("add_titles") or [] if t.strip()]
        if not picked:
            return []
        lines = parse_titles(settings["titles"])
        have = {t.lower() for t in lines}
        lines += [t for t in picked if t.lower() not in have]
        moved = {t.lower() for t in picked}
        cfg.settings = {
            **(cfg.settings or {}),
            "titles": "\n".join(f'"{t}"' if "," in t else t for t in lines),
            "add_titles": [],
            SUGGESTIONS: [e for e in settings.get(SUGGESTIONS) or [] if e["title"].lower() not in moved],
        }
        cfg.save(update_fields=["settings", "updated_at"])
    return picked


def restore_all():
    """Put every swapped program back. Returns how many were restored."""
    from django.db import transaction

    from apps.epg.models import ProgramData

    with transaction.atomic():
        progs = list(
            ProgramData.objects.select_for_update().filter(custom_properties__has_key=MARKER)
        )
        for prog in progs:
            restore_one(prog)
        if progs:
            ProgramData.objects.bulk_update(
                progs, ["title", "sub_title", "description", "custom_properties"], batch_size=BATCH_SIZE
            )
            transaction.on_commit(_refresh_guide_cache)
    return len(progs)


class Plugin:
    name = MANIFEST["name"]
    version = MANIFEST["version"]
    description = MANIFEST["description"]
    author = MANIFEST["author"]
    fields = MANIFEST["fields"]
    actions = MANIFEST["actions"]

    def get_fields(self, context):
        """The settings page, with the latest suggestions filled in."""
        settings = (context or {}).get("settings") or {}
        found = settings.get(SUGGESTIONS) or []
        picked = [t for t in settings.get("add_titles") or [] if isinstance(t, str)]
        if not found and not picked:
            return MANIFEST["fields"]

        counts = {e["title"]: e["count"] for e in found}
        fields = []
        for field in copy.deepcopy(MANIFEST["fields"]):
            if field["id"] == "add_titles":
                # Keep earlier picks available even when they are no longer suggested.
                field["options"] = [
                    {"value": t, "label": f"{t} ({counts[t]})" if t in counts else t}
                    for t in dict.fromkeys([*counts, *picked])
                ]
            fields.append(field)
            if field["id"] == "add_titles":
                for n, entry in enumerate(found):
                    programs = "1 program" if entry["count"] == 1 else f"{entry['count']} programs"
                    fields.append(
                        {
                            "id": f"suggestion_{n}",
                            "type": "info",
                            "section": "sec_suggest",
                            "label": entry["title"],
                            "description": f"{programs}. Example: {entry['example']}",
                        }
                    )
        return fields

    def run(self, action, params, context):
        settings = {**DEFAULTS, **((context or {}).get("settings") or {})}

        if action == "restore":
            message = f"Restored {restore_all()} programs to their original text."
            logger.warning("Title Swapper: %s", message)
            return {"status": "ok", "message": message}

        if action == "add_picked":
            added = add_picked_titles()
            if not added:
                return {
                    "status": "partial",
                    "message": "No titles are picked. Choose some under Suggested titles in Settings, then click this again.",
                }
            message = f"Added to your list: {', '.join(added)}."
            if _truthy(settings["dry_run"]):
                message += " DRY RUN IS STILL ON, so your guide won't change until you turn it off."
            else:
                message += " Click Swap now to apply."
            return {"status": "ok", "message": message, "_dispatcharr": {"refresh": "plugin"}}

        if action == "suggest":
            found = suggest_titles(settings)
            save_suggestions(found)
            for entry in found:
                logger.warning(
                    "Title Swapper: SUGGESTION: %r (%s) e.g. %r", entry["title"], entry["count"], entry["example"]
                )
            if found:
                word = "title" if len(found) == 1 else "titles"
                message = f"Found {len(found)} {word}. In Settings, pick the ones you want under Suggested titles, then click Add picked titles."
            else:
                message = "No other sports titles with a matchup were found in your guide."
            # Reloading rebuilds the settings page with the new list.
            return {"status": "ok", "message": message, "_dispatcharr": {"refresh": "plugin"}}

        dry_run = _truthy(settings["dry_run"])
        preview = action == "preview" or dry_run
        if action == "after_epg_refresh":
            # Real events carry {"event": ..., "payload": ...}; a click sends {}.
            params = params or {}
            if params.get("event"):
                if not _truthy(settings["auto"]):
                    return {"status": "ok", "message": "Automatic run is turned off."}
                source = (params.get("payload") or {}).get("source_name", "unknown source")
                trigger = f"automatic, after refresh of {source}"
            else:
                trigger = "button"
        elif action in ("preview", "swap_now"):
            trigger = "button"
        else:
            return {"status": "error", "message": f"Unknown action: {action}"}

        if not listed_titles(settings):
            return {"status": "ok", "message": "No titles are listed in the settings, so there is nothing to do."}

        res = swap_all(settings, dry_run=preview)
        reasons = ", ".join(f"{n} {why}" for why, n in res["skipped"].items())
        message = (
            f"{'DRY RUN: ' if preview else ''}{res['matching']} matching, "
            f"{'would swap' if preview else 'swapped'} {res['swapped']}, "
            f"skipped {sum(res['skipped'].values())}{f' ({reasons})' if reasons else ''}"
        )
        logger.warning("Title Swapper: %s [%s]", message, trigger)
        if preview:
            for line in res["samples"]:
                logger.warning("Title Swapper: %s", line)
            examples = "; ".join(x[len("SWAP: "):] for x in res["samples"] if x.startswith("SWAP: "))
            if examples:
                message += f". Examples: {examples}"
            message += ". Nothing was changed."
            if dry_run and action != "preview":
                notice = "DRY RUN IS ON, SO NOTHING WAS CHANGED. Turn off Dry run in Settings and save to make it work."
                logger.warning("Title Swapper: %s", notice)
                # "partial" makes Dispatcharr show an orange warning instead of a success.
                return {"status": "partial", "message": f"{notice} {message}"}
        return {"status": "ok", "message": message}

    def stop(self, context):
        """Called by Dispatcharr on disable, delete and reload."""
        # A reload (e.g. updating the plugin) keeps it installed, so keep the swaps.
        if (context or {}).get("reason") == "reload":
            return
        logger.warning("Title Swapper: restored %s programs", restore_all())
