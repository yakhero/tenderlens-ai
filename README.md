# TenderLens AI

**Read the tender. Know if you qualify. Before you bid.**

A human-in-the-loop compliance copilot for Pakistani public-procurement bidding documents
(PPRA / e-PADS). Upload a tender PDF: AI agents extract every requirement with a page
citation, code verifies each citation, you review and edit, and a tested rules engine
decides **BID / NO-BID / CONDITIONAL** against your company profile.

Built for the HEC–NCEAC & PEC Generative & Agentic AI Training, Cohort 11 mid-term hackathon.

## The design rule

> The LLM reads documents and writes prose. **Every number, comparison and verdict is
> computed in Python that we unit-test.**

An LLM asked to compare "Rs 79,000 × 2 kits" with "Rs 85,000 × 1 kit" gets it wrong often
enough to matter, so it is never asked. It extracts; code decides.

## Pipeline

| # | Step | Type | What it does |
|---|------|------|--------------|
| 1 | `core/ingest.py` | code | PDF → per-page text (PyMuPDF), chunking with `[PAGE n]` markers |
| 2 | `core/extract.py` | **LLM** | pages → structured requirements (category, verbatim quote, page, mandatory flag, mapped profile field, threshold) |
| 3 | `core/verify.py` | code | checks each quote really appears on the cited page; corrects the page or flags the row |
| 3b | `core/coverage.py` | code | scans the tender for every "shall / must" bidder obligation and listed attachment; anything the LLM skipped is added as a Needs Review row |
| — | Human gate 1 | **human** | edit, delete, add requirements in the UI |
| 4 | `core/compliance.py` | code | Met / Not Met / Needs Review per requirement, then the decision |
| 5 | `core/draft.py` | **LLM** | clarification email from facts computed in step 4 |
| — | Human gate 2 | **human** | edit and approve before export |

## Run it locally

```bash
pip install -r requirements.txt
export GEMINI_API_KEY="your-key-from-aistudio.google.com"

python run_tests.py                                   # 24 unit tests, no API key needed
python run_cli.py data/tenders/sample_tender.txt      # end-to-end in the terminal
streamlit run app.py                                  # the UI
```

The app also runs with **no API key**: pick a bundled tender and click
*Load saved extraction* to replay a cached run. That is the demo safety net if the API
rate-limits during judging.

## Deploy (Streamlit Community Cloud)

1. Push this repo to GitHub (public).
2. share.streamlit.io → New app → pick the repo → main file `app.py`.
3. Settings → Secrets:
   ```toml
   GEMINI_API_KEY = "your-key"
   ```
4. Open the app once about 10 minutes before judging: free apps sleep when idle.

## Repo layout

```
app.py              Streamlit UI (5 steps, 2 human gates)
run_cli.py          terminal end-to-end run
run_tests.py        test runner (works without pytest)
core/               ingest · extract · verify · compliance · draft · exports · llm · schemas
data/tenders/       tender documents (swap in real PPRA PDFs)
data/profiles/      two fictional company profiles, A fails and B passes
data/cache/         saved extractions, keyed by file hash
tests/test_core.py  unit tests for the rules engine and the verifier
```

## Status: what has and has not been tested

TenderLens is a hackathon MVP (HEC–NCEAC & PEC Generative & Agentic AI Training, Cohort 11,
September 2026). Be clear about what it has proven:

- **Tested:** the rules engine, the citation verifier and the coverage check, with 24 unit
  tests, on the bundled **synthetic** tender and two **fictional** company profiles.
- **Not yet tested at scale:** real PPRA / e-PADS tender PDFs. Extraction runs on the free
  Gemini tier, so only a few real documents were tried by hand and no results are bundled.
- **Known recall gap, now caught:** on the synthetic tender the LLM skipped 7 of 25 bidder
  obligations (warranty, bid validity and 5 listed attachments). `core/coverage.py` now finds
  all 7 and adds them for review, so a skipped clause can no longer leave a clean BID.
- **"N contracts of Rs X each":** the profile now holds each contract's value
  (`similar_contract_values_pkr`); without them the check is Needs Review, not a pass.

## Notes and limits

- `data/tenders/sample_tender.txt` is a **synthetic test fixture**, not a real tender. Use a
  real PPRA document for the demo.
- Scanned (image-only) PDFs, including most newspaper tender notices, are detected and warned
  about, not OCR'd.
- Only 17 profile fields. Key staff, equipment lists, BOQs and technical scoring land in
  "Needs Review", so most real construction and services tenders will come out CONDITIONAL.
- The free Gemini tier may use inputs to improve Google's models, so only public tender
  documents are used here. Never upload a real company's private documents.
- Company profiles are fictional.
