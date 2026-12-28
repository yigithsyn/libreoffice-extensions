"use strict";

const fs = require("node:fs");
const path = require("node:path");

const source = path.resolve(__dirname, "..", "calc-ams-adf-import", "hdf_worker.py");
const targetDirectory = path.join(__dirname, "worker");
const target = path.join(targetDirectory, "hdf_worker.py");

fs.mkdirSync(targetDirectory, { recursive: true });
fs.copyFileSync(source, target);
console.log(`Prepared shared HDF5 reader: ${path.relative(__dirname, target)}`);
