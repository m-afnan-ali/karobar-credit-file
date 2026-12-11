# Research behind Karobar Credit File

Every claim below has a numbered source (list at the end). Where a source is old, partial or a single study, it says so: please keep those labels when you quote it in the pitch.

---

## 1. The problem: small shops can't show a bank what they earn

| Finding | Source |
|---|---|
| Only **2.1%** of Pakistani firms have a bank loan or credit line; for **small firms it is 1.0%** (medium 2.5%, large 6.2%). Survey of 1,300 firms, May–Dec 2022, the latest for Pakistan. | [1] |
| Access to finance is the **biggest obstacle for 14.8%** of firms, ranked #2 after political instability. | [1] |
| SMEs receive **7.76% of private-sector credit** (June 2026, latest SBP review). The Finance Ministry quoted 9.90% for end-Aug 2026 on a different base. | [2], [3] |
| **350,862 SME borrowers** at end-Sept 2026, against **~5.2 million SMEs** (7.14M including micro-enterprises). | [4], [5] |
| Demand is rising: SME borrowers grew **+54%** (203,139 → 312,355) between Mar 2025 and Mar 2026. Government target: **775,000 SME borrowers by June 2028**. | [6], [3] |
| Why loans fail: banks don't trust SME financial statements, SMEs have no audited records, and the economy runs on cash (SBP official). | [7] |
| **72.1%** of non-farm jobs are informal (80.8% of all jobs on the newer definition). | [8], [9] |

**What this means for us:** the shop *earns* money, but its records are a paper khata, WhatsApp chats, cash and a few bank or wallet accounts. That's the gap the loan file fills.

## 2. Why now

| Change | Source |
|---|---|
| From **1 Nov 2026**, all SME finance applications go through SBP's **SMEConnect** portal; banks must contact the applicant within 3 working days. | [10], [11] |
| **Collateral-free SME loans up to Rs 50 million**, based on **cash flow** plus a personal guarantee (Prudential Regulations, July 2026). | [12], [13] |
| SBP's **SME Asaan Finance (SAAF)** lets participating banks lend to SMEs against a personal guarantee instead of collateral. | [14], [15] |
| SBP **draft Open Banking Regulations** (30 Oct 2026): customers can consent to share bank data with approved third parties. This is our roadmap for pulling statements directly. | [16], [17] |

**The line for the pitch:** *"SBP now allows loans on cash flow alone, if you can prove your cash flow. We prove it."*

## 3. What banks actually ask for

- There is **no single national format**. Each SAAF participating bank sets its own list [14], and SMEDA's financing portal lists different documents per bank [18].
- Common items: **loan application form, CNIC copy, financial statements, bank statement**; sometimes a **utility bill**, **NTN / registration / chamber membership**, and **projected cash flows** [18].
- A bank's SME page lists, for small enterprises: financing request, accounts signed by owners, CNIC copies and **six months of bank statements** [19].
- SMEDA, SBP and the Pakistan Banks Association developed a **simplified SME loan application form** [20].

**How our loan file fits:** it does not replace the bank's form or ID papers. It is the **financial-statements and bank-evidence attachment** small shops can't produce today, and its last page is a **documents checklist** (what the file covers, what to take to the bank).

## 4. Who uses it, and how they keep records

- Literacy (age 10+) is **60.65%**: 74.09% urban, **51.56% rural**, about 54% for women [21], [22]. So the app must be simple, visual and in the owner's own words, and often the real user is a helper: the owner's child, an accountant or a facilitation desk.
- Small sellers commonly take orders in WhatsApp chats and are paid through **Easypaisa, JazzCash or bank transfer** details shared in the chat; WhatsApp Pay is not available in Pakistan [23]. (These are industry write-ups, not an official survey: say "commonly", not a percentage.)
- Meta's new pricing charges Pakistani businesses about **11× more than Indian ones** per WhatsApp Business message (from 1 Oct 2026) [24], one reason we read **exported chats** instead of running a paid WhatsApp bot.

## 5. Why Roman Urdu (and how we built for it)

**Roman Urdu** = Urdu written in English letters ("udhaar wapsi", "bijli ka bill", "ok 1850 rupay").

| Evidence | Source |
|---|---|
| National poll: **37%** of Pakistanis texted in **Urdu written in English letters**, vs **15%** in Urdu script and **17%** in English. Higher among **urban**, **under-30** and **male** respondents; rural respondents more often used Urdu script. ⚠️ *2009, SMS era: use it as a long-standing habit, not today's exact share.* | [25] |
| Study of **346,455 text messages from 116 users** at a Pakistani university: Roman Urdu is **the most widely adopted way of writing text messages in Pakistan**; most participants **weren't comfortable in English**, so they wrote in Roman Urdu. ⚠️ *One university's students.* | [26], [27] |
| The same research notes Roman Urdu **has no standard spelling** (people write wapis / wapas, udhaar / udhar). | [27] |
| Research on social media describes Roman Urdu as **one of the most dominant languages on social networks** in Pakistan and India, and as the everyday digital vernacular of younger Urdu speakers on messaging apps. | [28], [29] |
| A University of Washington study looks at how, when and why Hindi-Urdu speakers choose the Roman script for digital writing. | [30] |

