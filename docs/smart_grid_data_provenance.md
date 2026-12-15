# Smart Grid transformer tools and scenarios

The [Smart Grid package](../src/servers/smart_grid/) runs four optional
stdio servers. Each server has its own tool namespace. Start the command
for the domain you need and call the bare tool name on that session.
For example, the scenario name `iot.list_sensors` means `list_sensors` on
`sg-iot-mcp-server`. The [direct adapter](../src/servers/smart_grid/direct_adapter.py)
uses the qualified name. The existing general-purpose servers stay separate.

| Domain | Command | Tool names on that session |
| --- | --- | --- |
| IoT | `sg-iot-mcp-server` | `list_assets`, `get_asset_metadata`, `list_sensors`, `get_sensor_readings` |
| Failure modes | `sg-fmsr-mcp-server` | `list_failure_modes`, `search_failure_modes`, `get_sensor_correlation`, `get_dga_record`, `analyze_dga` |
| Time series | `sg-tsfm-mcp-server` | `get_rul`, `forecast_rul`, `detect_anomalies`, `trend_analysis` |
| Work orders | `sg-wo-mcp-server` | `list_fault_records`, `get_fault_record`, `create_work_order`, `list_work_orders`, `update_work_order`, `estimate_downtime` |

Use MCP `tools/list` for input schemas. Sensor windows include both bounds
and interpret timestamps without an offset as UTC. A date alone denotes
midnight at the start of that day. Use a full timestamp for an end bound
later in the day. Work orders live in the
server process and disappear when the session ends.

## Generate the public fixture

The code and scenarios come from the [MIT-licensed SmartGridBench project](https://github.com/HPML6998-S26-Team13/hpml-assetopsbench-smart-grid-mcp/tree/7592694f4cc12c210d62c339bb60e7e5f6209f77).
Run these commands from the AssetOpsBench root. Choose a fresh external
directory for the fixture. The generator uses seed 42 and needs only its
constants module, NumPy and pandas. It reads no third-party datasets and
requires no credentials.

```bash
uv sync --locked --dev --python 3.12
fixture="$HOME/smart-grid-fixture"
mkdir "$fixture" && mkdir "$fixture/data" || exit 1
rev=7592694f4cc12c210d62c339bb60e7e5f6209f77
src=https://raw.githubusercontent.com/HPML6998-S26-Team13/hpml-assetopsbench-smart-grid-mcp
for file in LICENSE data/constants.py data/generate_synthetic.py; do
  curl -fsSL "$src/$rev/$file" -o "$fixture/$file" || exit 1
done
.venv/bin/python "$fixture/data/generate_synthetic.py"
export SG_DATA_DIR="$fixture/data/processed"
```

The generator creates six CSVs. The servers read asset_metadata.csv,
sensor_readings.csv, failure_modes.csv, dga_records.csv, rul_labels.csv
and fault_records.csv from `SG_DATA_DIR`. If unset, the default is
`./data/sg_processed/` relative to the server's working directory.
Pass the same absolute directory to each server process. No CSVs are
bundled. The software license below does not grant rights to any separately
sourced dataset. This synthetic fixture exercises the tools. It does not
reproduce measurements from other datasets.

## Check the corpus and a grounded example

The [61 canonical scenarios](../src/scenarios/local/smart_grid.json)
are AOB-FMSR-001 and SGT-001 through SGT-060. SGT-036 through SGT-050
extend domain coverage. SGT-051 through SGT-060 target specific capabilities.
The optional `benchmark_design` field explains the intended distinction.
The `ground_truth.must_NOT_include` list flags claims to exclude from an answer.

The [five negative controls](../src/scenarios/local/smart_grid_negative_checks.json)
are SG-NEG-001 through SG-NEG-005. Keep them out of evaluation. The tests
check the exact IDs, tool names, and domain tags and require all five
invalid cases to fail the same contract that the canonical cases pass.

SGT-033 takes its 95 °C operating limit from the source project's
[over-temperature example](https://github.com/HPML6998-S26-Team13/hpml-assetopsbench-smart-grid-mcp/blob/7592694f4cc12c210d62c339bb60e7e5f6209f77/docs/knowledge/scenario_generation_support.json#L264-L266).

For SGT-001, look up transformer T-011 and compare each sensor's latest
timestamp and value against the generated rows. Request up to 1,000 rows
because the default limit returns the first 100 in chronological order.
This checks a retrieval task without running an agent or a judge.

```bash
.venv/bin/python -m pytest src/servers/smart_grid/tests
.venv/bin/python - <<'PY'
import csv
import os
from pathlib import Path
from servers.smart_grid.direct_adapter import get_tool

asset = "T-011"
assert get_tool("iot.get_asset_metadata")(asset)["transformer_id"] == asset
latest = {}
with (Path(os.environ["SG_DATA_DIR"]) / "sensor_readings.csv").open() as f:
    for row in csv.DictReader(f):
        if row["transformer_id"] == asset:
            key = row["sensor_id"]
            if key not in latest or row["timestamp"] > latest[key]["timestamp"]:
                latest[key] = row
sensors = get_tool("iot.list_sensors")(asset)
assert {s["sensor_id"] for s in sensors} == set(latest) and len(latest) == 6
for key, expected in sorted(latest.items()):
    last = get_tool("iot.get_sensor_readings")(asset, key, limit=1000)[-1]
    assert last["timestamp"] == expected["timestamp"]
    assert last["value"] == float(expected["value"])
    assert last["unit"] == expected["unit"]
    print(key, last["timestamp"], last["value"])
PY
```

## License for the adapted SmartGridBench files

```text
MIT License

Copyright (c) 2026 Team 13 / District 1101, Columbia University COMS E6998

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
