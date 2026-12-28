# LibreOffice eklentileri

Bu depo Calc ve Writer için eklentiler içerir; kurulum, kullanım ve özellik ayrıntıları
her eklentinin kendi belgesindedir.

## Calc eklentileri

- [AMS .adf Import](./docs/hdf5-import.md) — HDF5 biçimindeki ADF ve HDF5 veri kümelerini yeni bir Calc çalışma kitabına aktarır.
- [Calc Takvim](./docs/calc-calendar.md) — Yılın aylarını ayrı Calc sayfalarında hücre takvimi olarak gösterir.
- [Calc IPython Konsolu](./docs/ipython-console.md) — Calc kenar çubuğuna, aşamalı olarak yerleşik Python ve IPython konsolu için panel ekler.

## Writer eklentileri

- [Markdown Writer](./docs/markdown-writer.md) — Writer belgesindeki Markdown kaynağını ayrı bir Writer belgesinde canlı önizler.

Önceden kurulmuş Python Calc İşlevleri eklentisi, LibreOffice'te **Araçlar →
Eklentiler** üzerinden ayrıca kaldırılmalıdır.

## Derleme

- Linux: `./build.sh --force` tüm eklentileri `dist/` altında oluşturur.
- Windows 64-bit: `.\build.ps1 -Python "C:\Program Files\LibreOffice\program\python.exe" -Force` komutu eklentileri oluşturur; ayrıntılar [derleme talimatlarında](./docs/hdf5-import.md#derleme).

Derleme çıktıları `calc-ams-adf-import.oxt`, `calc-calendar.oxt`,
`calc-ipython-console.oxt` ve `writer-markdown.oxt` dosyalarıdır.
