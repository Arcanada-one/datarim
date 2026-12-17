#!/usr/bin/env bats

setup() {
    ROOT="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
    RUNNER="${CUSTOMER_DELIVERY_SHARD_RUNNER_OVERRIDE:-$ROOT/tests/run-customer-delivery-shard.py}"
    REGISTRY="$ROOT/tests/customer-delivery-shards.tsv"
    PYTHON=/usr/bin/python3
    TRUE_BIN="$(type -P true)"
}

make_bats_child() {
    local body="$1"
    CHILD="$BATS_TEST_TMPDIR/bats-child"
    printf '%s\n' '#!/bin/bash' "$body" >"$CHILD"
    chmod +x "$CHILD"
}

seed_results() {
    local platform="$1" directory="$2"
    local matrix
    mkdir -p "$directory"
    matrix="$("$PYTHON" "$RUNNER" --registry "$REGISTRY" --matrix "$platform")" || return 1
    "$PYTHON" - "$directory" "$matrix" <<'PY'
import json
from pathlib import Path
import sys
directory = Path(sys.argv[1])
for index, item in enumerate(json.loads(sys.argv[2]), 1):
    item.update({"status": "passed", "exit_code": 0, "phase": "shard"})
    (directory / f"result-{index}.json").write_text(json.dumps(item) + "\n")
PY
}

write_runtime_budget_fixture() {
    local oversized_suite="$1" fixture="$2"
    if [ "$oversized_suite" = schema ]; then
        "$PYTHON" - "$REGISTRY" >"$fixture" <<'PY'
from pathlib import Path
import sys

lines = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
groups = [list(range(1, 17)), list(range(17, 31))]
groups.extend(list(range(start, min(start + 15, 174))) for start in range(31, 174, 15))
rows = ["# suite shard total mode first last platforms"]
rows.extend(line for line in lines if line.startswith("functional "))
for shard, indices in enumerate(groups, 1):
    rows.append(
        f"schema {shard} {len(groups)} ordinal {indices[0]} {indices[-1]} linux,macos"
    )
rows.extend(line for line in lines if line.startswith("mutation "))
print("\n".join(rows))
PY
        return
    fi
    awk -v target="$oversized_suite" '
        target == "functional" && $1 == "functional" && $2 == 1 { $6=11 }
        target == "functional" && $1 == "functional" && $2 == 2 { $5=12 }
        { print }
    ' "$REGISTRY" >"$fixture"
}

write_grouped_hot_fixture() {
    local hot_index="$1" fixture="$2"
    "$PYTHON" - "$REGISTRY" "$hot_index" "$fixture" <<'PY'
from pathlib import Path
import sys

registry = Path(sys.argv[1])
hot = int(sys.argv[2])
fixture = Path(sys.argv[3])
lines = registry.read_text(encoding="utf-8").splitlines()
functional = [line.split() for line in lines if line.startswith("functional ")]
groups = []
for row in functional:
    if row[5] == "-":
        groups.append([int(value) for value in row[4].split(",")])
    else:
        groups.append(list(range(int(row[4]), int(row[5]) + 1)))
target = next(index for index, indices in enumerate(groups) if hot in indices)
donor_group = next(
    index for index, indices in enumerate(groups)
    if index != target and len(indices) > 1
)
donor = groups[donor_group].pop(0)
groups[target] = sorted(groups[target] + [donor])

rows = ["# suite shard total mode first last platforms"]
total = len(groups)
for shard, indices in enumerate(groups, 1):
    contiguous = indices == list(range(indices[0], indices[-1] + 1))
    first = str(indices[0]) if contiguous else ",".join(map(str, indices))
    last = "-" if len(indices) == 1 or not contiguous else str(indices[-1])
    rows.append(f"functional {shard} {total} ordinal {first} {last} linux,macos")
rows.extend(
    line for line in lines
    if line.startswith("schema ") or line.startswith("mutation ")
)
fixture.write_text("\n".join(rows) + "\n", encoding="utf-8")
PY
}

@test "customer-delivery shard runner and canonical registry exist" {
    [ -f "$RUNNER" ] && [ -f "$REGISTRY" ]
}

@test "canonical customer-delivery shards cover every logical test exactly once" {
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check
    [ "$status" -eq 0 ] \
        && [[ "$output" == *"customer_delivery_shards=valid"* ]]
}

