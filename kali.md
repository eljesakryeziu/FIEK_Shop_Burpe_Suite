# Si t'i ekzekutoni testet në Kali Linux (udhëzues i shpejtë)

Gjithçka në këtë projekt është ndërtuar për t'u ekzekutuar në **Kali Linux**: aplikacioni është
Flask/Python3 (vjen gati në Kali) dhe Burp Suite është i para-instaluar.

## 1. Shpaketo dosjen
```bash
cd ~/Desktop
unzip FIEK_Shop_Projekt2.zip
cd fiekshop
```

## 2. Instalo Flask (nëse mungon)
```bash
sudo apt update && sudo apt install python3-flask
# ose, nëse apt nuk e gjen:
pip install flask --break-system-packages
```

## 3. Nis të dyja versionet (dy tabe terminali)
```bash
# Terminali 1 — versioni i CENUESHËM
python3 app.py --reset            # -> http://127.0.0.1:5000

# Terminali 2 — versioni i RREGULLUAR
python3 app.py --secure --reset   # -> http://127.0.0.1:5001
```
Të dyja mund të punojnë njëkohësisht, që e njëjta kërkesë të krahasohet në Repeater para/pas rregullimit.

## 4. Hap Burp Suite
`Applications → 03 - Web Application Analysis → burpsuite`, ose në terminal: `burpsuite`.
Zgjidh **Temporary project → Use Burp defaults**.

## 5. Konfigurimi në Burp
- **Target → Scope → Add**: `http://127.0.0.1:5000` dhe `http://localhost:5001`
- **Proxy → Intercept is off**, pastaj **Proxy → Open browser** (shfletuesi i brendshëm i Burp-it).
- Hyr me `arta / Arta!2026` dhe në një dritare tjetër me `besa / Besa!2026`.

## 6. Bëj testet
Ndiq skedarin **GUIDE_BURP.md** — test për test të tregon çfarë të dërgosh në
Repeater/Decoder/Comparer, çfarë të ndryshosh dhe çfarë screenshot-i të marrësh për çdo vend
`[VENDOSNI SCREENSHOT...]` në raport.

## Shënime të vogla për Kali
- Nëse trafiku për `127.0.0.1` nuk shfaqet në **Proxy → HTTP history**, provo `http://localhost:5000`
  ose sigurohu që te **Proxy → Options** filtri lejon kërkesat brenda scope-it.
- Testet T16 (Sequencer) dhe N2 (Intruder) bëhen **vetëm lokalisht** te 127.0.0.1 — kjo është në rregull
  sepse është aplikacioni ynë.
- Ruaj historikun si provë: **Proxy → HTTP history → Save items**.

## Llogaritë testuese
| Përdoruesi | Fjalëkalimi | Roli |
|------------|-------------|------|
| admin | `Admin!2026` | admin |
| arta  | `Arta!2026`  | customer |
| besa  | `Besa!2026`  | customer |

Porosia **#1001** i takon `besa` — përdoret si objekt për testin IDOR (T1).
