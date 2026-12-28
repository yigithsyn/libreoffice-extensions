"use strict";

const path = require("node:path");

function csvField(value) {
    if (value === null || value === undefined) {
        return "";
    }
    let text = typeof value === "object" ? JSON.stringify(value) : String(value);
    if (typeof value === "string" && /^[\t\r\n ]*[=+\-@]/.test(text)) {
        text = `'${text}`;
    }
    return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

function csvRow(values) {
    return `${values.map(csvField).join(",")}\r\n`;
}

function csvComments(lines) {
    return lines.map((line) => `# ${String(line).replace(/[\r\n]+/g, " ")}\r\n`).join("");
}

function filePart(value) {
    const cleaned = value
        .replace(/[<>:"/\\|?*\x00-\x1f]/g, "_")
        .replace(/[. ]+$/g, "")
        .trim();
    return cleaned || "dataset";
}

function datasetFileName(datasetPath) {
    const datasetName = datasetPath.split("/").filter(Boolean).at(-1);
    return `${filePart(datasetName || "dataset")}.csv`;
}

function frequencyFileName(frequency) {
    return `${filePart(Number(frequency).toString())}.csv`;
}

function attributesFileName() {
    return "attributes.txt";
}

function pathStem(sourcePath) {
    return path.parse(sourcePath).name;
}

function sourceDirectoryName(sourcePath) {
    return filePart(pathStem(sourcePath));
}

module.exports = {
    attributesFileName,
    csvComments,
    csvField,
    csvRow,
    datasetFileName,
    frequencyFileName,
    sourceDirectoryName,
};