@test "customer-delivery shard registry rejects missing coverage" {
    local fixture="$BATS_TEST_TMPDIR/missing.tsv"
    awk 'BEGIN { skipped=0 } /^functional[[:space:]]/ && !skipped { skipped=1; next } { print }' \
        "$REGISTRY" >"$fixture"
    run "$PYTHON" "$RUNNER" --registry "$fixture" --check
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"registry coverage missing"* ]]
}

@test "customer-delivery shard registry rejects duplicate coverage" {
    local fixture="$BATS_TEST_TMPDIR/duplicate.tsv"
    cp "$REGISTRY" "$fixture"
    awk '/^functional[[:space:]]/ { print; exit }' "$REGISTRY" >>"$fixture"
    run "$PYTHON" "$RUNNER" --registry "$fixture" --check
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"duplicate shard"* ]]
}

@test "customer-delivery shard registry rejects an empty shard" {
    local fixture="$BATS_TEST_TMPDIR/empty.tsv"
    awk 'BEGIN { changed=0 } /^functional[[:space:]]/ && !changed { $5=2; $6=1; changed=1 } { print }' \
        "$REGISTRY" >"$fixture"
    run "$PYTHON" "$RUNNER" --registry "$fixture" --check
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"empty shard"* ]]
}

@test "customer-delivery shard registry rejects overlapping coverage" {
    local fixture="$BATS_TEST_TMPDIR/overlap.tsv"
    awk '/^functional[[:space:]]/ && $2 == 27 { $5=$5-1; $6=$6-1 } { print }' \
        "$REGISTRY" >"$fixture"
    run "$PYTHON" "$RUNNER" --registry "$fixture" --check
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"registry coverage overlap"* ]]
}

@test "customer-delivery registry rejects synchronized platform membership swaps" {
    local fixture="$BATS_TEST_TMPDIR/platform-policy.tsv"
    "$PYTHON" - "$REGISTRY" "$fixture" <<'PY'
from pathlib import Path
import sys

source, target = map(Path, sys.argv[1:])
text = source.read_text(encoding="utf-8")
old_schema = "schema 1 12 ordinal 1 15 linux,macos"
new_schema = "schema 1 12 ordinal 1 15 macos"
old_mutation = "mutation 16 77 ordinal 6 - macos"
new_mutation = "mutation 16 77 ordinal 6 - linux,macos"
if text.count(old_schema) != 1 or text.count(old_mutation) != 1:
    raise SystemExit("platform policy mutation seam missing or ambiguous")
target.write_text(
    text.replace(old_schema, new_schema, 1).replace(old_mutation, new_mutation, 1),
    encoding="utf-8",
)
PY
    run "$PYTHON" "$RUNNER" --registry "$fixture" --check
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"registry platform policy mismatch"* ]] \
        || { printf 'platform_policy_status=%s output=%s\n' "$status" "$output"; return 1; }
}

@test "macOS functional shards reject more than 10 tests of runtime work" {
    local fixture="$BATS_TEST_TMPDIR/functional-runtime-budget.tsv"
    write_runtime_budget_fixture functional "$fixture"
    run "$PYTHON" "$RUNNER" --registry "$fixture" --check
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"macOS ordinal shard exceeds runtime budget: functional 1 has 11 tests (max 10)"* ]]
}

@test "macOS schema shards reject more than 15 tests of runtime work" {
    local fixture="$BATS_TEST_TMPDIR/schema-runtime-budget.tsv"
    write_runtime_budget_fixture schema "$fixture"
    run "$PYTHON" "$RUNNER" --registry "$fixture" --check
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"macOS ordinal shard exceeds runtime budget: schema 1 has 16 tests (max 15)"* ]] \
        || { printf 'schema_budget_status=%s output=%s\n' "$status" "$output"; return 1; }
}

