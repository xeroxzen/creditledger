# Shona and Ndebele strings for native-speaker review

Every string below was written without a native-speaker check and is marked
**UNVERIFIED**. Please read each one against the English, fix the wording in
`sn.json` / `nd.json`, then change its status here to `VERIFIED by <name>`.

Placeholders in `{braces}` are filled in by the code and must stay unchanged.
Product words traders are taught everywhere (`undo`, `statement`, `PIN`) are
kept in English on purpose.

Regenerate this file after editing the catalogs:
`cd apps/api && uv run python -m i18n.build_review` (it resets every status to
UNVERIFIED, so copy any VERIFIED marks across).

## `consent_prompt`

English:

> Welcome to Creditledger! We turn your daily sales & expense messages into a clear business ledger and monthly statement you control. We NEVER ask for PINs or IDs, and you can erase everything anytime by replying 'delete my data'. Reply 'YES' (or 'EHE' / 'YEBO') to opt in.

Shona (`sn`) - **UNVERIFIED**

> Mauya kuCreditledger! Tinokubatsira kunyora bhuku rebhizimusi rako kubva kumameseji ako. Hatimbofa takakumbira PIN kana ID yako, uye unogona kudzima data rako chero nguva nekunyora 'dzima data rangu'. Pindura 'EHE' kuti utange.

Ndebele (`nd`) - **UNVERIFIED**

> Siyakwamukela kuCreditledger! Sikusiza ukubhala ibhuku lebhizimusi lakho ngemilayezo yakho. Asisoze sicele i-PIN kumbe i-ID yakho, njalo ungasula idatha yakho nganoma yisiphi isikhathi ngokubhala 'sula idatha yami'. Phendula ngokuthi 'YEBO' ukuze uqale.

## `opted_in`

English:

> Thank you! You are opted in to Creditledger ✅. Send your first sale or expense, e.g. 'sold tomatoes $12', or type 'help'.

Shona (`sn`) - **UNVERIFIED**

> Tatenda! Wapinda muCreditledger ✅. Tumira chawatengesa kana chawashandisa, semuenzaniso 'ndatengesa madomasi $12', kana nyora 'rubatsiro'.

Ndebele (`nd`) - **UNVERIFIED**

> Siyabonga! Usungenile kuCreditledger ✅. Thumela okuthengisileyo kumbe okusebenzisileyo, isibonelo 'ngithengise itamatisi $12', kumbe ubhale 'usizo'.

## `help`

English:

> Creditledger Help:
> - Log entries naturally: 'ndatengesa madomasi $12' or 'bought stock $30 from Mbare'
> - 'undo' (dzosa / buyisela): remove your last recorded entry
> - 'today' (nhasi / lamuhla): today's summary
> - 'week' (vhiki / iviki): 7-day summary + 3 insights
> - 'statement' (gwaro / isitatimende): generate a monthly PDF & expiring share link
> - 'language sn' / 'language nd' / 'language en': change reply language
> - 'delete my data' (dzima data rangu / sula idatha yami): permanently delete your data

Shona (`sn`) - **UNVERIFIED**

> Creditledger Rubatsiro:
> - Tumira kutengesa/kutenga: 'ndatengesa madomasi $12'
> - 'dzosa' / 'undo': bvisa rekodhi yekupedzisira
> - 'nhasi' / 'today': pfupiso yanhasi
> - 'vhiki' / 'week': pfupiso yevhiki nezano
> - 'gwaro' / 'statement': gadzira monthly PDF statement
> - 'language sn' / 'language nd' / 'language en': chinja mutauro
> - 'dzima data rangu': bvisa data rako rese

Ndebele (`nd`) - **UNVERIFIED**

> Creditledger Usizo:
> - Thumela okuthengisile/okuthengile: 'ngithengise itamatisi $12'
> - 'buyisela' / 'undo': susa okubhalwe ekugcineni
> - 'lamuhla' / 'today': isifinyezo salamuhla
> - 'iviki' / 'week': isifinyezo seviki lezeluleko
> - 'isitatimende' / 'statement': yakha i-PDF statement yenyanga
> - 'language sn' / 'language nd' / 'language en': guqula ulimi
> - 'sula idatha yami': susa yonke idatha yakho

## `undo_done`

English:

> Undone: {entries} ↩️

Shona (`sn`) - **UNVERIFIED**

> Zvadzoswa: {entries} ↩️

Ndebele (`nd`) - **UNVERIFIED**

> Kubuyiselwe: {entries} ↩️

## `undo_nothing`

English:

> No recent transaction found to undo.

Shona (`sn`) - **UNVERIFIED**

> Hapana chekudzosa.

Ndebele (`nd`) - **UNVERIFIED**

> Akulalutho lokubuyisela.

