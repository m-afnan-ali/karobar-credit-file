# Pitch: problem & impact slides + Q&A answers

Teammate 3's pitch jobs. Every number below has a source; say the source year out loud if asked.

## Slide 1: The problem (about 30 seconds)
**"Pakistan runs on small shops. Almost none of them can get a bank loan."**
- Only **2.1%** of Pakistani firms have a bank loan or credit line; for **small firms it is 1.0%** (World Bank Enterprise Survey, Pakistan 2022, 1,300 firms; the latest one).
- SMEs get only **7.76%** of private-sector credit (SBP, June 2026).
- Why? A shop like Al-Noor *makes* money, but its records are a paper khata, WhatsApp chats, cash and a couple of bank or wallet accounts. A bank officer cannot read that, so the owner looks "undocumented".

## Slide 2: Why now (about 20 seconds)
- From **1 Nov 2026**, every SME loan application in Pakistan goes through SBP's **SMEConnect** portal.
- **Collateral-free SME loans can now go up to Rs 50 million, based on cash flow** (SBP Prudential Regulations, July 2026).
- **The line:** *"SBP now allows loans based on cash flow alone, if you can prove your cash flow. We prove it."*

## Slide 3: Impact (use measured numbers only)
- Accuracy and time saved: see `docs/results.md`. Use the measured numbers only, never estimates.
- Output: an **SMEConnect-ready loan file**, made from records the owner already has, with no re-typing.

## Q&A answers (short versions)
| Question | Answer |
|---|---|
| **"Why not just use DigiKhata?"** | It actually validates us: Karandaaz and DigiKhata launched a facility this year that builds credit profiles from **digital payments inside their app**. Most kiryana sales are **cash and paper**, which they can't see. We digitise the khata, cash and records spread across several banks and wallets, and the file belongs to the owner and works with **any** lender. We complement them. |
| **"Why would a bank trust this?"** | Every number is marked **bank-verified** or **owner-declared**. Bank and wallet statements must pass an **integrity check** (opening + in − out = closing); in the demo we upload a tampered statement and it is caught (off by exactly Rs 30,000). The bank still runs its own checks (e-CIB); we only make the application complete. |
| **"Can't the owner fake the khata?"** | Yes, and so we never treat it as proof: khata lines count as owner-declared, and the score's "traceable income" and "data quality" factors reward bank/wallet evidence. Al-Noor scores low there, and the app tells him why. |
| **"Is the score a credit score?"** | No. It's a **Readiness Checklist Score**: it shows what's missing before applying. The bank makes the decision. The disclaimer is on every screen and on the loan file. |
| **"What about udhaar?"** | Goods given on credit are **not cash yet**, so they stay out of the books (cash basis). When the customer pays back, it counts as money in. |
| **"Does it read Urdu?"** | Roman Urdu and English work (cheeni, bijli, kiraya, udhaar, naqad bikri). **Handwritten Urdu script doesn't work reliably yet** with our AI model; that's on the roadmap. The owner always checks the AI's draft before anything is saved. |
| **"Isn't WhatsApp double-counted with bank deposits?"** | Honest answer: for a month where we have both, a WhatsApp sale paid in cash may also appear in a cash deposit. In the demo it's small (Rs 21,420 of Rs 502,720 in November). Next step: match WhatsApp orders to deposits and count them once. |
| **"What does it cost?"** | Well under one rupee per document on AWS (Nova 2 Lite on Bedrock, Lambda, S3, DynamoDB). Free for owners; banks or development finance institutions could pay per complete application. |
| **"Who sees the data?"** | Only the owner. Files are in a private S3 bucket; the loan file link expires after 15 minutes; uploads are deleted after 7 days. The demo uses fictional data only. |

## Sources
- World Bank Enterprise Survey Pakistan 2022: https://www.enterprisesurveys.org/content/dam/enterprisesurveys/documents/country/Pakistan-2022.pdf
- SBP SME review June 2026: https://www.sbp.org.pk/assets/document/publications/sme_qFR_June_2026.pdf
- SMEConnect circular: https://www.sbp.org.pk/circulars/shsfd-circular-letter-no-06-of-2026
- Rs 50M collateral-free limit: https://www.sbp.org.pk/assets/documents/laws_regulations/Updated_Prudential_Regulations_for_SME_Financing-July_16_2026.pdf
- Karandaaz × DigiKhata: https://www.brecorder.com/news/amp/40429356
