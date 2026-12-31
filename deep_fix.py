#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
deep_fix.py (v2) - safe repair for the NLC 85-rule legal register set.

v2 models the REAL schema: hash-register pairs are [rule_id, source_id|null]
and sha256 digests live in the sources[] index. The sources index is the
acquisition record and therefore authoritative for digests.

Actions (choose one; `all` runs them in a safe order):
  sync-hashes     register rule source_hash / source_hash_source_id and workpack
                  source_document_hash / source_hash_source_id aligned with the
                  hash-register pair + sources[] digest. Missing pair rows are
                  appended (from the rule's source_hash_source_id when it is a
                  known source). Existing non-null source_ids are NEVER
                  rewritten, and a null pair is never turned into a mapping.
  sync-statuses   HISTORICAL_HASH_RECORDED_NOT_RECAPTURED ->
                  BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED wherever a capture
                  block exists.
  sync-captures   workpack capture fields <- register capture block; register
                  source_capture_bytes <- actual artifact size (only when the
                  artifact exists locally).
  refresh-report  recompute rules_with/missing_primary_source_hash + counts in
                  hash_application_report.json from the pair mapping and digest
                  agreement. Local artifact absence NEVER demotes a rule
                  (byte files live in CI run artifacts). Release gates
                  (legal/scoring_release_authorized) are NEVER touched.

Removed from v1: the dedupe-captures action in `all`. The nested
source_references mirror is maintained BY DESIGN by
scripts/propagate_source_hashes.py; stripping it is pointless.

Dry-run by default: prints the plan. --apply writes files (timestamped .bak
backups are made first). Notes (skips needing human decisions) are printed
but never written.

Run from the repo root:
    python deep_fix.py all              # dry-run
    python deep_fix.py all --apply      # write
