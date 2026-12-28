# Writer Markdown

Writer Markdown, Writer'da Markdown sözdizimini yazıldığı sırada biçimlendirir.
Ayırıcı önizleme penceresi veya kenar çubuğu kullanılmaz; düzenleme tek Writer
belgesi içinde yapılır.

## Kurulum

`writer-markdown.oxt` dosyasını **Araçlar → Eklentiler** üzerinden kurun.
LibreOffice'in kullandığı Python ortamına bağımlılıkları kurun:

```powershell
& "C:\Program Files\LibreOffice\program\python.exe" -m pip install --user "markdown-it-py>=3,<5" "markitdown>=0.1"
```

Linux/Pardus'ta aynı paketleri dağıtımınızın uygun paket yöneticisi veya pip ile
LibreOffice Python ortamına kurun. Sonrasında LibreOffice'i yeniden başlatın.

## Kullanım

1. Writer'da yeni veya mevcut bir belge açın.
2. Markdown sözdizimini doğrudan belgeye yazın.
3. Yaklaşık 300 ms sonra başlık, kalın, italik, listeler, alıntılar, bağlantılar
   ve kod biçimleri Writer içinde uygulanır.
4. Biçimlendirilmiş metni normal Writer düzenleme araçlarıyla değiştirebilirsiniz.
5. İmleci bir satıra götürdüğünüzde o satırın saklanan Markdown sözdizimi
   görünür. Satır dışına geçtiğinizde biçimlendirilmiş hâli korunur.
6. Markdown sözdizimini doğrudan görmek veya tüm belgeyi düzenlemek için
   **Markdown → Markdown kaynağını düzenle** seçeneğini kullanın.
7. **Markdown → Biçimli belgeyi düzenle** seçeneği WYSIWYG düzenleme moduna döner.
8. Gerekirse **Markdown → Canlı biçimlendirmeyi durdur** seçeneğini kullanın.

Eklenti, Markdown göstergeleri içeren Writer belgelerinde işlevseldir. Düz
metin ve biçimlendirilmiş belgeler bozulmadan düzenlenmeye devam eder.

## Teknoloji

- `markdown-it-py`: Markdown metnini güvenli HTML'e dönüştürür.
- `markitdown`: düzenlenebilir Writer içeriğinin Markdown'a dönüşümünde
  kullanılmak üzere entegrasyondadır.
- Kenar çubuğu kayıtları ve ayrı önizleme belgesi bu sürümde kaldırılmıştır.
