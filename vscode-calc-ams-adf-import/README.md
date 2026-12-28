# VS Code için Calc AMS .adf Import

HDF5 tabanlı `.adf` ve HDF5 dosyalarındaki veri kümelerini Visual Studio
Code'dan CSV'ye aktarır. Eklenti depodaki ortak HDF5 okuyucusunu kullanır ve
kaynak dosyayı değiştirmez. HDF5 biçiminde olmayan `.adf` dosyaları
desteklenmez.

## Gereksinimler

- Python 3.8 veya üzeri (`PATH` üzerinde olmalı ya da
  `calcAmsAdfImport.pythonPath` ayarında belirtilmeli).
- Seçilen Python yorumlayıcısında `h5py` ve NumPy:

  ```sh
  python -m pip install h5py numpy
  ```

## Kullanım

- Komut Paleti'nden **AMS .adf Import: Veri Kümesini CSV'ye Aktar** komutunu
  çalıştırın veya Explorer'da bir `.adf`/HDF5 dosyasına sağ tıklayın. Ardından
  dışa aktarılacak veri kümesini seçin.
- **AMS .adf Import: Radiation Pattern'i Frekansa Göre Aktar** komutu,
  `/Radiation Pattern/Radiation Pattern` veri kümesindeki her frekans için
  `9.5125.csv` gibi adlarla ayrı bir CSV oluşturur.
- Çıktılar kaynak dosyanın uzantısız adıyla oluşturulan klasöre yazılır.
  Örneğin `test.adf` için `test/` klasörü açılır; veri kümeleri kendi adıyla
  (`Radiation Pattern.csv`), öznitelikler `attributes.txt` olarak kaydedilir.
- Her dosya tam kaynak yolu (`# Source: C:\...\test.adf`), veri kümesi/frekans
  bilgisi ve sütun listesini (`# Pol,x,y,re,im`) içeren yorum
  satırlarıyla başlar; ardından doğrudan veri satırları gelir.
  `attributes.txt` içeriği de CSV biçimindedir.
- Var olan dosyalar korunur; aynı adda çıktı varsa artan sayılı suffix kullanılır.
- İşlem tamamlandığında **İlk CSV'yi aç** seçeneğiyle sonucu VS Code'da açın.
- Depodaki `tests/test.hdf` dosyasından dışa aktarımlar `tests/test/` klasöründe
  oluşturulur; bu test çıktıları `.gitignore` ile yok sayılır.

Büyük veri kümelerinin aktarılması zaman ve disk alanı gerektirebilir.
Desteklenmeyen HDF5 değerleri ve Calc satır/sütun sınırını aşan veri kümeleri
hata olarak bildirilir.

## Derleme ve test

Bu klasörde aşağıdaki komutları çalıştırın:

```sh
npm install
npm test
npm run package
```

Oluşturulan `../dist/calc-ams-adf-import-vscode.vsix` dosyasını VS Code
Extensions görünümündeki **Install from VSIX...** komutuyla kurabilirsiniz.
Paketleme sırasında ortak okuyucu VSIX içine kopyalanır; okuyucunun kaynak
dosyası `../calc-ams-adf-import/hdf_worker.py` konumundadır.
