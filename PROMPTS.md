# Promptat e përdorura për gjenerimin e aplikacionit me AI agent

Opsioni A kërkon që kodi dhe promptat të ruhen në repository. Aplikacioni u ndërtua me
një AI agent (Claude). Më poshtë janë promptat kryesore, sipas rendit të punës.

### Prompt 1 — Skeleti
> Ndërto një aplikacion ueb të vogël "FIEK Shop" me Flask dhe SQLite, që punon vetëm
> lokalisht (127.0.0.1). Duhet të ketë: hyrje/dalje, dy role (customer dhe admin), bazë
> të dhënash me përdorues, produkte, shportë, kuponë dhe porosi, dhe një rrjedhë biznesi
> blerjeje (shto në shportë → apliko kupon → checkout → shiko porosinë). Vendos tri
> llogari testuese: një admin dhe dy customer. Mos përdor pagesa reale — "para në dorëzim".

### Prompt 2 — Cenueshmëritë e qëllimshme
> Në të njëjtin aplikacion, lër me qëllim të paktën 10 cenueshmëri nga të paktën tri
> kategori: Autorizim (IDOR te /orders/<id> dhe një veprim admin që e thërret një customer),
> Session (cookie pa HttpOnly/Secure/SameSite, session fixation, cookie i vjetër pranohet
> pas logout), Business logic (çmim nga fusha e fshehur, sasi negative, kupon dy herë),
> Input validation (XSS e reflektuar, SQL injection te kërkimi, upload i gabuar i tipit),
> Configuration (pa header-at e sigurisë, stack trace në gabime, CORS i hapur) dhe
> API (mass assignment te /api/profile me fushën role). Shëno secilën në kod me një koment VN.

### Prompt 3 — Çelësi i rregullimit
> Shto një flamur `SECURE`: `python app.py` nis versionin e cenueshëm në portën 5000 dhe
> `python app.py --secure` versionin e rregulluar në portën 5001. Për çdo cenueshmëri, vendos
> rregullimin brenda `if SECURE:` pranë vetë cenueshmërisë, që e njëjta kërkesë të dërgohet
> në Repeater para dhe pas rregullimit, pa ndryshuar logjikën tjetër.

### Prompt 4 — Të dhënat fillestare
> Mbush bazën me 7 produkte (një i fshehur "staff only"), dy kuponë (WELCOME10, FIEK5),
> dhe një porosi ekzistuese #1001 që i takon përdoruesit `besa`, që të testohet IDOR nga
> llogaria `arta`. Nis numëratorin e porosive nga 1001.

### Prompt 5 — Dokumentimi
> Krijo PROMPTS.md, VULNERABILITIES.md (lista e cenueshmërive me kategori dhe OWASP),
> README.md me udhëzime startimi, dhe një listë kredencialesh testuese.

### Prompt 6 — Plotësimet
> Shto regjistrimin e përdoruesve (çdo llogari e re është customer), një porosi #1002 për `arta`,
> ilustrime për produktet, dhe kontrollo versionin e rregulluar për gabime të mbetura (stoku, ridrejtimi
> pas hyrjes, validimi i çmimit në panelin admin).

> Shënim: kodi i prodhuar u rishikua dhe u testua manualisht nga grupi me Burp Suite;
> çdo cenueshmëri u konfirmua ose u hodh poshtë përmes testimit praktik (shih raportin).
