# Udhëzues për grupin: si t'i kapni screenshot-et në Burp Suite

Raporti është gati, por kërkesa thotë që **çdo test duhet të ketë screenshot nga moduli**
(Repeater, Intruder, Comparer, Decoder, Sequencer). Këtu është rruga më e shpejtë që t'i
nxirrni ato screenshot-e dhe t'i fusni te vendet `[VENDOSNI SCREENSHOT ...]` në Word.

## 0. Përgatitja (një herë)
1. Startoni të dy versionet: `python app.py --reset` dhe `python app.py --secure --reset`.
2. Burp → **Target > Scope > Add**: `http://127.0.0.1:5000` dhe `http://127.0.0.1:5001`.
3. Proxy > Intercept **off**; përdorni Burp's embedded browser (Proxy > Open browser).
4. Hyni me `arta` (dhe në një dritare tjetër me `besa`) te `http://127.0.0.1:5000`.

> Rregull i përgjithshëm: kapeni kërkesën në **HTTP history**, klik-djathtas → **Send to Repeater**,
> bëni ndryshimin, **Send**, dhe fotografoni *kërkesën majtas + përgjigjen djathtas*, me
> parametrin e ndryshuar të theksuar (selektojeni me maus para se të bëni screenshot).

> **Dy versionet në të njëjtin browser:** hapeni versionin e cenueshëm te `http://127.0.0.1:5000` dhe atë
> të rregulluar te `http://localhost:5001`. Nëse përdorni 127.0.0.1 për të dyja, cookie-t përzihen dhe dilni
> nga njëri version kur hyni te tjetri. Shtoni në scope edhe `http://localhost:5001`.

## Test për test

**T1 — IDOR (Repeater).** Si `arta`, hapni `/orders/...`, dërgojeni në Repeater, ndryshoni
`GET /orders/1002` → `GET /orders/1001`. Screenshot: përgjigjja 200 me emrin/adresën e `besa`.
Krahasoni në Comparer përgjigjet e dy llogarive (kërkohet për testin e autorizimit).

**T2 — Roli nga cookie (Decoder → Repeater).** Hapni `/admin` si `arta` → 403. Merrni cookie-n
`ui`, Decoder → **Decode as Base64**, ndryshoni `"role":"customer"` → `"admin"`, **Encode as Base64**,
ngjiteni në Repeater te header-i `Cookie: ui=...`, Send. Screenshot: Decoder + përgjigjja 200 e `/admin`.

**T3 — Veprim admin nga customer (Repeater).** Si `arta`, `POST /admin/product/update`
`product_id=2&price=0.01&stock=80`. Screenshot: statusi 200 / `{"status":"ok"}` dhe çmimi i ndryshuar.

**T4 — Mass assignment (Repeater).** `POST /api/profile` me trup JSON
`{"full_name":"Arta","role":"admin","store_credit":500}`; pastaj `GET /api/me`. Screenshot: të dyja.

**T5 — Çmimi (Repeater).** `POST /cart/add`, ndryshoni `price=749.0` → `price=1.00`. Screenshot: shporta me totalin 1.00 €.

**T6 — Sasia negative (Repeater).** `POST /cart/add` me `qty=-3`. Screenshot: shporta me total negativ.

**T7 — Kuponi dy herë (Repeater).** `POST /cart/coupon code=WELCOME10`, Send 3 herë. Screenshot: zbritja që rritet.

**T8 — XSS e reflektuar (Repeater/shfletues).** `GET /search?q=test123<b>bold</b>`. Screenshot: `bold` del i trashë (HTML u ekzekutua).

**T9 — SQL injection (Repeater).** `GET /search?q='` → 500; pastaj `' OR 1=1-- ` (del edhe produkti i fshehur);
pastaj `' UNION SELECT id,username,role,substr(password_hash,1,20) FROM users-- `. Screenshot: hash-et e përdoruesve në tabelë.

**T10 — Upload (Repeater).** Ngarkoni `avatar.html` me `Content-Type: image/png`. Pastaj `GET /uploads/avatar.html`.
Screenshot: skedari HTML shërbehet me `Content-Type: text/html`.

**T11 — Atributet e cookie-t (Proxy).** `GET /login`. Screenshot: header-i `Set-Cookie: SID=...` pa HttpOnly/Secure/SameSite.

**T12 — Session fixation (Repeater/Proxy).** Shënoni `SID` para hyrjes; bëni `POST /login`; shikoni `Set-Cookie` pas hyrjes.
Screenshot: i njëjti `SID` para dhe pas (te :5000), ndryshon (te :5001).

**T13 — Cookie i vjetër pas logout (Repeater).** Ruani `SID`, bëni `GET /logout`, pastaj `GET /profile` me `SID` e vjetër.
Screenshot: 200 ende i kyçur (te :5000).

**T14 — Header-at & gabimet (Proxy/Repeater).** `GET /` → mungojnë header-at e sigurisë dhe `Server` tregon version.
`GET /product?id=abc` → 500 me stack trace. Screenshot: të dyja.

**T15 — CORS (Repeater).** `GET /api/me` me header `Origin: https://evil.example`.
Screenshot: `Access-Control-Allow-Origin: https://evil.example` + `...Credentials: true`.

**T16 — Token i resetimit (Repeater + Sequencer opsionale).** `POST /forgot username=arta` disa herë;
shikoni komentin HTML `<!-- debug: reset_token=... -->`. Screenshot: token-at e njëpasnjëshëm (rriten me 1).

**N1 — CSRF (Repeater).** `POST /cart/add` pa fushën `csrf` dhe me `Origin: https://evil.example` → 302 te :5000, 403 te :5001.

**N2 — Pa rate limit (Intruder, VETËM lokalisht).** `POST /login` me `username=admin`, pozicioni te `password`,
payload nga një listë e vogël. Te :5000 asnjë bllokim; te :5001 pas 5 tentativave → 429.

**N3 — Enumerim me kohë (Repeater).** Krahasoni kohën e `POST /login` për `besa` (ekziston) vs `nukekziston`.
Te :5000 përgjigjja për përdorues inekzistent është dukshëm më e shpejtë.

## Pas hyrjes së rregullimit
Për çdo rresht, hyni te `http://localhost:5001`, kapeni kërkesën atje dhe bëni të njëjtin ndryshim (SID dhe
csrf janë të ndryshme në secilin version, prandaj mos e kopjoni kërkesën e :5000). Kapni screenshot-in
"pas rregullimit" (403/404/escaped/429 etj.).

> Mos harroni: në shtojcën raw maskoni token-at dhe të dhënat personale (template e ka gati).
> Ruani historikun: Proxy > HTTP history > **Save items** (provë që qëndruat brenda rregullave).
