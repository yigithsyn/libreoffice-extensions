"use strict";

const vscode = require("vscode");
const fs = require("node:fs");
const fsp = fs.promises;
const path = require("node:path");
const { spawn } = require("node:child_process");
const readline = require("node:readline");
const {
    attributesFileName,
    csvComments,
    csvRow,
    datasetFileName,
    frequencyFileName,
    sourceDirectoryName,
} = require("./csv");

const supportedExtensions = new Set([".adf", ".hdf", ".h5", ".hdf5", ".he5"]);
const frequencyDataset = "/Radiation Pattern/Radiation Pattern";
const STDERR_LIMIT = 64 * 1024;
const BATCH_LIMIT = 256 * 1024;

function workerScript(context) {
    const packaged = context.asAbsolutePath(path.join("worker", "hdf_worker.py"));
    if (fs.existsSync(packaged)) {
        return packaged;
    }
    return path.resolve(context.extensionPath, "..", "calc-ams-adf-import", "hdf_worker.py");
}

function pythonPath() {
    return vscode.workspace
        .getConfiguration("calcAmsAdfImport")
        .get("pythonPath", "python");
}

function processError(detail, code) {
    const message = detail.trim();
    if (message) {
        return new Error(message);
    }
    return new Error(`HDF5 okuyucu başarısız oldu (çıkış kodu ${code}).`);
}

function runWorker(executable, script, args) {
    return new Promise((resolve, reject) => {
        const child = spawn(executable, [script, ...args], {
            env: { ...process.env, PYTHONUTF8: "1" },
            windowsHide: true,
        });
        let stdout = "";
        let stderr = "";
        child.stdout.setEncoding("utf8");
        child.stderr.setEncoding("utf8");
        child.stdout.on("data", (chunk) => {
            stdout += chunk;
        });
        child.stderr.on("data", (chunk) => {
            if (stderr.length < STDERR_LIMIT) {
                stderr += chunk.slice(0, STDERR_LIMIT - stderr.length);
            }
        });
        child.once("error", reject);
        child.once("close", (code) => {
            if (code === 0) {
                resolve(stdout);
            } else {
                reject(processError(stderr, code));
            }
        });
    });
}

async function chooseSourceFile(uri) {
    if (uri && uri.scheme === "file") {
        return uri.fsPath;
    }
    const activeUri = vscode.window.activeTextEditor?.document.uri;
    if (activeUri?.scheme === "file" && supportedExtensions.has(path.extname(activeUri.fsPath).toLowerCase())) {
        return activeUri.fsPath;
    }
    const selected = await vscode.window.showOpenDialog({
        canSelectFiles: true,
        canSelectFolders: false,
        canSelectMany: false,
        filters: { "ADF / HDF5": ["adf", "hdf", "h5", "hdf5", "he5"] },
        openLabel: "HDF5 dosyası seç",
    });
    return selected?.[0]?.fsPath;
}

async function selectDataset(sourcePath, script) {
    const output = await runWorker(pythonPath(), script, ["list", sourcePath]);
    const datasets = JSON.parse(output);
    if (!Array.isArray(datasets) || datasets.length === 0) {
        throw new Error("Dosyada veri kümesi bulunamadı.");
    }
    const selected = await vscode.window.showQuickPick(
        datasets.map((dataset) => ({
            label: dataset.path,
            description: Array.isArray(dataset.shape) ? `[${dataset.shape.join(", ")}]` : "boş veri alanı",
            detail: dataset.dtype,
            path: dataset.path,
        })),
        {
            title: "Aktarılacak HDF5 veri kümesini seçin",
            placeHolder: "Veri kümesi yolu, boyutları ve türü",
            matchOnDescription: true,
            matchOnDetail: true,
            ignoreFocusOut: true,
        },
    );
    return selected?.path;
}

