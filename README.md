# SysMate TUI

Linux üzerinde curses tabanlı, klavye ile gezilen, sol menü + sağ içerik + alt durum çubuğu yerleşimine sahip, sistem bilgileri / disk / ağ / servis / güncelleme kontrolü gibi komutları çalıştıran, üretim kalitesine yakın bir terminal uygulamasıdır.

## Kurulum

```bash
sudo apt update
sudo apt install -y python3 python3-pip
pip3 install -r requirements.txt
chmod +x sysmate/sysmate_tui.py
```

## Çalıştırma

```bash
./sysmate/sysmate_tui.py
```

SSH ile bağlandıktan sonra doğrudan çalıştırabilirsiniz.

## Kısayollar

- ↑/↓, j/k: Menüde gezinme
- Enter/Space: İçeriği yenile
- R: Yenile
- T: Otomatik yenileme (2s)
- G: apt update (onaylı, sudo gerekebilir)
- H: Yardım
- PgUp/PgDn: İçeriği kaydır
- Q: Çıkış

## Güvenlik Notları

- sudo gerektiren komutlarda şifre istemi terminal tarafından gösterilebilir; curses içinde deneyim karmaşık olabilir. Gerekirse ayrı terminalde çalıştırın veya `sudo -v` ile önceden yetkilendirin.
- Komutlar sabit ve güvenli çağrılır (`shell=False`).

## Bağımlılıklar

- Python 3.8+
- `psutil` (opsiyonel fakat tavsiye edilir)
- Sistem araçları: `df`, `ip` veya `ifconfig`, `systemctl` veya `service`, `apt`

## Testler

```bash
pytest -q
```

## Lisans

MIT
