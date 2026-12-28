# Writer Markdown

Markdown Writer, Writer belgesindeki Markdown kaynağı ile ayrı Writer
önizlemesini iki yönlü eşitler. Kaynakta yazdıklarınız önizlemeye; önizlemede
yaptığınız desteklenen biçim düzenlemeleri Markdown kaynağına aktarılır.
Kaynak belgeyi normal Writer kaydetme komutuyla kendiniz kaydedin.

## Kurulum

`writer-markdown.oxt` dosyasını **Araçlar → Eklentiler** üzerinden kurun.
Eklenti `markdown-it-py` paketini LibreOffice'in kullandığı Python ortamında
gerektirir. Windows'ta varsayılan kurulum için:

```powershell
& "C:\Program Files\LibreOffice\program\python.exe" -m pip install --user "markdown-it-py>=3,<5"
```

Linux/Pardus'ta paketi LibreOffice Python ortamına dağıtımınızın uygun paket
yöneticisi veya pip ile kurun. Sonrasında LibreOffice'i yeniden başlatın.
Paket eksikse hata kenar çubuğunda gösterilir.

## Kullanım

1. Writer'da yeni bir belgeye Markdown kaynak metnini düz metin olarak yazın
   veya yapıştırın. Kaynağı normal Writer kaydetme işlemiyle saklayın.
   Bir `.md` dosyasını Markdown içe aktarma filtresiyle açmak kaynak yerine
   biçimlendirilmiş belgeyi gösterebilir.
2. **Görünüm → Kenar Çubuğu** üzerinden **Markdown** panelini açın ve
   **Önizlemeyi başlat** düğmesine basın.
3. Ayrı açılan önizleme penceresini kaynak pencerenin yanına yerleştirin.
   Her iki belgede de düzenleme yapabilirsiniz; son değişiklikten yaklaşık
   300 ms sonra karşı belge eşitlenir.
4. İki belge kısa süre içinde ayrı ayrı değişirse panel çakışma bildirir.
   **Markdown → Önizleme** veya **Önizleme → Markdown** düğmesiyle korunacak
   tarafı seçin.
5. **Durdur** ile güncellemeyi durdurabilirsiniz; pencereler açık kalır.

Başlıklar, paragraflar, kalın ve italik metin, listeler, bağlantılar, alıntılar
ve kod blokları CommonMark üzerinden Writer'a aktarılır. Ham HTML çalıştırılmaz;
görseller yüklenmez. Tablo, matematik, sözdizimi renklendirme ve otomatik
içindekiler ilk sürüm kapsamında değildir. Önizlemede bu biçimlerin dışındaki
özel Writer biçimleri Markdown'a aktarılırken kaybolabilir; dönüştürülemeyen
biçim ve nesnelerin bulunduğu yere `<Markdown Exception>` işareti eklenir.
İşaret, biçimin kaybolacağını belirtir; metin içeriği mümkün olduğunca korunur.
Bu uyarılar ve işlem hataları, kenar bölmesinin altındaki salt okunur günlük
alanında da gösterilir. Günlükteki numaralar önizlemedeki içerik bloklarını
belirtir; belge metni günlüğe yazılmaz.

Önizleme belgesindeki düzenlemeler desteklenen Markdown biçimlerine çevrilip
kaynak belgeye aktarılır. Desteklenmeyen Writer özelliklerini korumak için
önemli belgelerin yedeğini alın. Kaynak veya önizleme belgesinin kapatılması
canlı güncellemeyi durdurur.