@test "macOS timing-sensitive functional tests require identity-pinned singleton shards" {
    local pair hot_index hot_name fixture
    local -a pairs=(
        '118|validation supervisor completed and signalled cleanup remains bounded'
        '119|wrapper signal and alarm initialization remains normalized'
        '120|validation consumer failures and cleanup waits remain bounded'
        '166|source history subprocesses share one total deadline'
        '169|source history deadline kills stubborn descendant pipe holders'
        '170|global validation alarm reaps late source history child process group'
    )
    for pair in "${pairs[@]}"; do
        hot_index="${pair%%|*}"
        hot_name="${pair#*|}"
        fixture="$BATS_TEST_TMPDIR/grouped-hot-${hot_index}.tsv"
        write_grouped_hot_fixture "$hot_index" "$fixture"
        run "$PYTHON" "$RUNNER" --registry "$fixture" --check
        [ "$status" -eq 2 ] \
            && [[ "$output" == *"macOS runtime-isolated test requires a dedicated shard: $hot_name"* ]] \
            || { printf 'hot_index=%s output=%s\n' "$hot_index" "$output"; return 1; }
    done
}

@test "macOS hot signed-review and mutation work is partitioned by exact identity" {
    run "$PYTHON" - "$ROOT" "$REGISTRY" <<'PY'
import importlib.util
from dataclasses import replace
from pathlib import Path
import sys

root = Path(sys.argv[1])
registry = Path(sys.argv[2])
spec = importlib.util.spec_from_file_location("customer_delivery_shards", root / "tests/run-customer-delivery-shard.py")
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
rows = module.load_registry(registry)
inventories, _ = module.validate_registry(rows)
expected = {
    "functional": {
        "signed review inventory rejects a duplicate review identity",
        "signed review inventory rejects an extra review pair",
        "signed review inventory manifest signature is independently verified",
        "every same-requirement review remains independently authenticated",
        "two-requirement epic cannot close with its second originating review missing",
        "two-requirement epic closes when its exact signed review inventory is APPROVED",
        "two-requirement epic cannot close with its second originating review OPEN",
        "two-requirement epic cannot close with its second originating review CHANGES_REQUESTED",
        "every originating review inventory record is authenticated",
        "originating review inventory rejects requirements outside the exact set",
        "all validation subprocesses share one total deadline",
        "OpenSSL deadline terminates stubborn descendant pipe holders",
    },
    "mutation": {
        "repository root identity mutant is independently killed",
        "repository gitdir identity mutant is independently killed",
        "repository gitdir descriptor mutant is independently killed",
        "repository control identity mutant is independently killed",
        "Darwin executable pth authority mutant is independently killed",
        "Darwin dependency-site symlink mutant is independently killed",
        "Darwin dist-info type mutant is independently killed",
        "Darwin dist-info nofollow mutant is independently killed",
        "Darwin dist-info working-directory mutant is independently killed",
        "review inventory exact-set mutant is independently killed",
        "review inventory closure mutant is independently killed",
        "review inventory authentication mutant is independently killed",
    },
}
for suite, names in expected.items():
    inventory = inventories[suite]
    for name in names:
        if name not in inventory:
            raise SystemExit(f"missing runtime-isolated identity: {suite}: {name}")
        ordinal = inventory.index(name) + 1
        matching = [
            row for row in rows
            if row.suite == suite and "macos" in row.platforms
            and name in module.selected_names(row, inventory)
        ]
        if len(matching) != 1 or module.selected_names(matching[0], inventory) != [name]:
            raise SystemExit(f"grouped runtime-isolated identity: {suite}: {ordinal}: {name}")
        suite_rows = sorted((row for row in rows if row.suite == suite), key=lambda row: row.shard)
        target = suite_rows.index(matching[0])
        neighbor = min(
            (
                index for index, row in enumerate(suite_rows)
                if index != target
                and "macos" in row.platforms
                and names.isdisjoint(module.selected_names(row, inventory))
            ),
            key=lambda index: len(module.selected_names(suite_rows[index], inventory)),
        )
        neighbor_row = suite_rows[neighbor]
        merged_indices = sorted(
            inventory.index(item) + 1
            for item in module.selected_names(matching[0], inventory)
            + module.selected_names(neighbor_row, inventory)
        )
        merged = replace(
            matching[0], first=",".join(str(item) for item in merged_indices), last="-"
        )
        kept = [row for index, row in enumerate(suite_rows) if index not in {target, neighbor}]
        kept.insert(min(target, neighbor), merged)
        mutant_suite = [
            replace(row, shard=index, total=len(kept))
            for index, row in enumerate(kept, 1)
        ]
        mutant_rows = [row for row in rows if row.suite != suite] + mutant_suite
        try:
            module.validate_registry(mutant_rows)
        except module.ContractError as error:
            if name not in str(error):
                raise SystemExit(f"wrong isolation rejection: {suite}: {name}: {error}") from error
        else:
            raise SystemExit(f"grouped runtime isolation accepted: {suite}: {name}")
PY
    [ "$status" -eq 0 ] \
        || { printf 'partition_guard_status=%s output=%s\n' "$status" "$output"; return 1; }
}