"""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

FILES = {
    "register": "docs/legal/85_rule_consolidated_authority_register_v1.json",
    "workpack": "docs/legal/85_rule_source_and_evidence_workpack_v1.json",
    "hash_register": "docs/legal/85_rule_source_hash_register_v1.json",
    "report": "artifacts/85-rule-source-hash-register-updates/hash_application_report.json",
}

CAPTURE_FIELDS = [
    "source_capture_sha256", "source_capture_status", "source_capture_source_id",
    "source_capture_url", "source_capture_bytes", "source_capture_content_type",
    "source_capture_retrieved_at_utc", "source_capture_artifact_path",
    "source_capture_workflow_id",
]
WORKPACK_SYNC_FIELDS = ["source_capture_content_type",
                        "source_capture_artifact_path",
                        "source_capture_workflow_id"]


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def find_rule_list(doc):
    if not isinstance(doc, dict):
        return None, None
    for key, value in doc.items():
        if isinstance(value, list) and value and all(
                isinstance(x, dict) and "rule_id" in x for x in value):
            return key, value
    for key, value in doc.items():
        if isinstance(value, dict):
            k2, lst = find_rule_list(value)
            if lst is not None:
                return "%s.%s" % (key, k2), lst
    return None, None


def capture_blocks(rule_entry):
    top = {k: rule_entry[k] for k in CAPTURE_FIELDS if k in rule_entry}
    nested, nested_key = {}, None
    for key, value in rule_entry.items():
        if isinstance(value, dict) and any(k in value for k in CAPTURE_FIELDS):
            nested = {k: value[k] for k in CAPTURE_FIELDS if k in value}
            nested_key = key
            break
    return top, nested, nested_key


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def short(v):
    return str(v)[:16] if v else "None"


class Fixer(object):
    def __init__(self, root):
        self.root = root
        self.paths = {k: root / v for k, v in FILES.items()}
        self.docs = {}
        self.plans = []       # real changes that will be written
        self.notes = []       # skips needing human decisions (never written)
        self.touched = set()
        for name, path in self.paths.items():
            if path.exists():
                try:
                    self.docs[name] = load_json(path)
                except Exception as exc:
                    print("WARNING: could not parse %s (%s); skipped" % (path, exc))
            else:
                print("WARNING: %s not found; related actions skipped" % path)
        self.rules = {}
        for name in ("register", "workpack"):
            if name in self.docs:
                key, lst = find_rule_list(self.docs[name])
                if lst is not None:
                    self.rules[name] = {e.get("rule_id"): e for e in lst}
        # hash-register model
        self.pairs = {}
        self.sources = {}
        if "hash_register" in self.docs:
            doc = self.docs["hash_register"]
            for row in doc.get("sources", []) or []:
                if isinstance(row, dict) and isinstance(row.get("source_id"), str):
                    self.sources[row["source_id"]] = row
            for row in doc.get("rules", []) or []:
                if isinstance(row, (list, tuple)) and len(row) == 2 \
                        and isinstance(row[0], str):
                    self.pairs[row[0]] = row[1]

    # ---- helpers -------------------------------------------------------

    def reg_rule(self, rid):
        return self.rules.get("register", {}).get(rid)

    def plan(self, fname, rid, action, detail):
        self.plans.append((fname, rid, action, detail))
        self.touched.add(fname)

    def note(self, fname, rid, action, detail):
        self.notes.append((fname, rid, action, detail))

    # ---- actions -------------------------------------------------------

    def sync_statuses(self):
        for rid, entry in sorted(self.rules.get("register", {}).items()):
            top, nested, _ = capture_blocks(entry)
            cap = top or nested
            if not cap:
                continue
            if entry.get("source_hash_status") == "HISTORICAL_HASH_RECORDED_NOT_RECAPTURED":
                entry["source_hash_status"] = "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
                self.plan("register", rid, "status",
                          "source_hash_status HISTORICAL -> BYTES_CAPTURED (capture present)")
            # keep nested capture_status aligned with the top-level copy
            for key, value in entry.items():
                if isinstance(value, dict) and "source_capture_status" in value \
                        and value.get("source_capture_status") != cap.get("source_capture_status"):
                    value["source_capture_status"] = cap.get("source_capture_status")
                    self.plan("register", rid, "status",
                              "nested %s.source_capture_status aligned" % key)
        for rid, wentry in sorted(self.rules.get("workpack", {}).items()):
            if wentry.get("source_hash_status") == "HISTORICAL_HASH_RECORDED_NOT_RECAPTURED":
                rentry = self.reg_rule(rid)
                if rentry is not None and rentry.get("source_hash_status") == \
                        "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED":
                    wentry["source_hash_status"] = "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
                    self.plan("workpack", rid, "status",
                              "source_hash_status HISTORICAL -> BYTES_CAPTURED (register has capture)")

    def sync_hashes(self):
        reg = self.rules.get("register", {})
        # 1) register rules + workpack rows <- pair + sources digest
        for rid, rentry in sorted(reg.items()):
            pair_sid = self.pairs.get(rid)
            src = self.sources.get(pair_sid) if pair_sid else None
            wentry = self.rules.get("workpack", {}).get(rid)
            if pair_sid is None:
                # unmapped by policy (e.g. INC-006): leave the pair null; flag
                # only the inconsistent case where the rule still claims a hash.
                if rentry.get("source_hash"):
                    self.note("hash_register", rid, "skip",
                              "pair is null but rule still carries source_hash %s - "
                              "decide the mapping, do not auto-map" % short(rentry.get("source_hash")))
                continue
            if pair_sid not in self.sources:
                self.note("hash_register", rid, "skip",
                          "pair references unknown source %r; not propagated" % pair_sid)
                continue
            sha = src.get("sha256")
            if rentry.get("source_hash") != sha:
                old = rentry.get("source_hash")
                rentry["source_hash"] = sha
                self.plan("register", rid, "hash",
                          "source_hash %s -> %s (sources[%s].sha256)"
                          % (short(old), short(sha), pair_sid))
            if rentry.get("source_hash_source_id") != pair_sid:
                rentry["source_hash_source_id"] = pair_sid
                self.plan("register", rid, "hash",
                          "source_hash_source_id -> %s (pair)" % pair_sid)
            if wentry is not None:
                if wentry.get("source_document_hash") != sha:
                    old = wentry.get("source_document_hash")
                    wentry["source_document_hash"] = sha
                    self.plan("workpack", rid, "hash",
                              "source_document_hash %s -> %s" % (short(old), short(sha)))
                if wentry.get("source_hash_source_id") != pair_sid:
                    wentry["source_hash_source_id"] = pair_sid
                    self.plan("workpack", rid, "hash",
                              "source_hash_source_id -> %s" % pair_sid)
        # 2) append missing pair rows (never rewrite existing ones)
        if "hash_register" in self.docs:
            rules = self.docs["hash_register"].setdefault("rules", [])
            for rid, rentry in sorted(reg.items()):
                if rid in self.pairs:
                    continue
                rsid = rentry.get("source_hash_source_id")
                if rsid and rsid in self.sources:
                    rules.append([rid, rsid])
                    self.pairs[rid] = rsid
                    self.plan("hash_register", rid, "hash",
                              "pair row appended: [%r, %r]" % (rid, rsid))
                else:
                    rules.append([rid, None])
                    self.pairs[rid] = None
                    self.plan("hash_register", rid, "hash",
                              "pair row appended: [%r, null] (no known source)" % rid)

    def sync_captures(self):
        reg = self.rules.get("register", {})
        # 1) workpack capture fields <- register capture block
        for rid, wentry in sorted(self.rules.get("workpack", {}).items()):
            rentry = reg.get(rid)
            if rentry is None:
                continue
            top, nested, _ = capture_blocks(rentry)
            cap = top or nested
            if not cap:
                continue
            for key, value in wentry.items():
                if isinstance(value, dict) and any(
                        k in value for k in WORKPACK_SYNC_FIELDS):
                    for fld in WORKPACK_SYNC_FIELDS:
                        want = cap.get(fld)
                        if want is None:
                            continue
                        if value.get(fld) != want:
                            value[fld] = want
                            self.plan("workpack", rid, "capture",
                                      "%s.%s -> %r" % (key, fld, want))
                    break
        # 2) register source_capture_bytes <- actual artifact size, only when
        #    the artifact exists locally and its sha256 matches the record
        for rid, entry in sorted(reg.items()):
            top, nested, _nkey = capture_blocks(entry)
            cap = top or nested
            if not cap:
                continue
            rel = cap.get("source_capture_artifact_path")
            rec_sha = cap.get("source_capture_sha256")
            if not rel or not rec_sha:
                continue
            p = self.root / rel
            if not p.exists():
                continue
            if sha256_file(p) != rec_sha:
                continue
            actual_size = p.stat().st_size
            if cap.get("source_capture_bytes") != actual_size:
                holders = [entry] + [v for v in entry.values() if isinstance(v, dict)
                                     and "source_capture_sha256" in v]
                for holder in holders:
                    if "source_capture_bytes" in holder:
                        holder["source_capture_bytes"] = actual_size
                self.plan("register", rid, "capture",
                          "source_capture_bytes -> %d (actual artifact size)" % actual_size)

    def refresh_report(self):
        if "report" not in self.docs:
            return
        report = self.docs["report"]
        reg = self.rules.get("register", {})
        old_blockers = report.get("primary_source_mapping_blockers") or {}
        new_with, new_missing, new_blockers = [], [], {}
        for rid, rentry in sorted(reg.items()):
            pair_sid = self.pairs.get(rid)
            src = self.sources.get(pair_sid) if pair_sid else None
            ok = bool(src) and rentry.get("source_hash") == src.get("sha256")
            if ok:
                new_with.append(rid)
            else:
                new_missing.append(rid)
                if rid in old_blockers:
                    new_blockers[rid] = old_blockers[rid]
                else:
                    new_blockers[rid] = "PENDING_REVIEW"

        if report.get("rules_with_primary_source_hash") != new_with:
            moved = set(report.get("rules_with_primary_source_hash") or []) - set(new_with)
            self.plan("report", "-", "report",
                      "rules_with_primary_source_hash: %d entries (moved out: %s)"
                      % (len(new_with), ", ".join(sorted(moved)) or "-"))
            report["rules_with_primary_source_hash"] = new_with
        if report.get("rules_missing_primary_source_hash") != new_missing:
            gained = set(new_missing) - set(report.get("rules_missing_primary_source_hash") or [])
            self.plan("report", "-", "report",
                      "rules_missing_primary_source_hash: %d entries (new: %s)"
                      % (len(new_missing), ", ".join(sorted(gained)) or "-"))
            report["rules_missing_primary_source_hash"] = new_missing
        if report.get("primary_source_mapping_blockers") != new_blockers:
            self.plan("report", "-", "report",
                      "primary_source_mapping_blockers updated (%d entries)" % len(new_blockers))
            report["primary_source_mapping_blockers"] = new_blockers
        for key, want in (("rules_with_primary_source_hash_count", len(new_with)),
                         ("rules_missing_primary_source_hash_count", len(new_missing))):
            if report.get(key) != want:
                report[key] = want
                self.plan("report", "-", "report", "%s -> %d" % (key, want))
        # NOTE: legal_release_authorized / scoring_release_authorized /
        # captured_unique_source_urls / anchor_hashes_recorded are deliberately
        # left untouched.

    # ---- writing -------------------------------------------------------

    def write(self, make_backups=True):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        for fname in sorted(self.touched):
            path = self.paths[fname]
            original = path.read_bytes()
            new_text = json.dumps(self.docs[fname], indent=2, ensure_ascii=False)
            if original.endswith(b"\n"):
                new_text += "\n"
            new_bytes = new_text.encode("utf-8")
            if new_bytes == original:
                continue
            if make_backups:
                bak = path.with_name(path.name + ".deepfix-%s.bak" % stamp)
                bak.write_bytes(original)
                print("backup: %s" % bak)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(new_text)
            print("wrote:   %s" % path)


ACTIONS = ["sync-hashes", "sync-captures", "sync-statuses", "refresh-report", "all"]


def main(argv=None):
    ap = argparse.ArgumentParser(description="safe repair for the 85-rule register set (v2)")
    ap.add_argument("action", choices=ACTIONS, help="repair action to run")
    ap.add_argument("--root", default=".", help="repo root (default: current directory)")
    ap.add_argument("--apply", action="store_true", help="write changes (default: dry-run)")
    ap.add_argument("--backup", dest="make_backups", action="store_true", default=True)
    ap.add_argument("--no-backup", dest="make_backups", action="store_false")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    fixer = Fixer(root)
    if not fixer.docs:
        print("nothing to do: no readable register files under %s" % root)
        return 2

    if args.action in ("sync-statuses", "all"):
        fixer.sync_statuses()
    if args.action in ("sync-hashes", "all"):
        fixer.sync_hashes()
    if args.action in ("sync-captures", "all"):
        fixer.sync_captures()
    if args.action in ("refresh-report", "all"):
        fixer.refresh_report()

    if fixer.notes:
        print("notes (no file writes for these; they need a human decision):")
        for fname, rid, action, detail in fixer.notes:
            print("  %-13s %-8s %-7s %s" % (fname, rid, action, detail))
    if not fixer.plans:
        print("deep_fix v2: no changes needed (already consistent) - files untouched")
        return 0

    print("deep_fix v2 plan (%d changes) for action %r:" % (len(fixer.plans), args.action))
    for fname, rid, action, detail in fixer.plans:
        print("  %-13s %-8s %-7s %s" % (fname, rid, action, detail))
    if not args.apply:
        print("dry-run only. Re-run with --apply to write these changes.")
        return 0

    fixer.write(make_backups=args.make_backups)
    print("applied %d changes." % len(fixer.plans))
    return 0


if __name__ == "__main__":
    sys.exit(main())