## `cashflow_line`

English:

> {currency}: in {money_in}, out {money_out}, net {net}

Shona (`sn`) - **UNVERIFIED**

> {currency}: yapinda {money_in}, yabuda {money_out}, yasara {net}

Ndebele (`nd`) - **UNVERIFIED**

> {currency}: okungenileyo {money_in}, okuphumileyo {money_out}, okuseleyo {net}

## `today_empty`

English:

> Nothing recorded today yet.

Shona (`sn`) - **UNVERIFIED**

> Hapana chawanyora nhasi.

Ndebele (`nd`) - **UNVERIFIED**

> Akulalutho olubhalileyo lamuhla.

## `today_header`

English:

> Today ({count} entries)

Shona (`sn`) - **UNVERIFIED**

> Nhasi (zvinyorwa {count})

Ndebele (`nd`) - **UNVERIFIED**

> Lamuhla (okubhaliweyo {count})

## `weekly_header`

English:

> Weekly Insights:

Shona (`sn`) - **UNVERIFIED**

> Pfupiso yevhiki:

Ndebele (`nd`) - **UNVERIFIED**

> Isifinyezo seviki:

## `statement_header`

English:

> Monthly statement ready ✅

Shona (`sn`) - **UNVERIFIED**

> Gwaro remwedzi ragadzirwa ✅

Ndebele (`nd`) - **UNVERIFIED**

> Isitatimende senyanga sesilungile ✅

## `statement_days`

English:

> Active trading days: {days}

Shona (`sn`) - **UNVERIFIED**

> Mazuva ekushanda: {days}

Ndebele (`nd`) - **UNVERIFIED**

> Insuku zokusebenza: {days}

## `statement_link`

English:

> Lender PDF link (expires in {hours} hours): {link}

Shona (`sn`) - **UNVERIFIED**

> Link yePDF yemukweretesi (inopera mushure memaawa {hours}): {link}

Ndebele (`nd`) - **UNVERIFIED**

> I-link ye-PDF yomboleki (iphela ngemva kwamahora angu-{hours}): {link}

## `scam_footer`

English:

> Creditledger will never ask for your PIN.

Shona (`sn`) - **UNVERIFIED**

> Creditledger haimbofi yakakumbira PIN yako.

Ndebele (`nd`) - **UNVERIFIED**

> Creditledger ayisoze icele i-PIN yakho.

## `delete_confirm`

English:

> This will permanently delete all your Creditledger messages, ledger entries and statements. Reply 'YES' within 5 minutes to confirm. Anything else cancels.

Shona (`sn`) - **UNVERIFIED**

> Izvi zvichadzima zvachose mameseji ako ese, zvinyorwa zvako nemagwaro ako eCreditledger. Pindura 'EHE' mukati memaminitsi 5 kuti usimbise. Chimwe chinhu chipi zvacho chinomisa.

Ndebele (`nd`) - **UNVERIFIED**

> Lokhu kuzasula ngokupheleleyo yonke imilayezo yakho, okubhaliweyo lezitatimende zakho zeCreditledger. Phendula ngokuthi 'YEBO' phakathi kwemizuzu emihlanu ukuze uqinisekise. Okunye nje kuyakumisa.

## `delete_cancelled`

English:

> Delete cancelled. Your data has not been touched.

Shona (`sn`) - **UNVERIFIED**

> Kudzima kwamiswa. Data rako harina kubatwa.

Ndebele (`nd`) - **UNVERIFIED**

> Ukusula kumisiwe. Idatha yakho ayithintwanga.

## `deleted`

English:

> All your Creditledger messages, ledger entries, and statements have been permanently deleted. ✅

Shona (`sn`) - **UNVERIFIED**

> Mameseji ako ese, zvinyorwa zvako nemagwaro ako zveCreditledger zvadzimwa zvachose. ✅

Ndebele (`nd`) - **UNVERIFIED**

> Yonke imilayezo yakho, okubhaliweyo lezitatimende zakho zeCreditledger sekusuliwe ngokupheleleyo. ✅

## `delete_demo_disabled`

English:

> The live demo can't delete data. On WhatsApp, 'delete my data' removes everything Creditledger holds about you.

Shona (`sn`) - **UNVERIFIED**

> Demo iyi haikwanise kudzima data. PaWhatsApp, 'dzima data rangu' inodzima zvese zvinochengetwa neCreditledger pamusoro pako.

Ndebele (`nd`) - **UNVERIFIED**

> Lolu demo alukwazi ukusula idatha. Ku-WhatsApp, 'sula idatha yami' isusa konke iCreditledger ekugcinileyo ngawe.

## `language_set`

English:

> Language set to English.

Shona (`sn`) - **UNVERIFIED**

> Mutauro wachinjwa kuva ChiShona.