@test "customer-delivery shard runner rejects an out-of-range selection" {
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" \
        --suite functional --shard 39/38 --python-bin /usr/bin/python3
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"unknown shard"* ]]
}

@test "customer-delivery shard runner rejects a command ceiling of 110 seconds" {
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" \
        --suite functional --shard 1/38 --python-bin /usr/bin/python3 \
        --timeout-seconds 110
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"timeout-seconds must be between 1 and 109"* ]]
}

@test "customer-delivery shard runner executes its child with the default absolute interpreter" {
    local observed="$BATS_TEST_TMPDIR/observed-python" result="$BATS_TEST_TMPDIR/result.json"
    make_bats_child "if [ \"\${1:-}\" = --count ]; then echo 10; exit 0; fi; printf '%s\\n' \"\$CUSTOMER_DELIVERY_PYTHON\" > '$observed'; echo '1..10'; for n in {1..10}; do echo \"ok \$n fixture\"; done"
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" \
        --suite functional --shard 1/38 --bats-bin "$CHILD" \
        --platform linux --result-file "$result"
    [ "$status" -eq 0 ] \
        && [ "$(<"$observed")" = /usr/bin/python3 ] \
        && "$PYTHON" -c 'import json,sys; assert json.load(open(sys.argv[1])) == {"suite":"functional","shard":"1/38","status":"passed","exit_code":0,"phase":"shard"}' "$result"
}

@test "customer-delivery shard runner refuses output beyond its bounded capture" {
    local result="$BATS_TEST_TMPDIR/result.json" output_bytes
    make_bats_child "if [ \"\${1:-}\" = --count ]; then echo 10; exit 0; fi; echo '1..10'; for n in {1..10}; do echo \"ok \$n fixture\"; done; /usr/bin/python3 -c 'import sys; sys.stdout.write(\"x\" * 1048576)'"
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" \
        --suite functional --shard 1/38 --bats-bin "$CHILD" \
        --platform linux --result-file "$result"
    output_bytes="$(printf '%s' "$output" | wc -c)"
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"process output exceeded capture limit"* ]] \
        && [[ "$output" == *"ERROR: Bats output exceeded 65536 byte limit"* ]] \
        && [ "$output_bytes" -lt 70000 ] \
        || { printf 'bounded_output_status=%s output_bytes=%s output=%s\n' "$status" "$output_bytes" "$output"; return 1; }
    "$PYTHON" - "$result" <<'PY' || return 1
import json,pathlib,sys
record=json.loads(pathlib.Path(sys.argv[1]).read_text())
assert record == {"suite":"functional","shard":"1/38","status":"failed","exit_code":2,"phase":"shard"}
PY
}

@test "customer-delivery shard runner separates validator and fixture interpreters" {
    local observed="$BATS_TEST_TMPDIR/observed-python"
    make_bats_child "if [ \"\${1:-}\" = --count ]; then echo 10; exit 0; fi; printf '%s|%s|%s\n' \"\$CUSTOMER_DELIVERY_PYTHON\" \"\$CUSTOMER_DELIVERY_TEST_PYTHON\" \"\$CUSTOMER_SCHEMA_PYTHON\" > '$observed'; echo '1..10'; for n in {1..10}; do echo \"ok \$n fixture\"; done"
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" \
        --suite functional --shard 1/38 --bats-bin "$CHILD" \
        --python-bin /usr/bin/python3 --test-python-bin "$TRUE_BIN"
    [ "$status" -eq 0 ] \
        && [ "$(<"$observed")" = "/usr/bin/python3|$TRUE_BIN|$TRUE_BIN" ]
}

