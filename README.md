# LibreOffice eklentileri

Bu depo Calc ve Writer için eklentiler içerir; kurulum, kullanım ve özellik ayrıntıları
her eklentinin kendi belgesindedir.

## Calc eklentileri

- [Calc AMS .adf Import](./docs/calc-ams-adf-import.md) — HDF5 biçimindeki ADF ve HDF5 veri kümelerini yeni bir Calc çalışma kitabına aktarır.
- [Calc Takvim](./docs/calc-calendar.md) — Yılın aylarını ayrı Calc sayfalarında hücre takvimi olarak gösterir.
- [Calc IPython Konsolu](./docs/calc-ipython.md) — Calc kenar çubuğuna, aşamalı olarak yerleşik Python ve IPython konsolu için panel ekler.

## Writer eklentileri

- [Writer Markdown](./docs/writer-markdown.md) — Writer belgesinde Markdown sözdizimini yazarken canlı olarak biçimlendirir; kenar çubuğu kullanılmaz.

## VS Code eklentileri

- [Calc AMS .adf Import for VS Code](./vscode-calc-ams-adf-import/README.md) — HDF5 tabanlı ADF dosyalarındaki veri kümelerini ve Radiation Pattern frekans dilimlerini CSV olarak dışa aktarır. Çıktılar kaynak dosyanın yanında, uzantısız dosya adıyla açılan klasöre yazılır; dosyalarda kaynak yolu ve sütun bilgisi yorum satırı olarak bulunur.

Önceden kurulmuş Python Calc İşlevleri eklentisi, LibreOffice'te **Araçlar →
Eklentiler** üzerinden ayrıca kaldırılmalıdır.

## Derleme

- Linux: `./build.sh --force` tüm eklentileri `dist/` altında oluşturur.
- Windows 64-bit: `.\build.ps1 -Python "C:\Program Files\LibreOffice\program\python.exe" -Force` komutu eklentileri oluşturur; ayrıntılar [derleme talimatlarında](./docs/calc-ams-adf-import.md#derleme).

Derleme çıktıları `calc-ams-adf-import.oxt`, `calc-calendar.oxt`,
`calc-ipython.oxt` ve `writer-markdown.oxt` dosyalarıdır. VS Code `.vsix`
paketi, [VS Code eklenti yönergelerinde](./vscode-calc-ams-adf-import/README.md#build-and-test)
anlatıldığı gibi ayrı oluşturulur.
