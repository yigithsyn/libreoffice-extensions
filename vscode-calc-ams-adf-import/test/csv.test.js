"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {
    csvField,
    csvRow,
    csvComments,
    datasetFileName,
    frequencyFileName,
    attributesFileName,
    sourceDirectoryName,
} = require("../csv");

test("CSV escaping quotes fields containing commas, quotes, or line breaks", () => {
    assert.equal(csvField('A,"B"\nC'), '"A,""B""\nC"');
    assert.equal(csvRow(["plain", null, { real: 1 }]), 'plain,,"{""real"":1}"\r\n');
});

test("CSV string values that could be interpreted as formulas are kept as text", () => {
    assert.equal(csvField("=1+1"), "'=1+1");
    assert.equal(csvField("-2"), "'-2");
    assert.equal(csvField(-2), "-2");
});

test("output names are derived safely from source and dataset paths", () => {
    assert.equal(datasetFileName("/group/data"), "data.csv");
    assert.equal(datasetFileName("/"), "dataset.csv");
    assert.equal(frequencyFileName(9.5125), "9.5125.csv");
    assert.equal(attributesFileName(), "attributes.txt");
    assert.equal(sourceDirectoryName("C:\\data\\test.adf"), "test");
});

test("comment metadata is prefixed and remains on one comment line", () => {
    assert.equal(csvComments(["Source: test.adf", "Dataset: /group\nmalicious"]), "# Source: test.adf\r\n# Dataset: /group malicious\r\n");
});