@test "customer-delivery shard runner propagates a nonzero child status" {
    make_bats_child 'if [ "${1:-}" = --count ]; then echo 10; exit 0; fi; exit 17'
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" \
        --suite functional --shard 1/38 --bats-bin "$CHILD"
    [ "$status" -eq 17 ]
}

@test "customer-delivery shard timeout kills the child group and returns 124" {
    local pid_file="$BATS_TEST_TMPDIR/descendant.pid" descendant attempt result="$BATS_TEST_TMPDIR/result.json"
    make_bats_child "if [ \"\${1:-}\" = --count ]; then echo 10; exit 0; fi; printf '%090000d\\n' 0; echo TIMEOUT-STOP-MARKER; (trap '' TERM; sleep 30) & printf '%s\\n' \"\$!\" > '$pid_file'; wait"
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" \
        --suite functional --shard 1/38 --bats-bin "$CHILD" --timeout-seconds 1 \
        --platform linux --result-file "$result"
    [ "$status" -eq 124 ] \
        && [[ "$output" == *"TIMEOUT-STOP-MARKER"* ]] \
        && [[ "$output" == *"timeout output limit: 65536 bytes"* ]] \
        && [ "$(printf '%s' "$output" | wc -c)" -lt 70000 ] \
        || return 1
    "$PYTHON" - "$result" <<'PY' || return 1
import json,pathlib,sys
record=json.loads(pathlib.Path(sys.argv[1]).read_text())
assert record == {"suite":"functional","shard":"1/38","status":"timed_out","exit_code":124,"phase":"shard"}
PY
    descendant="$(<"$pid_file")"
    for attempt in {1..10}; do
        kill -0 "$descendant" 2>/dev/null || return 0
        sleep 0.05
    done
    kill -KILL "$descendant" 2>/dev/null || true
    return 1
}

@test "customer-delivery timeout excerpt stays byte-bounded after UTF-8 replacement" {
    local result="$BATS_TEST_TMPDIR/multibyte-result.json" output_bytes
    make_bats_child "if [ \"\${1:-}\" = --count ]; then echo 10; exit 0; fi; /usr/bin/python3 -c 'import sys; sys.stdout.buffer.write(bytes([128]) * 30000); print(\"MULTIBYTE-STOP-MARKER\")'; (trap '' TERM; sleep 30) & wait"
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" \
        --suite functional --shard 1/38 --bats-bin "$CHILD" --timeout-seconds 1 \
        --platform linux --result-file "$result"
    output_bytes="$(printf '%s' "$output" | wc -c)"
    [ "$status" -eq 124 ] \
        && [[ "$output" == *"MULTIBYTE-STOP-MARKER"* ]] \
        && [[ "$output" == *"timeout output limit: 65536 bytes"* ]] \
        && [ "$output_bytes" -lt 67000 ] \
        || { printf 'multibyte_timeout_status=%s output_bytes=%s output=%s\n' "$status" "$output_bytes" "$output"; return 1; }
    "$PYTHON" - "$result" <<'PY' || return 1
import json,pathlib,sys
record=json.loads(pathlib.Path(sys.argv[1]).read_text())
assert record == {"suite":"functional","shard":"1/38","status":"timed_out","exit_code":124,"phase":"shard"}
PY
}

@test "customer-delivery authoritative count timeout kills descendants and returns structured 124" {
    local pid_file="$BATS_TEST_TMPDIR/count-descendant.pid" descendant attempt started elapsed result="$BATS_TEST_TMPDIR/count-result.json"
    make_bats_child "if [ \"\${1:-}\" = --count ]; then (trap '' TERM; sleep 30) & printf '%s\\n' \"\$!\" > '$pid_file'; wait; fi; exit 17"
    started="$("$PYTHON" -c 'import time; print(time.monotonic())')" || return 1
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" \
        --suite functional --shard 1/38 --bats-bin "$CHILD" --timeout-seconds 1 \
        --platform linux --result-file "$result"
    elapsed="$("$PYTHON" -c 'import sys,time; print(time.monotonic()-float(sys.argv[1]))' "$started")" \
        || return 1
    [ "$status" -eq 124 ] \
        && [[ "$output" == *"ERROR: authoritative count exceeded 1s: functional 1/38"* ]] \
        && [[ "$output" != *"Traceback"* ]] \
        && "$PYTHON" -c 'import sys; assert float(sys.argv[1]) < 4' "$elapsed" \
        || { printf 'count_timeout_status=%s output=%s\n' "$status" "$output"; return 1; }
    "$PYTHON" - "$result" <<'PY' || return 1
import json,pathlib,sys
record=json.loads(pathlib.Path(sys.argv[1]).read_text())
assert record == {"suite":"functional","shard":"1/38","status":"timed_out","exit_code":124,"phase":"count"}
PY
    descendant="$(<"$pid_file")"
    for attempt in {1..10}; do
        kill -0 "$descendant" 2>/dev/null || return 0
        sleep 0.05
    done
    kill -KILL "$descendant" 2>/dev/null || true
    return 1
}