async function exportToCsv(sourcePath, script, args) {
    const temporaryDirectory = await fsp.mkdtemp(
        path.join(path.dirname(sourcePath), ".ams-adf-import-"),
    );
    const outputs = [];
    let activeOutput;
    let child;
    let stderr = "";
    let closePromise;
    async function flush() {
        if (activeOutput?.batch.length) {
            await activeOutput.handle.writeFile(activeOutput.batch.join(""));
            activeOutput.batch = [];
            activeOutput.batchSize = 0;
        }
    }

    async function closeActiveOutput() {
        if (!activeOutput) {
            return;
        }
        await flush();
        await activeOutput.handle.close();
        activeOutput = undefined;
    }

    async function startOutput(fileName) {
        await closeActiveOutput();
        const temporaryPath = path.join(temporaryDirectory, `${outputs.length}.csv`);
        const handle = await fsp.open(temporaryPath, "wx");
        activeOutput = { fileName, temporaryPath, handle, batch: [], batchSize: 0 };
        outputs.push(activeOutput);
    }

    async function writeComments(lines) {
        activeOutput.batch.push(csvComments(lines));
        activeOutput.batchSize += activeOutput.batch[activeOutput.batch.length - 1].length;
    }

    async function writeRecord(record) {
        if (record.type === "header") {
            await startOutput(datasetFileName(args[2]));
            await writeComments([
                `Source: ${sourcePath}`,
                `Dataset: ${args[2]}`,
                csvRow(record.values).trimEnd(),
            ]);
        } else if (record.type === "frequency_header") {
            const fileName = frequencyFileName(record.frequency);
            await startOutput(fileName);
            await writeComments([
                `Source: ${sourcePath}`,
                `Frequency: ${record.frequency} GHz`,
                csvRow(record.values).trimEnd(),
            ]);
        } else if (record.type === "attributes_header") {
            await startOutput(attributesFileName());
            await writeComments([
                `Source: ${sourcePath}`,
                "HDF5 attributes",
                csvRow(record.values).trimEnd(),
            ]);
        } else if (record.type !== "data" && record.type !== "attribute") {
            throw new Error(`Bilinmeyen HDF5 kayıt türü: ${record.type}`);
        } else {
            activeOutput.batch.push(csvRow(record.values));
            activeOutput.batchSize += activeOutput.batch[activeOutput.batch.length - 1].length;
            if (activeOutput.batchSize >= BATCH_LIMIT) {
                await flush();
            }
        }

        if (!activeOutput) {
            throw new Error("HDF5 okuyucu CSV başlığı olmadan veri döndürdü.");
        }
    }

    try {
        child = spawn(pythonPath(), [script, ...args], {
            env: { ...process.env, PYTHONUTF8: "1" },
            windowsHide: true,
        });
        child.stderr.setEncoding("utf8");
        child.stderr.on("data", (chunk) => {
            if (stderr.length < STDERR_LIMIT) {
                stderr += chunk.slice(0, STDERR_LIMIT - stderr.length);
            }
        });
        closePromise = new Promise((resolve, reject) => {
            child.once("error", (error) => resolve({ error }));
            child.once("close", (code) => resolve({ code }));
        });

        const lines = readline.createInterface({ input: child.stdout, crlfDelay: Infinity });
        for await (const line of lines) {
            if (line) {
                await writeRecord(JSON.parse(line));
            }
        }
        await closeActiveOutput();
        const result = await closePromise;
        if (result.error) {
            throw result.error;
        }
        if (result.code !== 0) {
            throw processError(stderr, result.code);
        }
        if (outputs.length === 0) {
            throw new Error("HDF5 okuyucu CSV aktarım verisi döndürmedi.");
        }

        const reservedPaths = [];
        const outputDirectory = path.join(
            path.dirname(sourcePath),
            sourceDirectoryName(sourcePath),
        );
        await fsp.mkdir(outputDirectory, { recursive: true });
        try {
            for (const output of outputs) {
                const targetPath = await reserveOutputPath(
                    outputDirectory,
                    output.fileName,
                );
                output.targetPath = targetPath;
                reservedPaths.push(targetPath);
            }
            for (const output of outputs) {
                await fsp.copyFile(output.temporaryPath, output.targetPath);
            }
        } catch (error) {
            await Promise.all(reservedPaths.map((filePath) => fsp.rm(filePath, { force: true })));
            throw error;
        }
        return outputs.map((output) => output.targetPath);
    } catch (error) {
        child?.kill();
        if (closePromise) {
            await closePromise.catch(() => {});
        }
        await closeActiveOutput().catch(() => {});
        throw error;
    } finally {
        await fsp.rm(temporaryDirectory, { recursive: true, force: true });
    }
}

async function reserveOutputPath(directory, fileName) {
    const parsed = path.parse(fileName);
    for (let suffix = 1; ; suffix += 1) {
        const candidate = suffix === 1
            ? path.join(directory, fileName)
            : path.join(directory, `${parsed.name}_${suffix}${parsed.ext}`);
        try {
            const handle = await fsp.open(candidate, "wx");
            await handle.close();
            return candidate;
        } catch (error) {
            if (error.code !== "EEXIST") {
                throw error;
            }
        }
    }
}

async function showExportResult(paths) {
    const action = await vscode.window.showInformationMessage(
        `${paths.length} CSV dosyası oluşturuldu.`,
        "İlk CSV'yi aç",
        "Klasörde göster",
    );
    if (action === "İlk CSV'yi aç") {
        const document = await vscode.workspace.openTextDocument(paths[0]);
        await vscode.window.showTextDocument(document);
    } else if (action === "Klasörde göster") {
        await vscode.commands.executeCommand("revealFileInOS", vscode.Uri.file(paths[0]));
    }
}

async function importDataset(context, uri) {
    const sourcePath = await chooseSourceFile(uri);
    if (!sourcePath) {
        return;
    }
    const script = workerScript(context);
    const datasetPath = await selectDataset(sourcePath, script);
    if (!datasetPath) {
        return;
    }
    const paths = await vscode.window.withProgress(
        { location: vscode.ProgressLocation.Notification, title: "HDF5 veri kümesi CSV'ye aktarılıyor..." },
        () => exportToCsv(sourcePath, script, ["export", sourcePath, datasetPath]),
    );
    await showExportResult(paths);
}

async function importRadiationPattern(context, uri) {
    const sourcePath = await chooseSourceFile(uri);
    if (!sourcePath) {
        return;
    }
    const script = workerScript(context);
    const paths = await vscode.window.withProgress(
        { location: vscode.ProgressLocation.Notification, title: "Radiation Pattern frekanslara göre CSV'ye aktarılıyor..." },
        () => exportToCsv(
            sourcePath,
            script,
            ["frequency_export", sourcePath, frequencyDataset],
        ),
    );
    await showExportResult(paths);
}

function activate(context) {
    context.subscriptions.push(
        vscode.commands.registerCommand("calcAmsAdfImport.importDataset", async (uri) => {
            try {
                await importDataset(context, uri);
            } catch (error) {
                vscode.window.showErrorMessage(`HDF5 CSV aktarımı başarısız: ${error.message}`);
            }
        }),
        vscode.commands.registerCommand("calcAmsAdfImport.importRadiationPattern", async (uri) => {
            try {
                await importRadiationPattern(context, uri);
            } catch (error) {
                vscode.window.showErrorMessage(`Radiation Pattern aktarımı başarısız: ${error.message}`);
            }
        }),
    );
}

function deactivate() {}

module.exports = { activate, deactivate, exportToCsv };