**What we did because of this:**
1. **The interface has a Roman Urdu mode**: every screen, score reason and tip ("Aap ki aamdani ka 16% bank ya wallet mein nazar aata hai").
2. **The reader understands Roman Urdu records**: column headers (Tareekh, Raqam, Qisam, Aamad, Kharch, Jama, Naam), entry words (naqad bikri, kiraya, bijli, tankhwah, udhaar, wapsi), amounts (1.5 lakh, 2 hazar) and **spelling variants**, because there is no standard spelling [27].
3. **Any capitalisation works** (KIRAYA, Kiraya, kiraya): tested automatically.
4. **Urdu-script digits** (۱۸۵۰) and **Urdu-script chat messages** are read too, for the owners who use the Urdu alphabet [25].
5. **Honest limit:** handwritten **Urdu-script** khata pages are not read reliably by our current AI model (our early test read about 1 of 7 lines). That's on the roadmap; the owner always checks every line before it's saved.

## 6. Who else is working on this

- **Karandaaz × DigiKhata** launched an embedded finance facility that builds credit profiles from merchants' **Raast digital payments inside the DigiKhata app**, built on the premise that "the lack of verifiable digital transaction history prevents many small retailers from qualifying for formal financing" [31], [32].
- **Our difference:** most kiryana sales are **cash and paper**, which in-app payment data can't see. We digitise the **khata, the cash and records spread across several banks and wallets**, and the file belongs to the owner and works with **any** lender. We complement them.

## 7. Responsible design context

- Pakistan still has **no enacted personal data protection law**; the bill is a draft [33], [34]. We follow consent, data minimisation and deletion anyway: private storage, uploads deleted after 7 days, loan-file links expire in 15 minutes, owner can remove any file.
- **Islamic banking holds 25.8% of banking assets** (Sept 2026), around 38% of financing [35], [36]. The loan file works for **any lender, Islamic or conventional**: Murabaha and Musharakah SME products need the same cash-flow evidence.
- The score is a **readiness checklist, not a credit decision**, and never uses gender, age, location, religion or family details.

## 8. Our own measurements (fictional demo data)

Measured on the live AWS deployment, 11–12 Dec 2026 (details in `docs/results.md`):
- **Al-Noor General Store:** **140/140** lines read correctly (khata CSV, WhatsApp chat, bank PDF, khata photo), on repeated runs.
- **Madina Mobile Zone** (second shop, different layouts): **84/84**.
- A **tampered bank statement** (one deposit edited) is caught: "does not add up by Rs 30,000".
- **Time saved:** about 30–40 min by hand vs about 3 min with the app. ⚠️ *An estimate (35 lines × ~45 s typing + checking), not a stopwatch test: say "our estimate".*

---