@test "customer-delivery shard runner rejects empty successful Bats output" {
    make_bats_child 'if [ "${1:-}" = --count ]; then echo 10; exit 0; fi; exit 0'
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" \
        --suite functional --shard 1/38 --bats-bin "$CHILD"
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"Bats execution inventory mismatch: expected 10, observed 0"* ]]
}

@test "customer-delivery shard runner rejects a wrong Bats plan despite child success" {
    make_bats_child 'if [ "${1:-}" = --count ]; then echo 10; exit 0; fi; echo "1..1"; echo "ok 1 fixture"'
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" \
        --suite functional --shard 1/38 --bats-bin "$CHILD"
    [ "$status" -eq 2 ] \
        && [[ "$output" == *"Bats execution inventory mismatch: expected 10, observed 1"* ]]
}

@test "customer-delivery shard runner rejects alternate Bats syntax instead of dead-testing it" {
    local mutant_source="$BATS_TEST_TMPDIR/alternate.bats" probe="$BATS_TEST_TMPDIR/probe.py"
    cp "$ROOT/dev-tools/tests/check-customer-delivery.bats" "$mutant_source"
    printf '%s\n' 'function alternate_form { # @test' '  true' '}' >>"$mutant_source"
    cat >"$probe" <<'PY'
from pathlib import Path
import importlib.util
import sys
spec = importlib.util.spec_from_file_location("runner", sys.argv[1])
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
module.extract_tests(Path(sys.argv[2]))
PY
    run "$PYTHON" "$probe" "$RUNNER" "$mutant_source"
    [ "$status" -ne 0 ] \
        && [[ "$output" == *"noncanonical Bats test syntax"* ]]
}

@test "customer-delivery registry generates the complete Linux and approved macOS matrices" {
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --matrix linux
    [ "$status" -eq 0 ] \
        && "$PYTHON" -c 'import json,sys; rows=json.loads(sys.argv[1]); assert len(rows)==120 and len({(r["suite"],r["shard"]) for r in rows})==120 and [r["shard"] for r in rows if r["suite"]=="functional"]==[f"{i}/38" for i in range(1,39)]' "$output" \
        || return 1
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --matrix macos
    [ "$status" -eq 0 ] \
        && "$PYTHON" -c 'import json,sys; rows=json.loads(sys.argv[1]); assert len(rows)==94 and {r["suite"] for r in rows}=={"functional","schema","mutation"} and [r["shard"] for r in rows if r["suite"]=="functional"]==[f"{i}/38" for i in range(1,39)] and [r["shard"] for r in rows if r["suite"]=="schema"]==[f"{i}/12" for i in range(1,13)] and [r["shard"] for r in rows if r["suite"]=="mutation"]==[f"{i}/77" for i in range(14,58)]' "$output"
}

