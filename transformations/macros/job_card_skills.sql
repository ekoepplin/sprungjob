{# What a Job card shows from the Job text (#73): the rules of model job_card_skills.

   Two drawers: `voraussetzung` (one has it or not: licence, language, certificate) and `koennen`
   (what the work asks for). Things every Job expects (reliable, flexible, careful) have no rule on
   purpose (owner, 2027-01-01): they do not help anyone to choose.

   Patterns are RE2 on both engines: no lookaround. They run on one clause of a text folded by
   fold_text(): lower case, umlauts as ae/oe/ue, sharp s as ss. So write patterns folded too; \b and
   \w are ASCII in RE2 and only work because of the folding.
   exclude: removed from the clause before `pattern` is tried.
   title: a second pattern for the Job title only, for occupation names ("Friseur", "Maurer").
   family / family_rank: of several hits in one family only the highest rank stays ("CE" over "B"),
   unless the higher one is only nice to have and the lower one is required.
   The order of the list is the order on the card. After a change: bump rules_version and run
   the workflow with full_refresh, otherwise only new texts get the new rules. #}
{% macro job_card_skill_rules() %}
{{ return([
  {'drawer': 'voraussetzung', 'label': 'Führerschein CE',
   'pattern': '(fuehrerschein|fahrerlaubnis|\\bfs\\b)[^.;]{0,25}\\b(ce|c ?/ ?c?e)\\b|sattelzug', 'family': 'fuehrerschein', 'family_rank': 4},
  {'drawer': 'voraussetzung', 'label': 'Führerschein C',
   'pattern': '(fuehrerschein|fahrerlaubnis)(klasse|\\s|der|kl\\b|\\(|:)*\\bc\\b|lkw.?fuehrerschein', 'family': 'fuehrerschein', 'family_rank': 3},
  {'drawer': 'voraussetzung', 'label': 'Führerschein C1',
   'pattern': '(fuehrerschein|fahrerlaubnis)[^.;]{0,20}\\bc1e?\\b|\\b7[.,]5.?t\\b', 'family': 'fuehrerschein', 'family_rank': 2},
  {'drawer': 'voraussetzung', 'label': 'Führerschein B',
   'pattern': '(fuehrerschein|fahrerlaubnis)(klassen?|\\s|der|kl\\b|\\(|:|")*\\bbe?\\b|pkw.?(fuehrerschein|fahrerlaubnis)|(fuehrerschein|fahrerlaubnis)[^.;]{0,12}\\b(pkw|kl(asse)? ?b)\\b', 'family': 'fuehrerschein', 'family_rank': 1},
  {'drawer': 'voraussetzung', 'label': 'Führerschein',
   'pattern': 'fuehrerschein|fahrerlaubnis',
   'exclude': '(fuehrerschein|fahrerlaubnis) ?(fuer )?(gabel)?stapler', 'family': 'fuehrerschein', 'family_rank': 0},
  {'drawer': 'voraussetzung', 'label': 'Staplerschein',
   'pattern': 'stapler.?(schein|fuehrerschein)|flurfoerderschein|(fuehrerschein|schein|berechtigung) fuer (gabel)?stapler'},
  {'drawer': 'voraussetzung', 'label': 'Deutsch',
   'pattern': 'deutsch.?(grund)?kenntnis|deutsch\\b|deutschen? sprache|sprachniveau|\\b[abc][12]\\b.{0,10}niveau',
   'exclude': 'deutsch\\w* ?(land|bahn|post|telekom)\\w*'},
  {'drawer': 'voraussetzung', 'label': 'Englisch',
   'pattern': 'englisch'},
  {'drawer': 'voraussetzung', 'label': 'Fahrerkarte',
   'pattern': 'fahrerkarte|schluesselzahl 95|modul 95|ziffer 95'},
  {'drawer': 'voraussetzung', 'label': 'Personenbeförderungsschein',
   'pattern': '\\bp-?schein|personenbefoerderungsschein|fahrgastbefoerderung|(fuehrerschein|fahrerlaubnis)[^.;]{0,25}\\bde?\\b'},
  {'drawer': 'voraussetzung', 'label': 'Sachkunde § 34a',
   'pattern': '\\b34 ?a\\b'},
  {'drawer': 'voraussetzung', 'label': 'Gesundheitszeugnis',
   'pattern': 'gesundheitszeugnis|infektionsschutzbelehrung|belehrung[^.;]{0,30}infektionsschutz'},
  {'drawer': 'voraussetzung', 'label': 'Führungszeugnis',
   'pattern': 'fuehrungszeugnis'},
  {'drawer': 'voraussetzung', 'label': 'Schweißerschein',
   'pattern': 'schweiss(er)?.?(schein|pass|pruefung|zeugnis)'},
  {'drawer': 'voraussetzung', 'label': 'Eigenes Auto',
   'pattern': 'eigene[rsmn]? (pkw|auto|fahrzeug)'},
  {'drawer': 'koennen', 'label': 'Kunden beraten',
   'pattern': '(kunden|verkaufs|fach|produkt)beratung|beratung (und \\w+ )?(unserer|von|der|des|fuer)\\s*(\\w+ )?kund|kund\\w*[^.;]{0,90}\\bberat(en|ung|e|est|et)\\b|\\bberat(en|e|est|et|ung)\\b[^.;]{0,40}kund',
   'title': 'berater(/|\\b|in\\b)'},
  {'drawer': 'koennen', 'label': 'Verkaufen',
   'pattern': '\\bverkauf(en|st)?\\b|verkaufsgespraech|verkaufstaetig|verkaufserfahrung',
   'exclude': 'verkauf (gmbh|ag)\\b',
   'title': 'verkaeufer|verkaufs|\\bverkauf\\b|vertrieb|\\bsales\\b'},
  {'drawer': 'koennen', 'label': 'Kassieren',
   'pattern': 'kassier(en|st|ung|taetig|vorg)|kassen(taetig|bedien|fuehr|abrech|system|arbeit|vorg|dienst|abschl)|\\b(an|der) kasse\\b|kassentaetigkeit',
   'title': 'kassier'},
  {'drawer': 'koennen', 'label': 'Waren einräumen',
   'pattern': 'warenverraeum|waren?.{0,3}praesentation|regal\\w* (auf|ein|be)|auffuell|regalpflege|waren? (ver|ein)raeum|warenpflege|sortimentspflege|verraeum|sortiment[^.;]{0,20}\\bpfleg|\\bpfleg\\w*[^.;]{0,20}sortiment|befuell\\w*[^.;]{0,30}regal|regale? (be|ein|auf)|nachfuellen|bestueck\\w*[^.;]{0,20}regal'},
  {'drawer': 'koennen', 'label': 'Kommissionieren',
   'pattern': 'kommissionier',
   'exclude': 'kommissioniererin\\w*|kommissionierer\\b',
   'title': 'kommissionier'},
  {'drawer': 'koennen', 'label': 'Waren annehmen',
   'pattern': 'warenannahme|wareneingang|annahme (von|der) waren?'},
  {'drawer': 'koennen', 'label': 'Be- und entladen',
   'pattern': '\\b(ent|be|ver)lad(en|ung|e|est)\\b|be- und ent'},
  {'drawer': 'koennen', 'label': 'Verpacken',
   'pattern': 'verpack(en|ung(s|en)?|st|e)\\b|versandfertig'},
  {'drawer': 'koennen', 'label': 'Stapler fahren',
   'pattern': '(bedien|fahr|fuehr|steuer|umgang)[^.;]{0,35}(stapler|flurfoerder)|stapler ?fahr(en|praxis|erfahrung)',
   'title': 'stapler'},
  {'drawer': 'koennen', 'label': 'Ausliefern',
   'pattern': 'auslieferung|ausliefern|zustell(ung|en|er)|\\bbelieferst|\\blieferst|belieferung|kurier',
   'exclude': '\\b\\w+zustellen\\b',
   'title': 'auslieferung|zusteller|kurier|lieferfahrer|paketbot'},
  {'drawer': 'koennen', 'label': 'Lkw fahren',
   'pattern': '(fuehren|fahren|lenken)[^.;]{0,25}(lkw|sattelz|lastkraft)',
   'title': '(lkw|berufskraft|kraft|sattel\\w*|kipper|fern)[- ]?fahrer'},
  {'drawer': 'koennen', 'label': 'Menschen fahren',
   'pattern': 'personenbefoerder|fahrgaest|personentransport|(schueler|kranken|dialyse|taxi|bus)(befoerder|fahr)\\w*',
   'exclude': 'fahrgastinformation|busfahrkarte|bahn- und busfahr',
   'title': 'busfahrer|taxi|fahrer[^.;]{0,25}(schueler|personen|dialyse|kranken)|fahrdienst'},
  {'drawer': 'koennen', 'label': 'Bagger und Radlader fahren',
   'pattern': '\\bbagger|radlader|\\bbaumaschinen? (bedien|fahr|fuehr)|(bedien|fahr|fuehr|steuer)\\w*[^.;]{0,25}baumaschinen',
   'title': 'bagger|baumaschinenfuehr|radlader'},
  {'drawer': 'koennen', 'label': 'Reinigen',
   'pattern': 'reinigungs(arbeit|taetig|aufgab|kraeft|erfahr)|(aussen|fahrzeug|unterhalts|gebaeude)reinigung|fahrzeugaufbereit|glasreinigung|grundreinigung|\\breinig(en|ung|st|e)\\b',
   'exclude': 'reinigung von kleinteil\\w*',
   'title': 'reinigung|fahrzeugaufbereit|raumpfleg|putz(kraft|hilfe)|housekeep|zimmermaedchen|roomboy|zimmerfrau'},
  {'drawer': 'koennen', 'label': 'Wäsche machen',
   'pattern': 'waeschepflege|waescherei|waesche (waschen|sortier)|buegeln'},
  {'drawer': 'koennen', 'label': 'Menschen pflegen',
   'pattern': '(grund|behandlungs|koerper|alten|kranken|intensiv)pflege\\b|pflegerisch|pflege und betreuung|betreuung und pflege|pflegedokumentation|pflege (von|der|unserer) (\\w+ )?(menschen|patient|bewohn|senior|klient)|pflegemassnahm|pflegebeduerftig',
   'title': 'pflege(fach|hilfs|helf|kraft|assist)|altenpfleg|krankenpfleg|krankenschwester'},
  {'drawer': 'koennen', 'label': 'Menschen betreuen',
   'pattern': '(betreu|begleit|unterstuetz)\\w*[^.;]{0,60}(bewohner|senior|klient|menschen mit|patient|pflegebeduerf|aeltere|hilfebeduerf)|alltagsbegleit',
   'title': 'betreuungskraft|alltagsbegleit|betreuungsassist|heilerzieh'},
  {'drawer': 'koennen', 'label': 'Patienten empfangen',
   'pattern': 'patienten(annahme|empfang|aufnahme|anmeldung|betreu|verwalt)|praxis(organi|ablauf|verwalt)|empfang[^.;]{0,25}patient',
   'title': 'medizinische\\w* fachangestellt|\\bmfa\\b|arzthelf|\\bzfa\\b'},
  {'drawer': 'koennen', 'label': 'Bei Behandlungen helfen',
   'pattern': 'stuhlassist|behandlungsassist|assist\\w*[^.;]{0,30}(behandlung|operation|untersuchung|eingriff)|blut(entnahme|abnahme)|verband(s)?wechsel|wundversorg',
   'title': '\\bzfa\\b|zahnmedizinische\\w* fachangestellt|zahnarzthelf'},
  {'drawer': 'koennen', 'label': 'Mit Arzneimitteln arbeiten',
   'pattern': 'arzneimittel|medikament\\w*[^.;]{0,25}(gabe|abgabe|stellen|ausgabe)|rezepturherstell|richten von medikament',
   'title': '\\bpta\\b|pharmazeut|apothek'},
  {'drawer': 'koennen', 'label': 'Haare schneiden',
   'pattern': 'haarschnitt|haare (schneid|faerb)|haarfarb|faerbetechnik|straehnen',
   'title': 'friseu?r|barber'},
  {'drawer': 'koennen', 'label': 'Kinder betreuen',
   'pattern': '(betreu|begleit|foerder|erzieh|arbeit|umgang)\\w*[^.;]{0,40}(kinder|jugendlich|schueler)|paedagogisch|\\b(aktionen|kurse|angebote) fuer kinder|kinder moegen',
   'exclude': 'kinderbetreu\\w*',
   'title': 'erzieher|schulbegleit|schulassist|integrationshelf|kinderpfleg|paedagog'},
  {'drawer': 'koennen', 'label': 'Unterrichten',
   'pattern': 'unterrichten|unterrichts(vorb|gestalt|durch)|nachhilfe|(durchfuehr|leit)\\w*[^.;]{0,25}(unterricht|schulung|kurs(e|en)\\b)',
   'title': 'dozent|lehrkraft|lehrer|nachhilfe|trainer'},
  {'drawer': 'koennen', 'label': 'Essen zubereiten',
   'pattern': 'zubereit|\\bkochen\\b|kuechenarbeit|kuechentaetig|vorbereitung von speisen',
   'exclude': 'kaffeezubereit\\w*|zubereit\\w*[^.;]{0,40}(kaffee|cocktail|heissgetr|drinks)\\w*',
   'title': '\\bkoch\\b|koech|chef de partie|sous ?chef|kuechen(hilfe|kraft|helfer|mitarb)|beikoch'},
  {'drawer': 'koennen', 'label': 'Geschirr spülen',
   'pattern': 'spuel(kueche|arbeit|taetig|dienst|maschine)|geschirr',
   'title': 'spuel'},
  {'drawer': 'koennen', 'label': 'Getränke zubereiten',
   'pattern': '(cocktail|getraenke|kaffee\\w*)[^.;]{0,25}(zubereit|mix|ausschank|herstell)|(zubereit|mix|ausschank|herstell)\\w*[^.;]{0,25}(cocktail|getraenk|kaffee)|barista|kaffeespezialit',
   'title': 'barkeeper|bartender|barista|barmitarb'},
  {'drawer': 'koennen', 'label': 'Gäste bedienen',
   'pattern': 'servier|(bedien|bewirt|betreu|empfang)\\w*[^.;]{0,25}gaeste|gaeste\\w*[^.;]{0,25}(bedien|bewirt|empfang|betreu)',
   'title': 'kellner|servicekraft|restaurantfach|service ?(mitarbeiter)?[^.;]{0,15}(gastro|restaurant)|bedienung'},
  {'drawer': 'koennen', 'label': 'Backen',
   'pattern': '\\bbacken\\b|backofen|aufbacken|abbacken|teig(e|en|ling|herst)?\\b|herstellung von (back|brot|feinen)',
   'title': 'baecker(/|\\b|in\\b)|konditor'},
  {'drawer': 'koennen', 'label': 'Fleisch verarbeiten',
   'pattern': '(zerleg|verarbeit|herstell|portionier|schneid|veredel|bearbeit)\\w*[^.;]{0,40}(fleisch|wurst)|(fleisch|wurst)\\w*[^.;]{0,30}(zerleg|verarbeit|herstell|portionier)',
   'title': 'fleischer(/|\\b|in\\b)|metzger(/|\\b|in\\b)'},
  {'drawer': 'koennen', 'label': 'Maschinen bedienen',
   'pattern': '(bedien|steuer|fuehr|ueberwach)\\w*[^.;]{0,50}(maschine|anlage)|(maschine|anlage)n?\\w*[^.;]{0,20}(bedien|ueberwach|steuer)\\w*',
   'title': '(maschinen|anlagen)(bedien|fuehrer)'},
  {'drawer': 'koennen', 'label': 'Maschinen einrichten',
   'pattern': '\\b(um)?ruesten\\b|umruest|\\b(einricht|einstell)\\w*[^.;]{0,40}(maschine|anlage)'},
  {'drawer': 'koennen', 'label': 'CNC',
   'pattern': '\\bcnc\\b',
   'title': '\\bcnc\\b'},
  {'drawer': 'koennen', 'label': 'Drehen und Fräsen',
   'pattern': '\\bfraesen\\b|\\bdrehen\\b|zerspan(ung|en)\\b', 'family': 'metall', 'family_rank': 2},
  {'drawer': 'koennen', 'label': 'Schweißen',
   'pattern': 'schweiss(en|kenntnis|verfahren|arbeit|erfahr|technik|t\\b)|\\b(wig|mig|mag)\\b',
   'exclude': '\\b(ver|ein|zu)schweiss\\w*',
   'title': 'schweisser'},
  {'drawer': 'koennen', 'label': 'Metall bearbeiten',
   'pattern': 'metallbearbeitung|metallverarbeitung|\\b(entgraten|schleifen|bohren|saegen)\\b',
   'exclude': 'beton\\w*[^.;]{0,15}(bohren|saegen)', 'family': 'metall', 'family_rank': 1},
  {'drawer': 'koennen', 'label': 'Montieren',
   'pattern': '\\b(de|vor|end)?montage(arbeit\\w*|taetigkeit\\w*)?\\b|montieren|zusammenbau',
   'title': 'monteur|montage'},
  {'drawer': 'koennen', 'label': 'Technische Zeichnungen lesen',
   'pattern': 'technische\\w* (zeichnung|unterlagen)|zeichnungen? lesen|lesen von[^.;]{0,30}zeichnung|nach zeichnung'},
  {'drawer': 'koennen', 'label': 'Warten und reparieren',
   'pattern': '\\bwartung|reparatur|reparier|instandhalt|instandsetz|\\bwarten\\b'},
  {'drawer': 'koennen', 'label': 'Störungen beheben',
   'pattern': 'stoerung|fehlersuche|fehlerdiagnose|fehleranalyse|fehlerbeheb',
   'exclude': 'stoerungsfrei\\w*'},
  {'drawer': 'koennen', 'label': 'Qualität prüfen',
   'pattern': 'qualitaets.?(kontroll|pruef|sicher)|sichtpruef|sichtkontroll|qualitaets- und|pruef(en|ung) von (erzeugnis|bauteil|produkt|teilen)'},
  {'drawer': 'koennen', 'label': 'Elektrik',
   'pattern': 'elektro(installation|technik\\b|arbeit|montage)|elektrische\\w* (anlage|install|system|komponent|betriebsm)|verdraht|schaltschr(a|ae)nk|elektrik\\b',
   'title': 'elektriker|elektroniker|elektrohelf'},
  {'drawer': 'koennen', 'label': 'Hydraulik und Pneumatik',
   'pattern': 'hydrauli|pneumati'},
  {'drawer': 'koennen', 'label': 'Heizung und Sanitär',
   'pattern': 'sanitaer-? ?(,|und|/|install|tech)|heizungs(anlage|bau|tech|install)|\\bshk\\b',
   'title': '\\bshk\\b|sanitaer|heizung|anlagenmechaniker'},
  {'drawer': 'koennen', 'label': 'Malern und Tapezieren',
   'pattern': 'tapezier|malerarbeit|lackier(en|arbeit|ung)\\b|anstrich',
   'title': '\\bmaler|lackierer'},
  {'drawer': 'koennen', 'label': 'Gartenpflege',
   'pattern': 'garten(pflege|arbeit|bau)|gruen(pflege|anlagen|flaechen)|\\brasen|\\bhecken|\\bmaehen\\b',
   'title': 'gaertner|garten|galabau|gruenpfleg|landschaftsbau'},
  {'drawer': 'koennen', 'label': 'Winterdienst',
   'pattern': 'winterdienst|schneeraeum'},
  {'drawer': 'koennen', 'label': 'Bauarbeiten',
   'pattern': 'pflaster(arbeit|n)|mauer(n|werk|arbeit)\\b|beton(ier|arbeit|ag)|trockenbau|verputz|erdarbeit|tiefbau\\b|schalung',
   'title': 'maurer|tiefbau|hochbau|trockenbau|\\bbauhelfer|strassenbau|betonbau|\\bbauarbeit|stuckateur|estrich'},
  {'drawer': 'koennen', 'label': 'Dächer decken',
   'pattern': 'dacheindeck|dachabdicht|dachdeck(erarbeit|en)',
   'title': 'dachdeck'},
  {'drawer': 'koennen', 'label': 'Fliesen legen',
   'pattern': 'fliesen ?(leg|arbeit|verleg)|(verleg|legen)\\w*[^.;]{0,25}fliesen',
   'title': 'fliesen'},
  {'drawer': 'koennen', 'label': 'Mit Holz arbeiten',
   'pattern': 'holz(bau|bearbeit|verarbeit|arbeit|konstrukt)|zimmererarbeit|moebelbau|dachstuhl',
   'title': 'zimmer(er|mann|ei)\\b|tischler|schreiner'},
  {'drawer': 'koennen', 'label': 'Gerüste bauen',
   'pattern': 'geruest(bau|en? auf|montage)|auf-? ?(und|&) ab-?bau\\w* von (\\w+ )?geruest',
   'title': 'geruestbau'},
  {'drawer': 'koennen', 'label': 'Müll entsorgen',
   'pattern': '(abfall|muell|wertstoff)(sammel|entsorg|sort|abfuhr|tonnen|behaelt)|(sortier|entsorg|sammel)\\w*[^.;]{0,25}(abfael|abfall|muell|wertstoff)',
   'title': 'muell|recycling|entsorgung|wertstoff'},
  {'drawer': 'koennen', 'label': 'Baustellen sichern',
   'pattern': 'sicherungsposten|gleisbau|\\b(ab)?sicher(n|ung|st|e)\\b[^.;]{0,25}(baustelle|gleis|arbeitsstelle|unfallstelle)|verkehrssicher|verkehrszeichen',
   'title': 'sicherungsposten|sicherungsaufsicht|verkehrssicher|gleis'},
  {'drawer': 'koennen', 'label': 'MS Office',
   'pattern': '\\b(ms|microsoft)[ -]?(office|excel|365)|\\b(excel|office)\\b|edv.?(grund)?kenntnis|edv\\b|pc.?(grund)?kenntnis',
   'exclude': 'office.?(management|manager)'},
  {'drawer': 'koennen', 'label': 'SAP',
   'pattern': '\\bsap\\b'},
  {'drawer': 'koennen', 'label': 'Buchhaltung',
   'pattern': 'buchhaltung|buchfuehrung|kontier',
   'title': 'buchhalt|steuerfach'},
  {'drawer': 'koennen', 'label': 'Rechnungen bearbeiten',
   'pattern': 'rechnungs(pruef|stell|bearb|erstell|wes|leg)|fakturier|\\babrechnung(en)? (erstell|mit)'},
  {'drawer': 'koennen', 'label': 'Büro organisieren',
   'pattern': 'buero(organi|taetig|arbeit)|korrespondenz|schriftverkehr|aktenfuehr|ablage\\b|administrative'},
  {'drawer': 'koennen', 'label': 'Termine planen',
   'pattern': 'termin(koordin|verein|plan|verwalt|ierung)|tourenplan|disposition|einsatzplanung|dienstplan(ung|erst)'},
  {'drawer': 'koennen', 'label': 'Telefonieren',
   'pattern': 'telefonier|telefonisch|telefonat|telefonzentrale|am telefon',
   'title': 'call ?center|telefon'},
  {'drawer': 'koennen', 'label': 'Kunden gewinnen',
   'pattern': 'kunden(gewinn|akqui)|neukunden|akquise|akquisition'},
  {'drawer': 'koennen', 'label': 'Menschen ansprechen',
   'pattern': 'promotion|infostand|passant|spenderwerb|von tuer zu tuer|haustuer',
   'exclude': 'ansprechpartner\\w*',
   'title': 'promot|dialog|fundrais'},
  {'drawer': 'koennen', 'label': 'Angebote schreiben',
   'pattern': 'angebots(erst|wes|kalk|bearb)|angebote (erstell|schreib|kalkul|ausarb)|erstell\\w* von angebot'},
  {'drawer': 'koennen', 'label': 'Programmieren',
   'pattern': 'programmier|softwareentwick|\\b(java|python|javascript|sql|php)\\b|\\bc#|\\bc\\+\\+'},
  {'drawer': 'koennen', 'label': 'IT-Support',
   'pattern': 'it.support|helpdesk|user.?support|(windows|active directory|server).{0,30}(administr|betreu|kennt)|netzwerktechnik'},
  {'drawer': 'koennen', 'label': 'Team leiten',
   'pattern': '(mitarbeiter|personal|team)fuehrung|fuehrung (von|der|eines|unseres) (mitarbeit|team)|fuehrungs(erfahrung|verantwortung|kompetenz)|\\b(anleit\\w*|fuehr(en|st|t)|leit(en|est|et))\\b[^.;]{0,25}(mitarbeiter|teams?\\b|azubi|auszubild)'},
  {'drawer': 'koennen', 'label': 'Projekte leiten',
   'pattern': 'projekt(leitung|management|steuer|koordin|verantw)|leitung von projekt'},
  {'drawer': 'koennen', 'label': 'Haushalt führen',
   'pattern': 'hauswirtschaft|haushaltsfuehr|im haushalt|haushaltsnah|haushaltshilfe',
   'title': 'haushaltshilfe|hauswirtschaft'},
  {'drawer': 'koennen', 'label': 'Objekte bewachen',
   'pattern': 'kontrollgaeng|kontrollgang|streifen(gang|dienst|gaeng)|objektschutz|zugangskontroll|zutrittskontroll|bewachung|einlasskontroll',
   'title': 'sicherheits(mitarb|kraft|dienst)|werkschutz|wachmann|pfoertner'},
  {'drawer': 'koennen', 'label': 'Handwerkliches Geschick',
   'pattern': 'handwerkliche\\w* (\\w+ )?(geschick|faehigkeit|begabung|talent|koennen|verstaendnis)|fingerfertig|handwerklich (geschickt|begabt|versiert)'},
  {'drawer': 'koennen', 'label': 'Technisches Verständnis',
   'pattern': 'technische\\w* (\\w+ )?(grund)?verstaendnis|technikaffin|technische\\w* interesse'}
]) }}
{% endmacro %}

{# CASE over the rule number, for one attribute of the rules. #}
{% macro job_card_rule_attr(n, attr, default) %}
case {{ n }}
{%- for r in job_card_skill_rules() %}{% if r.get(attr) is not none and r.get(attr) != '' %} when {{ loop.index0 }} then {% if r[attr] is string %}'{{ r[attr] }}'{% else %}{{ r[attr] }}{% endif %}{% endif %}{% endfor %}
 else {{ default }} end
{% endmacro %}

{# Section a heading line (folded) starts; first match wins, NULL = no known section. #}
{% macro job_text_section(line) %}
{%- set sections = [
  ['profile',
   'was uns ueberzeugt|was (du|sie) mitbring|das bring(st|en) (du|sie)'],
  ['task',
   'was du bei uns bewegst|aufgaben|taetigkeiten'],
  ['offer',
   'bieten|benefit|vorteile|angebot\\b|leistungen|gute gruende|warum (wir|zu uns|du|sie|bei)|freuen|das bekommst|bekommen sie|ueberzeugen wir|dein plus|ihr plus|extras|goodies|darauf k(oe|a)nn|perspektiven|gehalt|verguetung|verdienst'],
  ['contact',
   'kontakt|bewerb(ung|en|t)|bewirb|interesse|interessiert|datenschutz|ansprechpartner|hinweis|fragen\\b|haben wir|neugierig|jetzt|naechste schritte|impressum|auf (ihre|deine)'],
  ['profile',
   'profil|anforderung|qualifikation|mitbring|bringst|bringen|voraussetz|erwarten wir|wir erwarten|wuenschen|sollte(st|n)|sie haben|du hast|wir suchen|sie koennen|du kannst|ueberzeug|du bist|sie sind|pass(t|en) zu|zeichnet|kenntnisse|erfahrung|faehigkeiten|kompetenz|ausbildung|was (wir|du|sie) (brauch|uns)|staerken'],
  ['task',
   'aufgabe|taetigkeit|das machst|(dein|ihr) job|stellenbeschreibung|erwartet|einsatz|arbeitsbereich|(dein|ihr) alltag|verantwort|wirst du|werden sie|das tust|zustaendig|was (du|sie) (bei uns )?(tu|mach)|(ihre|deine) rolle|arbeitsinhalt'],
  ['company',
   'ueber uns|wer wir|das sind wir|wir sind|unternehmen|arbeitgeber|unser team|firma|kunde\\b|standort|arbeitszeit|arbeitsort|einstieg|rahmen|eckdaten|auf einen blick']
] -%}
case
{%- for s in sections %} when {{ re_match(line, s[1]) }} then '{{ s[0] }}'{% endfor %}
 end
{% endmacro %}

{# A line (folded) that offers something (the employer pays or teaches it) or is about applying. #}
{% macro job_text_ignored_line(line) %}
({{ re_match(line, 'anbieten|bieten wir|zuschuss|kostenlos|erwerb de|unterstuetzung (eine )?beim|arbeiten bei uns|altersvorsorge|weiterbildungsmoegl|vermittlung von betreu|koennen die kolleg|unterstuetzt dich|nach terminverein|rabatt|kostenfrei|bezahl|uebernehmen wir|moeglichkeit,? (den|einen)|wir (bilden|zahlen|finanzier)') }}
 or {{ re_match(line, 'bewerbung|bewirb|bewerben|erreichbar|ansprechpartner|fuer (fragen|rueckfragen)|melden? (dich|sie)|\\d{3,}[ /-]+\\d{3,}|\\(m/w/d\\).{0,40}(gesucht|suchen)') }})
{% endmacro %}

{# A clause (folded) that calls something nice to have. #}
{% macro job_text_is_plus(clause) %}
{{ re_match(clause, 'von (\\w+ )?vorteil|vorteilhaft|gerne? gesehen|erwuenscht|willkommen|idealerweise|wuenschenswert|optional|optimalerweise|keine? (muss|voraussetz|beding|notwend)|im idealfall|bestenfalls|gerne (auch )?mit|nicht (zwingend|erforderlich|notwendig)|waere|(ein|dein|ihr) plus|im besten fall|bonus') }}
{% endmacro %}

{# One clause per line: break at sentence ends; addresses and "ohne Erfahrung" are dropped. #}
{% macro job_text_clause_breaks(line) %}
{{ re_replace(
     re_replace(re_replace(re_replace(line, ', (gute|gutes|erste|idealerweise|optional|gerne?|weitere|im idealfall|bestenfalls|am besten|englisch\\w*|wuenschenswert) ', '\\n\\1 '), '\\S+@\\S+|(https?://|www\\.)\\S+', ' '), '\\bkl\\.', 'klasse'),
     '[.;]+(\\s|$)|\\b(ohne|kein|keine|keinen) (\\w+ ){0,2}\\w*(erfahrung|kenntnis|ausbildung|schein)\\w*', '\\n'
) }}
{% endmacro %}

{# Lower case, umlauts as two letters, Markdown stars and backslashes dropped. #}
{% macro fold_text(expr) %}
replace(replace(replace(replace(replace(replace(lower({{ expr }}), 'ä', 'ae'), 'ö', 'oe'), 'ü', 'ue'), 'ß', 'ss'), '*', ''), chr(92), '')
{% endmacro %}

{# A string literal that keeps backslashes: BigQuery raw string, DuckDB plain string. #}
{% macro re_lit(p) %}{{ return(adapter.dispatch('re_lit')(p)) }}{% endmacro %}
{% macro default__re_lit(p) %}{{ return("r'" ~ p ~ "'") }}{% endmacro %}
{% macro duckdb__re_lit(p) %}{{ return("'" ~ p ~ "'") }}{% endmacro %}

{% macro re_match(expr, p) %}{{ return(adapter.dispatch('re_match')(expr, p)) }}{% endmacro %}
{% macro default__re_match(expr, p) %}regexp_contains({{ expr }}, {{ re_lit(p) }}){% endmacro %}
{% macro duckdb__re_match(expr, p) %}regexp_matches({{ expr }}, {{ re_lit(p) }}){% endmacro %}

{# Replacement text: \1 groups work on both engines, a newline must be a real one. #}
{% macro re_to(to) %}{% for part in to.split('\\n') %}{{ re_lit(part) }}{% if not loop.last %} || chr(10) || {% endif %}{% endfor %}{% endmacro %}

{% macro re_replace(expr, p, to) %}{{ return(adapter.dispatch('re_replace')(expr, p, to)) }}{% endmacro %}
{% macro default__re_replace(expr, p, to) %}regexp_replace({{ expr }}, {{ re_lit(p) }}, {{ re_to(to) }}){% endmacro %}
{% macro duckdb__re_replace(expr, p, to) %}regexp_replace({{ expr }}, {{ re_lit(p) }}, {{ re_to(to) }}, 'g'){% endmacro %}

{# One row per part of a string split at newlines, numbered from 0; read the part with line_item. #}
{% macro line_rows(col, item, n) %}{{ return(adapter.dispatch('line_rows')(col, item, n)) }}{% endmacro %}
{% macro default__line_rows(col, item, n) %}unnest(split({{ col }}, chr(10))) as {{ item }} with offset as {{ n }}{% endmacro %}
{% macro duckdb__line_rows(col, item, n) %}generate_series(0, cast(array_length(string_split({{ col }}, chr(10))) as bigint) - 1) as {{ item }}_unnested({{ n }}){% endmacro %}
{% macro line_item(col, item, n) %}{{ return(adapter.dispatch('line_item')(col, item, n)) }}{% endmacro %}
{% macro default__line_item(col, item, n) %}{{ item }}{% endmacro %}
{% macro duckdb__line_item(col, item, n) %}(string_split({{ col }}, chr(10))[{{ n }} + 1]){% endmacro %}
{% macro newline() %}chr(10){% endmacro %}

{# A clause (folded) on the background someone brings ("Ausbildung in der Logistik oder Erfahrung im Verkauf"):
   it names other occupations, not what this Job asks for. Licences and languages still count. #}
{% macro job_text_is_background(clause) %}
{{ re_match(clause, '(ausbildung|studium|berufserfahrung|qualifikation|abschluss)[^.;]{0,60}(\\bals\\b|\\bzu[rm]\\b|\\bim\\b|\\bin\\b|oder|bzw)|(abgeschlossene|erfolgreich)\\w*[^.;]{0,40}ausbildung|^\\W*(gelernte|ausgebildete)') }}
{% endmacro %}