Ndebele (`nd`) - **UNVERIFIED**

> Ulimi seluguqulelwe esiNdebeleni.

## `language_usage`

English:

> Send 'language en' for English, 'language sn' for Shona or 'language nd' for Ndebele.

Shona (`sn`) - **UNVERIFIED**

> Tumira 'language sn' kuti uwane ChiShona, 'language nd' kuti uwane isiNdebele, kana 'language en' kuti uwane Chirungu.

Ndebele (`nd`) - **UNVERIFIED**

> Thumela 'language nd' ukuze uthole isiNdebele, 'language sn' ukuze uthole isiShona, kumbe 'language en' ukuze uthole isiNgisi.

## `rate_limited`

English:

> You are sending messages too fast. Please wait a minute and try again.

Shona (`sn`) - **UNVERIFIED**

> Uri kutumira mameseji nekukurumidza zvakanyanya. Ndapota mira kweminiti imwe wozoedza zvakare.

Ndebele (`nd`) - **UNVERIFIED**

> Uthumela imilayezo ngokuphangisa kakhulu. Ngicela ulinde umzuzu owodwa uzame futhi.

## `processing_error`

English:

> Sorry, something went wrong on our side and your message was not recorded. Please send it again.

Shona (`sn`) - **UNVERIFIED**

> Ndine urombo, pane chakanganisika kwatiri uye meseji yako haina kunyorwa. Ndapota itumirezve.

Ndebele (`nd`) - **UNVERIFIED**

> Uxolo, kukhona okungahambanga kuhle kithi njalo umlayezo wakho awubhalwanga. Ngicela uwuthumele futhi.

## `sensitive_warning`

English:

> Safety warning: Never share PINs, passwords, or National ID numbers with Creditledger. This message was NOT saved. Please send only your business transactions.

Shona (`sn`) - **UNVERIFIED**

> Chenjedzo: Usambotumira PIN, password, kana nhamba yeChitupa (ID) paCreditledger. Hatina kuchengeta meseji iyi. Tumira mari dzebhizimusi chete.

Ndebele (`nd`) - **UNVERIFIED**

> Isixwayiso: Ungalokothi uthumele i-PIN, i-password, kumbe inombolo ye-ID kuCreditledger. Asigcinanga lo mlayezo. Thumela okwebhizimusi kuphela.

## `injection_warning`

English:

> Please send only business transactions or commands like 'today', 'week', 'statement', or 'help'.

Shona (`sn`) - **UNVERIFIED**

> Ndapota tumira meseji dzebhizimusi chete (sekuti 'ndatengesa madomasi $12').

Ndebele (`nd`) - **UNVERIFIED**

> Ngicela uthumele imilayezo yebhizimusi kuphela (njengokuthi 'ngithengise itamatisi $12').

## `recorded`

English:

> Recorded: {entries} ✅. Reply 'undo' to fix

Shona (`sn`) - **UNVERIFIED**

> Recorded: {entries} ✅. Pindura 'undo' kana 'dzosa' kuti ugadzire.

Ndebele (`nd`) - **UNVERIFIED**

> Recorded: {entries} ✅. Phendula 'undo' kumbe 'buyisela' ukulungisa.

## `clarify_general`

English:

> I wasn't completely sure about that entry. Was it a sale, a purchase or an expense, and for what item and amount?

Shona (`sn`) - **UNVERIFIED**

> Handina kunyatsonzwisisa. Wakutengesa, kutenga, kana kubhadhara, uye imarii?

Ndebele (`nd`) - **UNVERIFIED**

> Angizwisisanga kuhle. Uthengisile, uthengile, kumbe ubhadalile, njalo yimalini?

## `clarify_no_amount`

English:

> Could you share the amount (USD or ZiG) and whether it was a sale, purchase, or expense?

Shona (`sn`) - **UNVERIFIED**

> Ndapota ndiudzewo kuti imarii (USD kana ZiG) uye chii chaitika?

Ndebele (`nd`) - **UNVERIFIED**

> Ngicela ungitshele ukuthi yimalini (USD kumbe ZiG) lokuthi uthengise kumbe uthengile?

## `moderation_blocked`

English:

> Safety notice: This message was flagged by our moderation check and was not recorded. Please send only business bookkeeping entries.

Shona (`sn`) - **UNVERIFIED**

> Chenjedzo: Meseji iyi yakamiswa nekuongorora kwedu kwekuchengetedza uye haina kunyorwa. Ndapota tumira zvinyorwa zvebhizimusi chete.

Ndebele (`nd`) - **UNVERIFIED**

> Isaziso: Lo mlayezo umisiwe ngokuhlolwa kwethu kokuphepha njalo awubhalwanga. Ngicela uthumele okwebhizimusi kuphela.