@test "customer-delivery matrix-jobs batches logical shards from measured slots" {
    local baseline="$ROOT/tests/ci-slot-baseline.json"
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --slots-baseline "$baseline" --matrix-jobs linux
    [ "$status" -eq 0 ] || return 1
    "$PYTHON" -c '
import json,sys
jobs=json.loads(sys.argv[1])
assert len(jobs)==24, len(jobs)
members=[(m["suite"], m["shard"]) for job in jobs for m in job["members"]]
assert len(members)==120 and len(set(members))==120
assert all("group" in job and "members" in job for job in jobs)
assert jobs[0]["group"]=="1/24"
for index, first in ((10, 1), (20, 58), (21, 63), (22, 68), (23, 73)):
    assert jobs[index]["group"]==f"{index + 1}/24"
    assert jobs[index]["members"]==[
        {"suite": "mutation", "shard": f"{shard}/77"}
        for shard in range(first, first + 5)
    ]
' "$output" || return 1
    "$PYTHON" - "$REGISTRY" <<'PYTHON'
from pathlib import Path
import sys

rows = [line.split() for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()]
assert [row for row in rows if row[:1] == ["mutation"] and row[1] in {"6", "13", "71", "72", "74", "75", "76", "77"}] == [
    ["mutation", "6", "77", "security", "29", "30", "linux"],
    ["mutation", "13", "77", "security", "77", "79", "linux"],
    ["mutation", "71", "77", "security", "26", "26", "linux"],
    ["mutation", "72", "77", "security", "27", "27", "linux"],
    ["mutation", "74", "77", "security", "31", "32", "linux"],
    ["mutation", "75", "77", "security", "33", "34", "linux"],
    ["mutation", "76", "77", "security", "35", "35", "linux"],
    ["mutation", "77", "77", "security", "80", "82", "linux"],
]
PYTHON
}

@test "customer-delivery group reports each shard's timing and keeps running after a timeout" {
    local results="$BATS_TEST_TMPDIR/group-results"
    make_bats_child 'if [ "${1:-}" = --count ]; then echo 1; exit 0; fi
if [[ "$2" == *"U4 receipt"* ]]; then sleep 3; fi
printf "1..1\nok 1 fixture\n"'
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --bats-bin "$CHILD" \
        --platform linux --result-dir "$results" --timeout-seconds 1 \
        --group-members '[{"suite":"mutation","shard":"1/77"},{"suite":"mutation","shard":"58/77"}]'
    [ "$status" -eq 124 ] \
        && [[ "$output" == *"=== logical shard mutation 1/77 finished: exit=124 elapsed="* ]] \
        && [[ "$output" == *"=== logical shard mutation 58/77 finished: exit=0 elapsed="* ]] \
        && [ -f "$results/mutation-1-77.json" ] \
        && [ -f "$results/mutation-58-77.json" ]
}

@test "macOS trusted-review registry work stays within a bounded shard" {
    run "$PYTHON" - "$REGISTRY" <<'PY'
from pathlib import Path
import sys

rows = [line.split() for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
        if line.startswith("functional ")]
assert [(row[1], row[2], row[4], row[5]) for row in rows if row[1] in {"27", "28"}] == [
    ("27", "38", "131", "135"),
    ("28", "38", "136", "140"),
]
PY
    [ "$status" -eq 0 ]
}

@test "cross-platform mutation cases are split into forty-four bounded exact shards" {
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check
    [ "$status" -eq 0 ] || return 1
    "$PYTHON" - "$REGISTRY" <<'PY'
import sys
rows = [line.split() for line in open(sys.argv[1], encoding="utf-8") if line.startswith("mutation ")]
portable = [row for row in rows if "macos" in row[-1]]
assert [(row[1], row[2], row[4]) for row in portable] == [
    (str(shard), "77", str(shard - 10)) for shard in range(14, 58)
]
PY
}

@test "customer-delivery aggregate accepts an exact generated result inventory" {
    local results="$BATS_TEST_TMPDIR/results"
    seed_results linux "$results" || return 1
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check-results linux "$results"
    [ "$status" -eq 0 ] \
        && [[ "$output" == *"customer_delivery_results=complete platform=linux count=120 passed=120 failed=0 timed_out=0"* ]]
}

@test "customer-delivery aggregate reports a complete timed-out inventory as failure" {
    local results="$BATS_TEST_TMPDIR/results"
    seed_results linux "$results" || return 1
    "$PYTHON" - "$results/result-1.json" <<'PY' || return 1
import json,pathlib,sys
path=pathlib.Path(sys.argv[1]); item=json.loads(path.read_text())
item.update(status="timed_out", exit_code=124)
path.write_text(json.dumps(item)+"\n")
PY
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check-results linux "$results"
    [ "$status" -eq 1 ] \
        && [[ "$output" == *"customer_delivery_results=complete platform=linux count=120 passed=119 failed=0 timed_out=1"* ]]
}