## Sources
1. World Bank, *Enterprise Survey: Pakistan 2022*. https://www.enterprisesurveys.org/content/dam/enterprisesurveys/documents/country/Pakistan-2022.pdf
2. State Bank of Pakistan, *SME Finance Review, June 2026*. https://www.sbp.org.pk/assets/document/publications/sme_qFR_June_2026.pdf
3. Express Tribune, "SME financing doubles to Rs1.1tr in two years". https://tribune.com.pk/story/2643398/sme-financing-doubles-to-rs11tr-in-two-years
4. Business Recorder (Finance Division figures), SME borrowers end-Sept 2026. https://www.brecorder.com/news/40443118
5. Dawn, SME numbers. https://www.dawn.com/news/1898442 ; Express Tribune, "SME clusters key to driving exports". https://tribune.com.pk/story/2618524/sme-clusters-key-to-driving-exports
6. SMEDA News, SME borrower growth. https://smeda.org/index.php?option=com_content&view=category&layout=blog&id=56&Itemid=258
7. GAD Insider, "Cash economy, data gaps and tax fears block SME financing in Pakistan". https://www.gadinsider.com/cash-economy-data-gaps-and-tax-fears-block-sme-financing-in-pakistan-experts-21577
8. Pakistan Bureau of Statistics, *Labour Force Survey 2024-25*. https://www.pbs.gov.pk/wp-content/uploads/2020/07/LFS-2024-25-Annual-Report.pdf
9. Profit, "Over 80% of Pakistan's workforce engaged in informal employment". https://profit.pakistantoday.com.pk/2026/02/19/over-80-of-pakistans-workforce-engaged-in-informal-employment-labour-force-survey-reveals/
10. SBP, SHSFD Circular Letter No. 06 of 2026 (SMEConnect). https://www.sbp.org.pk/circulars/shsfd-circular-letter-no-06-of-2026
11. APP, "SBP raises collateral-free SME loan limit to Rs50m, announces financing initiatives". https://www.app.com.pk/business/sbp-raises-collateral-free-sme-loan-limit-to-rs50m-announces-financing-initiatives/
12. SBP, *Prudential Regulations for SME Financing* (updated 16 July 2026). https://www.sbp.org.pk/assets/documents/laws_regulations/Updated_Prudential_Regulations_for_SME_Financing-July_16_2026.pdf
13. The Nation, "SBP raises collateral-free SME loan limit to Rs50 million". https://www.nation.com.pk/30-Oct-2026/sbp-raises-collateral-free-sme-loan-limit-rs50-million
14. SBP, *SME Asaan Finance Scheme (SAAF)*. https://www.sbp.org.pk/Incen-others/saaf.asp ; scheme document: https://www.sbp.org.pk/smefd/circulars/2021/I-SAAF%20Scheme.pdf
15. TDAP, SME Asaan Finance Scheme. https://tdap.gov.pk/sme-asaan-finance-scheme/
16. SBP, *Draft Open Banking Regulations* (public consultation). https://www.sbp.org.pk/assets/document/Open_Banking_Regulations_for_Public_Consulatation_Draft.pdf
17. ProPakistani, "SBP wants fintechs to have more access to banking data". https://propakistani.pk/2026/10/30/sbp-wants-fintechs-to-have-more-access-to-banking-data/
18. SMEDA SME Financing Portal, bank product listings. https://banks.smeda.org/index.php?bank=11 ; https://banks.smeda.org/index.php?bank=4 ; https://banks.smeda.org/index.php?bank=6
19. Meezan Bank, SME financing requirements. https://www.meezanbank.com/?p=26
20. Business Recorder, "SMEDA, SBP, PBA unveil simplified SME loan application". https://www.brecorder.com/news/amp/40342387
21. Pakistan Bureau of Statistics, Census 2023, literacy table. https://www.pbs.gov.pk/sites/default/files/population/2023/tables/table_12_national.pdf
22. Dawn, Census 2023 literacy. https://www.dawn.com/news/1846604
23. ChatDaddy, "WhatsApp Marketing Pakistan" (industry write-up). https://chatdaddy.tech/blog/whatsapp-marketing-pakistan
24. ProPakistani, "Meta charges Pakistan 11x more than India for WhatsApp business messages". https://propakistani.pk/2026/09/15/meta-charges-pakistan-11x-more-than-india-for-whatsapp-business-messages/
25. ProPakistani (Gilani Research Foundation / Gallup Pakistan poll, 2009), "Roman Urdu is most used language for sending SMS". https://propakistani.pk/2009/12/08/roman-urdu-is-most-used-language-for-sending-sms-survey/
26. Bilal, Rextin, Kakakhel & Nasim, "Roman-txt: Forms and functions of Roman Urdu texting", MobileHCI 2017. https://researchnow.flinders.edu.au/en/publications/roman-txt-forms-and-functions-of-roman-urdu-texting/
27. Bilal et al., "Analysing Emergent Users' Text Messages Data and Exploring its Benefits". https://arxiv.org/pdf/1811.11983
28. "Sentiment Analysis for Roman Urdu Text over Social Media, a Comparative Study". https://arxiv.org/pdf/2010.16408
29. "ERUPD: English to Roman Urdu Parallel Dataset" (2024). https://arxiv.org/pdf/2412.17562
30. University of Washington, "How, When, and Why Hindi-Urdu Speakers Use the Roman Script". https://digital.lib.washington.edu/researchworks/items/988a7873-f27c-472a-a153-da0953ee301e
31. Business Recorder, Karandaaz × DigiKhata embedded finance facility. https://www.brecorder.com/news/amp/40429356
32. Karandaaz press release. https://www.karandaaz.com.pk/ur/news-and-media/press-releases/karandaaz-and-digikhata-launch-pakistans-first-embedded-finance-facility-for-small-retailers
33. Chambers, *Data Protection & Privacy 2026: Pakistan*. https://practiceguides.chambers.com/practice-guides/data-protection-privacy-2026/pakistan
34. Dawn, data protection bill. https://www.dawn.com/news/2021159
35. SBP, *Islamic Banking Bulletin, 30 September 2026*. https://www.sbp.org.pk/assets/document/publications/Islamic_Banking_Bulletin_-_30_September_2026.pdf
36. Profit, "Pakistan plans phased shift to riba-free financial system after 2027". https://profit.pakistantoday.com.pk/2026/07/01/pakistan-plans-phased-shift-to-riba-free-financial-system-after-2027
