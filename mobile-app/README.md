# Kepler Mobile Approver

Kepler agent authorization projesinin mobile approval client'i.

## Rol

- Auth Server'a ogrenci numarasi ve sifre ile giris yapar
- Bu cihazi Auth Server'a kaydeder
- Bekleyen onay taleplerini listeler
- Kullaniciya hangi agent'in, hangi sistemde, hangi izinleri istedigini gosterir
- Approve/deny kararini cihaz anahtari ile imzalayip Auth Server'a yollar

Uygulama Kepler ile dogrudan konusmaz. Tek backend yuzeyi `services/auth_server`'dir.

## Android-first

Bu fazda Android shell hazirdir. iOS ikinci fazdir.

## Calistirma

```bash
cd mobile-app
flutter pub get
flutter run --dart-define=AUTH_SERVER_URL=http://10.0.2.2:8001
```

Fiziksel cihazda `10.0.2.2` yerine gelistirme makinesinin LAN IP'si verilmeli.