@test "customer-delivery aggregate enforces capability skip count when runner class is set" {
    local results="$BATS_TEST_TMPDIR/results"
    seed_results linux "$results" || return 1
    printf '%s\n' \
        'customer-delivery-capability-skip wrapper_root_execution_probe passwordless_sudo_unavailable' \
        >"$results/capability-skips.1.txt"
    printf '%s\n' \
        'customer-delivery-capability-skip root_writable_mutant passwordless_sudo_unavailable' \
        >"$results/capability-skips.2.txt"
    run env CUSTOMER_DELIVERY_RUNNER_CLASS=ci-general \
        "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check-results linux "$results"
    [ "$status" -eq 0 ] \
        && [[ "$output" == *"customer_delivery_capability_skips platform=linux runner_class=ci-general expected=2 observed=2"* ]]
    run env CUSTOMER_DELIVERY_RUNNER_CLASS=ci-general \
        "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check-results linux "$results"
    # Drop one skip → mismatch must fail closed.
    : >"$results/capability-skips.2.txt"
    run env CUSTOMER_DELIVERY_RUNNER_CLASS=ci-general \
        "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check-results linux "$results"
    [ "$status" -eq 2 ] && [[ "$output" == *"capability skip count mismatch"* ]]
}

@test "customer-delivery aggregate rejects a missing result" {
    local results="$BATS_TEST_TMPDIR/results"
    seed_results linux "$results" || return 1
    rm "$results/result-1.json"
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check-results linux "$results"
    [ "$status" -eq 2 ] && [[ "$output" == *"result inventory mismatch: missing"* ]]
}

@test "customer-delivery aggregate rejects a duplicate result" {
    local results="$BATS_TEST_TMPDIR/results"
    seed_results linux "$results" || return 1
    cp "$results/result-1.json" "$results/duplicate.json"
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check-results linux "$results"
    [ "$status" -eq 2 ] && [[ "$output" == *"result inventory mismatch: duplicate"* ]]
}

@test "customer-delivery aggregate rejects an extra result" {
    local results="$BATS_TEST_TMPDIR/results"
    seed_results linux "$results" || return 1
    printf '%s\n' '{"suite":"foreign","shard":"1/1","status":"passed","exit_code":0,"phase":"shard"}' >"$results/extra.json"
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check-results linux "$results"
    [ "$status" -eq 2 ] && [[ "$output" == *"result inventory mismatch: extra"* ]]
}

@test "customer-delivery aggregate rejects a changed result" {
    local results="$BATS_TEST_TMPDIR/results"
    seed_results linux "$results" || return 1
    printf '%s\n' '{"suite":"functional","shard":"9/9"}' >"$results/result-1.json"
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check-results linux "$results"
    [ "$status" -eq 2 ] && [[ "$output" == *"result inventory mismatch:"* ]] || return 1
    printf '%s\n' '{"suite":[],"shard":"1/3"}' >"$results/result-1.json"
    run "$PYTHON" "$RUNNER" --registry "$REGISTRY" --check-results linux "$results"
    [ "$status" -eq 2 ] && [[ "$output" == *"result inventory mismatch: changed"* ]]
}

@test "alarm initialization mutants cannot share a macOS budget even with exact coverage" {
    local fixture="$BATS_TEST_TMPDIR/grouped-alarm-registry.tsv"
    "$PYTHON" - "$REGISTRY" "$fixture" <<'PY' || return 1
from pathlib import Path
import sys
source, fixture = map(Path, sys.argv[1:])
rows = []
for line in source.read_text(encoding="utf-8").splitlines():
    fields = line.split()
    if fields and fields[0] == "mutation":
        if fields[1] == "47":
            assert fields[4] == "37"
            fields[4] = "37,38"
        elif fields[1] == "48":
            assert fields[4] == "38"
            # Keep exact ordinal and security coverage in the negative fixture.
            fields[3:6] = ["security", "3", "3"]
        elif fields[1] == "59":
            assert fields[3:6] == ["security", "3", "4"]
            fields[4] = "4"
        line = " ".join(fields)
    rows.append(line)
fixture.write_text("\n".join(rows) + "\n", encoding="utf-8")
PY
    run "$PYTHON" "$RUNNER" --registry "$fixture" --check
    [ "$status" -ne 0 ] \
        && [[ "$output" == *"macOS runtime-isolated test requires a dedicated shard: Alarm initialization handler-order mutant is independently killed"* ]]
}
