"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const os = require("node:os");
const path = require("node:path");
const Module = require("node:module");

const vscodeMock = {
    workspace: {
        getConfiguration: () => ({ get: (_name, fallback) => fallback }),
    },
};
const originalLoad = Module._load;
Module._load = function load(request, parent, isMain) {
    return request === "vscode" ? vscodeMock : originalLoad.call(this, request, parent, isMain);
};
const { exportToCsv } = require("../extension");
Module._load = originalLoad;

test("exports commented CSV and attributes into a source-named folder without overwriting", async () => {
    const directory = await fs.mkdtemp(path.join(os.tmpdir(), "ams-adf-export-"));
    try {
        const source = path.join(directory, "sample.h5");
        const worker = path.join(directory, "worker.py");
        const outputDirectory = path.join(directory, "sample");
        await fs.mkdir(outputDirectory);
        const existingDataCsv = path.join(outputDirectory, "values.csv");
        await fs.writeFile(source, "");
        await fs.writeFile(existingDataCsv, "keep this file\r\n");
        await fs.writeFile(
            worker,
            [
                "import json",
                "for row in [",
                '    {"type": "header", "values": ["name", "value"]},',
                '    {"type": "data", "values": ["=1+1", 42]},',
                '    {"type": "attributes_header", "values": ["Object", "Attribute", "Value"]},',
                '    {"type": "attribute", "values": ["/group/values", "unit", "V"]},',
                "]:",
                "    print(json.dumps(row))",
                "",
            ].join("\n"),
        );

        const outputs = await exportToCsv(source, worker, ["export", source, "/group/values"]);

        assert.deepEqual(outputs.map((output) => path.basename(output)), [
            "values_2.csv",
            "attributes.txt",
        ]);
        assert.ok(outputs.every((output) => path.dirname(output) === outputDirectory));
        assert.equal(await fs.readFile(existingDataCsv, "utf8"), "keep this file\r\n");
        assert.equal(
            await fs.readFile(outputs[0], "utf8"),
            `# Source: ${source}\r\n# Dataset: /group/values\r\n# name,value\r\n'=1+1,42\r\n`,
        );
        assert.equal(
            await fs.readFile(outputs[1], "utf8"),
            `# Source: ${source}\r\n# HDF5 attributes\r\n# Object,Attribute,Value\r\n/group/values,unit,V\r\n`,
        );
    } finally {
        await fs.rm(directory, { recursive: true, force: true });
    }
});

test("names frequency exports by frequency in GHz and includes a comment header", async () => {
    const directory = await fs.mkdtemp(path.join(os.tmpdir(), "ams-adf-frequency-"));
    try {
        const source = path.join(directory, "test.adf");
        const worker = path.join(directory, "worker.py");
        await fs.writeFile(source, "");
        await fs.writeFile(
            worker,
            [
                "import json",
                "for row in [",
                '    {"type": "frequency_header", "frequency": 9.5125, "values": ["real", "imag"]},',
                '    {"type": "data", "values": [1.0, 2.0]},',
                '    {"type": "attributes_header", "values": ["Object", "Attribute", "Value"]},',
                "]:",
                "    print(json.dumps(row))",
                "",
            ].join("\n"),
        );

        const outputs = await exportToCsv(
            source,
            worker,
            ["frequency_export", source, "/Radiation Pattern/Radiation Pattern"],
        );

        assert.deepEqual(outputs.map((output) => path.relative(directory, output)), [
            path.join("test", "9.5125.csv"),
            path.join("test", "attributes.txt"),
        ]);
        assert.match(
            await fs.readFile(outputs[0], "utf8"),
            new RegExp(`^# Source: ${source.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\r\\n# Frequency: 9\\.5125 GHz\\r\\n# real,imag\\r\\n`),
        );
    } finally {
        await fs.rm(directory, { recursive: true, force: true });
    }
});
