# FIEK_Shop_Burpe_Suite
Projekt akademik për testimin e sigurisë së aplikacionit FIEK Shop me Burp Suite.

FIEK Shop — aplikacion testues për Projektin 2 (Burp Suite)

Aplikacion ueb i vogël (Flask + SQLite) i ndërtuar me AI agent për **Opsionin A** të
projektit: një target me cenueshmëri të lëna me qëllim, që testohen me Burp Suite.

> ⚠️ Përdoret vetëm **lokalisht**, në laborator. Mos e vendos në internet.

## Startimi

```bash
python3 -m pip install flask
python3 app.py --reset            # versioni I CENUESHËM  -> http://127.0.0.1:5000
python3 app.py --secure --reset   # versioni I RREGULLUAR -> http://127.0.0.1:5001
```

Të dy versionet mund të punojnë njëkohësisht (porta 5000 dhe 5001), që e njëjta kërkesë
të krahasohet në Repeater para/pas rregullimit. `--reset` rikrijon bazën me të dhënat fillestare.

## Llogaritë testuese

| Përdoruesi | Fjalëkalimi | Roli |
|------------|-------------|------|
| admin | `Admin!2026` | admin |
| arta  | `Arta!2026`  | customer |
| besa  | `Besa!2026`  | customer |

Testi i autorizimit kryhet me dy llogaritë `arta` dhe `besa`. Porosia **#1001** i takon `besa`.

## Rrjedha e biznesit (flow-i i testuar)

Hyrje → shfleto produkte → shto në shportë → apliko kupon → checkout → shiko porosinë `/orders/<id>`.
Sjellja normale: një përdorues sheh/menaxhon vetëm shportën dhe porositë e veta; çmimi dhe zbritja
llogariten në server; vetëm admini hap panelin `/admin`.

## Skedarët

- `app.py` — aplikacioni (të dy versionet, çelës `SECURE`)
- `VULNERABILITIES.md` — lista e cenueshmërive (ID, kategori, OWASP, shënuesi në kod)
- `PROMPTS.md` — promptat e përdorura me AI agentin
- `tests/run_tests.py` — riprodhim i testeve (si Repeater) për të dy versionet
- `tests/output/` — kërkesat/përgjigjet raw të ruajtura për shtojcën e raportit
- `GUIDE_BURP.md` — udhëzues hap-pas-hapi si të kapen screenshot-et në Burp Suite

## Konfigurimi i Burp (Target > Scope)

Shto në scope: `http://127.0.0.1:5000` dhe `http://localhost:5001`. Konfiguro proxy-n
e shfletuesit te `127.0.0.1:8080` (ose Burp's embedded browser).

## Figurat e produkteve

Figurat te `static/img` janë ilustrime të krijuara me AI.

