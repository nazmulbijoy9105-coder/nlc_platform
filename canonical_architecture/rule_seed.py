"""Canonical 85 rule IDs + definitions.

Package-aware shim over canonical_architecture.statutory_rules (and, if
needed, canonical_architecture.legal_rule_metadata). Imported as
canonical_architecture.rule_seed so relative imports inside sibling
modules resolve correctly. Falls back to the hash register for the ID
list if statutory_rules does not expose it as a list.
"""
import importlib
import json
from dataclasses import asdict, is_dataclass
import pathlib

PKG = "canonical_architecture"
_ids = None
_defs = None

# --- 1. try a proper package import of statutory_rules ----------------
try:
    sr = importlib.import_module(f"{PKG}.statutory_rules")
except Exception as e:
    sr = None
    _sr_err = repr(e)

def _extract_ids(mod):
    for a in ("CANONICAL_RULE_IDS", "RULE_IDS", "ALL_RULE_IDS", "RULE_ID_LIST"):
        if hasattr(mod, a):
            v = getattr(mod, a)
            if isinstance(v, (list, tuple, set)) and all(isinstance(x, str) for x in v):
                return sorted(set(v))
    # dict keyed by rule_id
    for a in ("RULES", "RULE_DEFINITIONS", "STATUTORY_RULES", "STATUTORY_RULE_REGISTRY", "RULE_BODIES"):
        if hasattr(mod, a):
            v = getattr(mod, a)
            if isinstance(v, dict) and v and all(isinstance(k, str) for k in list(v)[:5]):
                return sorted(set(v.keys()))
    # list of dicts each with rule_id/id/code
    for a in dir(mod):
        if a.startswith("_"):
            continue
        v = getattr(mod, a)
        if isinstance(v, (list, tuple)) and len(v) >= 50:
            ids = []
            for it in v:
                if isinstance(it, dict):
                    rid = it.get("rule_id") or it.get("id") or it.get("code") or it.get("rule_key")
                    if rid:
                        ids.append(str(rid))
                elif isinstance(it, str):
                    ids.append(it)
            if len(ids) >= 50:
                return sorted(set(ids))
    return None

def _extract_defs(mod, ids):
    out = {}
    for a in ("RULE_DEFINITIONS", "STATUTORY_RULES", "STATUTORY_RULE_REGISTRY", "RULES", "RULE_BODIES"):
        if hasattr(mod, a):
            v = getattr(mod, a)
            if isinstance(v, dict):
                for k, val in v.items():
                    if isinstance(k, str):
                        out[k] = asdict(val) if is_dataclass(val) else val
            elif isinstance(v, (list, tuple)):
                for it in v:
                    if isinstance(it, dict):
                        rid = it.get("rule_id") or it.get("id") or it.get("code") or it.get("rule_key")
                        if rid:
                            out[str(rid)] = it
    return out

if sr is not None:
    _ids = _extract_ids(sr)
    if _ids:
        _defs = _extract_defs(sr, _ids)

# --- 2. try legal_rule_metadata for definitions -----------------------
if not _defs:
    try:
        lrm = importlib.import_module(f"{PKG}.legal_rule_metadata")
        if _ids is None:
            _ids = _extract_ids(lrm)
        _defs = _extract_defs(lrm, _ids or [])
    except Exception:
        pass

# --- 3. fall back to the register for IDs -----------------------------
if _ids is None:
    reg = pathlib.Path("docs/legal/85_rule_source_hash_register_v1.json")
    if reg.exists():
        entries = json.loads(reg.read_text(encoding="utf-8"))
        entries = entries.get("rules", entries) if isinstance(entries, dict) else entries
        got = []
        for e in entries:
            if isinstance(e, (list, tuple)) and e:
                got.append(str(e[0]))
            elif isinstance(e, dict):
                rid = e.get("rule_id") or e.get("id")
                if rid:
                    got.append(str(rid))
        _ids = sorted(set(got))

if not _ids:
    raise RuntimeError(
        "No rule IDs found: statutory_rules and legal_rule_metadata expose none, "
        "and the hash register is missing or empty."
    )

CANONICAL_RULE_IDS = sorted(set(_ids))
RULE_IDS = CANONICAL_RULE_IDS
ALL_RULE_IDS = CANONICAL_RULE_IDS

if not _defs:
    RULE_DEFINITIONS = {}
else:
    RULE_DEFINITIONS = {str(k): v for k, v in _defs.items()}

# expose some diagnostics for the verifier
__all__ = ["CANONICAL_RULE_IDS", "RULE_IDS", "ALL_RULE_IDS", "RULE_DEFINITIONS"]
