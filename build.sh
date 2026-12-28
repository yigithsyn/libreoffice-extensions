#!/bin/sh
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
output_dir="$root/dist"
hdf_output="$output_dir/calc-ams-adf-import.oxt"
calendar_output="$output_dir/calc-calendar.oxt"
ipython_output="$output_dir/calc-ipython-console.oxt"
markdown_output="$output_dir/writer-markdown.oxt"
hdf_temporary="$hdf_output.tmp"
calendar_temporary="$calendar_output.tmp"
ipython_temporary="$ipython_output.tmp"
markdown_temporary="$markdown_output.tmp"

if [ "$#" -gt 1 ] || { [ "$#" -eq 1 ] && [ "$1" != "--force" ]; }; then
    echo "Kullanim: $0 [--force]" >&2
    exit 2
fi
for output in "$hdf_output" "$calendar_output" "$ipython_output" "$markdown_output"; do
    if [ -e "$output" ] && [ "${1:-}" != "--force" ]; then
        echo "Cikti zaten mevcut: $output. Yeniden olusturmak icin --force kullanin." >&2
        exit 1
    fi
done

trap 'rm -f "$hdf_temporary" "$calendar_temporary" "$ipython_temporary" "$markdown_temporary"' EXIT HUP INT TERM
mkdir -p "$output_dir"
python3 - "$root" "$hdf_temporary" "$calendar_temporary" "$ipython_temporary" "$markdown_temporary" <<'PY'
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(sys.argv[1])
hdf_files = ("META-INF/manifest.xml", "Addons.xcu", "description.xml", "hdf_import.py", "hdf_worker.py")
with ZipFile(sys.argv[2], "w", ZIP_DEFLATED) as archive:
    for name in hdf_files:
        archive.write(root / "calc-ams-adf-import" / name, name)

calendar_files = ("META-INF/manifest.xml", "Addons.xcu", "Jobs.xcu", "description.xml", "calc_calendar.py", "calendar_core.py")
with ZipFile(sys.argv[3], "w", ZIP_DEFLATED) as archive:
    for name in calendar_files:
        archive.write(root / "calendar-extension" / name, name)

ipython_files = (
    "META-INF/manifest.xml",
    "description.xml",
    "registry/org/openoffice/Office/UI/Factories.xcu",
    "registry/org/openoffice/Office/UI/Sidebar.xcu",
    "icons/ipython.svg",
    "ipython_console.py",
    "console_runtime.py",
    "console_history.py",
    "live_cells.py",
)
with ZipFile(sys.argv[4], "w", ZIP_DEFLATED) as archive:
    for name in ipython_files:
        archive.write(root / "ipython-extension" / name, name)

markdown_files = (
    "META-INF/manifest.xml",
    "description.xml",
    "registry/org/openoffice/Office/UI/Factories.xcu",
    "registry/org/openoffice/Office/UI/Sidebar.xcu",
    "icons/markdown.svg",
    "markdown_writer.py",
    "markdown_preview.py",
)
with ZipFile(sys.argv[5], "w", ZIP_DEFLATED) as archive:
    for name in markdown_files:
        archive.write(root / "markdown-writer-extension" / name, name)
PY
mv -f "$hdf_temporary" "$hdf_output"
mv -f "$calendar_temporary" "$calendar_output"
mv -f "$ipython_temporary" "$ipython_output"
mv -f "$markdown_temporary" "$markdown_output"
echo "Olusturuldu: $hdf_output"
echo "Olusturuldu: $calendar_output"
echo "Olusturuldu: $ipython_output"
echo "Olusturuldu: $markdown_output"
