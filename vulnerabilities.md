# Lista e cenueshmërive të lëna me qëllim (Opsioni A)

Sipas kërkesës për Opsionin A, para testimit shënojmë cenueshmëritë që i kemi lënë
qëllimisht në kodin e gjeneruar. Secila demonstrohet me Burp Suite dhe ka rreshtin e
vet në tabelën e testeve të raportit. Secila ka një çelës rregullimi në kod (`if SECURE:`),
kështu që e njëjta kërkesë mund të dërgohet në Repeater **para** dhe **pas** rregullimit.

Startimi: `python app.py` (cenueshëm, :5000) dhe `python app.py --secure` (rregulluar, :5001).

| ID  | Kategoria | OWASP Top 10 (2021) | Cenueshmëria e lënë me qëllim | Shënuesi në kod |
|-----|-----------|---------------------|-------------------------------|-----------------|
| T1  | Autorizim (IDOR) | A01 Broken Access Control | `/orders/<id>` nuk kontrollon pronësinë; llogaria A hap porosinë e llogarisë B | V1 |
| T2  | Autorizim / Session | A01 | Roli lexohet nga cookie-ja `ui` (Base64 JSON) që e kontrollon klienti | V2 |
| T3  | Autorizim | A01 | `/admin/product/update` kërkon vetëm të jesh i kyçur, jo rol admin | V2b |
| T4  | API (Mass assignment) | A08 Software and Data Integrity / A01 | `POST /api/profile` pranon çdo kolonë, edhe `role` dhe `store_credit` | V3 |
| T5  | Business logic | A04 Insecure Design | Çmimi merret nga fusha e fshehur e formës, jo nga DB | V4 |
| T6  | Business logic | A04 | Sasia nuk validohet; pranohen vlera negative/zero | V5 |
| T7  | Business logic | A04 | I njëjti kupon aplikohet shumë herë (pa kontroll njëpërdorimësh) | V6 |
| T8  | Input validation | A03 Injection (XSS) | Inputi i kërkimit reflektohet pa escape (XSS e reflektuar) | V7 |
| T9  | Input validation | A03 Injection (SQLi) | Kërkimi ndërton SQL me bashkim stringjesh (SQL injection) | V8 |
| T10 | Input validation | A04 / A05 | Avatar: kontrollohet vetëm `Content-Type`; pranohet `.html`/`.svg` | V9 |
| T11 | Session | A05 Security Misconfiguration | Cookie `SID` pa `HttpOnly`, `Secure`, `SameSite` | V10 |
| T12 | Session | A07 Identification & Auth Failures | ID-ja e sesionit nuk ndryshon pas hyrjes (session fixation) | V11 |
| T13 | Session | A07 | Cookie i vjetër pranohet pas daljes (logout s'e prish sesionin në server) | V12 |
| T14 | Configuration | A05 | Mungojnë header-at e sigurisë; gabimet nxjerrin stack trace + versione | V13 |
| T15 | Configuration | A05 | CORS reflekton çdo `Origin` dhe lejon kredencialet | V14 |
| T16 | Session / API | A07 | Token-i i rivendosjes së fjalëkalimit është i parashikueshëm (kohë+numërues) dhe rrjedh në HTML | V15 |

Kategoritë e mbuluara (≥3 të kërkuara): **Autorizim, Session, Business logic, Input validation,
Configuration, API** — të gjashtë kategoritë e tabelës së projektit.

## Gjetje jashtë listës fillestare (të zbuluara gjatë testimit)

Këto nuk ishin planifikuar; i raportojmë veçmas, i rregulluam dhe i ritestuam.

| ID | Problem | OWASP | Shënuesi |
|----|---------|-------|----------|
| N1 | Mungesë e mbrojtjes CSRF në formularët me gjendje (p.sh. `/cart/add`, `/cart/coupon`) | A01 | rregullim në `before_request` |
| N2 | Pa kufizim të tentativave të dështuara të hyrjes (mundëson brute-force) | A07 | rregullim në `/login` |
| N3 | Enumerim i përdoruesve përmes ndryshimit të kohës së përgjigjes në hyrje | A07 | `DUMMY_HASH` në `/login` |
