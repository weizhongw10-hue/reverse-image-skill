#!/usr/bin/env python3
"""Build offline preflight or post-call records. Preserve legacy input and prompt hashes."""
import argparse
import hashlib
import json
from pathlib import Path


def digest_file(value):
    path = Path(value).resolve()
    if not path.is_file():
        raise ValueError("Missing local asset: " + str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest_text(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def paths_for(record, key):
    paths = record.get(key + "_paths") or []
    if not paths and record.get(key + "_path"):
        paths = [record[key + "_path"]]
    if not isinstance(paths, list) or not all(map(nonempty, paths)):
        raise ValueError("Expected a list of non-empty " + key + " paths")
    return paths


def build(cfg, preflight=False):
    records, seen = [], set()
    for original in cfg["records"]:
        r = dict(original)
        if not nonempty(r.get("name")):
            raise ValueError("Missing name")
        version = r.setdefault("version", 1)
        if type(version) is not int or version < 1:
            raise ValueError("version must be a positive integer")
        refs, ips = paths_for(r, "reference"), paths_for(r, "ip")
        roles = r.get("reference_roles")
        if roles is not None and (not isinstance(roles, list) or
                                 len(roles) != len(refs) or not all(map(nonempty, roles))):
            raise ValueError("Match one non-empty reference_roles entry to each reference")
        if r.get("mode") == "fusion" and (len(refs) < 2 or not roles):
            raise ValueError("Fusion needs at least two references with explicit roles")
        if r.get("mode") == "remix" and not refs:
            raise ValueError("Remix requires a reference")
        if r.get("mode") == "edit" and not r.get("base_path"):
            raise ValueError("Edit requires a base_path")

        ref_hashes, ip_hashes = [digest_file(p) for p in refs], [digest_file(p) for p in ips]
        group = {"reference": ref_hashes, "ip": sorted(ip_hashes)}
        if r.get("base_path"):
            group["base"] = digest_file(r["base_path"])
        # Keep the historical reference+IP key byte-for-byte. A new original design
        # needs a stable brief so unrelated text-only tasks cannot share an empty key.
        if not refs and not r.get("base_path") and not nonempty(r.get("brief")):
            raise ValueError("Missing original brief for a task without reference or base")
        if nonempty(r.get("brief")) and (not refs or r.get("mode") not in (None, "remix")):
            group["brief"] = digest_text(r["brief"])
        payload = json.dumps(group, sort_keys=True, separators=(",", ":"))
        group_key = digest_text(payload)
        r.update(input_group_key=group_key, reference_sha256=ref_hashes,
                 ip_sha256=ip_hashes, base_sha256=group.get("base"),
                 prompt_sha256=None, dedupe_key=None)
        r.pop("result_sha256", None)
        if preflight:
            key = (group_key, version)
        else:
            fields = ["adapted_prompt", "actual_prompt"]
            if refs:
                fields.append("reverse_prompt")
            for field in fields:
                if not nonempty(r.get(field)):
                    raise ValueError("Missing complete " + field)
            prompt_hash = digest_text(r["actual_prompt"])
            key = digest_text(f"{group_key}:{version}:{prompt_hash}")
            r.update(prompt_sha256=prompt_hash, dedupe_key=key)
            if r.get("generated_path"):
                r["result_sha256"] = digest_file(r["generated_path"])
        if key in seen:
            raise ValueError("Duplicate record in one batch")
        seen.add(key)
        records.append(r)
    return {**cfg, "records": records}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--output", required=True)
    ap.add_argument("--preflight", action="store_true", help="Compute input keys before any call")
    args = ap.parse_args()
    result = build(json.loads(Path(args.manifest).read_text(encoding="utf-8")), args.preflight)
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = ("name", "input_group_key", "dedupe_key", "prompt_sha256", "result_sha256", "version")
    print(json.dumps([{k: r.get(k) for k in fields} for r in result["records"]], ensure_ascii=False))


if __name__ == "__main__":
    main()
